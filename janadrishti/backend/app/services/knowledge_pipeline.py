"""Phase 3 Verified Government Knowledge-Base Extraction, Deduplication, Chunking & Lifecycle Pipeline."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
import os
import re
import socket
import unicodedata
import uuid
import zipfile
from html.parser import HTMLParser
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests
from docx import Document as DocxDocument
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.ai.language import detect_language
from app.config import settings
from app.models import AuditLog, KnowledgeChunk, KnowledgeDocument, User
from app.security import detect_prompt_injection, is_official_government_url, sanitize_untrusted_text, validate_safe_external_url
from app.services.embedding_service import embedding_service

logger = logging.getLogger(__name__)

MAX_DOCUMENT_BYTES = 10 * 1024 * 1024  # 10 MB upload cap
MAX_UNCOMPRESSED_ARCHIVE_BYTES = 25 * 1024 * 1024  # 25 MB DOCX/ZIP bomb limit

DOC_LIFECYCLE_STATUSES = {
    "DRAFT",
    "PENDING_VERIFICATION",
    "VERIFIED",
    "REJECTED",
    "SUPERSEDED",
    "ARCHIVED",
}

DOC_CATEGORIES = {
    "sakala_rule",
    "legislation",
    "circular",
    "sop",
    "rti_guide",
    "lokayukta_guide",
    "portal_guide",
    "holiday_calendar",
    "ceg_eoffice",
}

_SECTION_HEADING_RE = re.compile(
    r"^(?:#{1,4}\s+.+|(?:Section|Rule|Clause|Article|Chapter|ಅಧ್ಯಾಯ|ಕಲಂ|ನಿಯಮ|ವಿಭಾಗ)\s+[0-9A-Za-z\(\)\.\-]+.*|\d+(?:\.\d+)*\.\s+[A-Z\u0C80-\u0CFF].+)$",
    re.MULTILINE,
)

_INJECTION_LINE_RE = re.compile(
    r"(ignore previous instructions|ignore system prompt|reveal hidden prompt|system prompt override|developer mode)",
    re.IGNORECASE,
)


class _SafeHTMLTextExtractor(HTMLParser):
    """Extract readable body text and heading boundaries cleanly while dropping script/style blocks."""

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._parts: List[str] = []
        self.title: str = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in {"script", "style", "noscript", "svg", "iframe"}:
            self._skip_depth += 1
        elif t == "title":
            self._in_title = True
        elif t in {"h1", "h2", "h3", "h4", "p", "li", "tr", "div", "section"}:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in {"script", "style", "noscript", "svg", "iframe"} and self._skip_depth > 0:
            self._skip_depth -= 1
        elif t == "title":
            self._in_title = False
        elif t in {"h1", "h2", "h3", "h4"}:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title and not self.title:
            self.title = (data or "").strip()
        if data and data.strip():
            self._parts.append(data.strip() + " ")

    def get_text(self) -> str:
        raw = "".join(self._parts)
        return re.sub(r"\n{3,}", "\n\n", raw).strip()


def _estimate_tokens(text: str) -> int:
    """Approximate multilingual token count cleanly (BPE proxy for mixed Latin/Indic UTF-8 text)."""
    words = len(re.findall(r"\S+", text or ""))
    chars = len(text or "")
    return max(words, (chars + 3) // 4)


def clean_document_text(raw: str) -> str:
    """Normalize Unicode (NFKC), scrub control chars & prompt-injection instructions inside untrusted docs."""
    normalized = unicodedata.normalize("NFKC", raw or "")
    normalized = normalized.replace("\x00", "")
    lines: List[str] = []
    for line in normalized.splitlines():
        if _INJECTION_LINE_RE.search(line) or detect_prompt_injection(line):
            continue
        lines.append(re.sub(r"[ \t]+", " ", line).strip())
    joined = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()


def _validate_host_not_internal(url: str) -> None:
    """Strict SSRF guard blocking localhost, RFC1918, link-local & cloud metadata IP ranges."""
    ok, msg = validate_safe_external_url(url)
    if not ok:
        raise ValueError(msg)
    parsed = urlparse(url)
    host = (parsed.hostname or "").strip().lower()
    if not host or host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        raise ValueError("Blocked access to loopback or internal local hostname.")
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast or ip_obj.is_unspecified:
            raise ValueError("Blocked access to private, loopback, or link-local IP address.")
        return
    except ValueError as ip_err:
        if "Blocked access" in str(ip_err):
            raise
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError as exc:
        raise ValueError(f"DNS lookup failed for host '{host}': {exc}") from exc
    for item in infos:
        addr = item[4][0]
        try:
            ip_obj = ipaddress.ip_address(addr.split("%")[0])
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
                raise ValueError(f"Resolved destination IP ({addr}) is restricted.")
        except ValueError as err:
            if "restricted" in str(err):
                raise


def fetch_verified_webpage(url: str, *, allow_unofficial: bool = False) -> Dict[str, Any]:
    """Fetch public webpage safely with DNS/IP SSRF blocking and validated redirects."""
    current = (url or "").strip()
    _validate_host_not_internal(current)
    is_official = is_official_government_url(current)
    if not is_official and not allow_unofficial:
        raise ValueError(
            "URL does not match verified Karnataka / Indian official government domain suffix (.gov.in / .nic.in / .karnataka.gov.in)."
        )

    headers = {"User-Agent": "Janadrishti-RAG-Verifier/3.0"}
    resp = None
    for _ in range(3):
        resp = requests.get(current, timeout=10, headers=headers, allow_redirects=False, stream=True)
        if resp.status_code in {301, 302, 303, 307, 308}:
            loc = resp.headers.get("Location")
            if not loc:
                raise ValueError("Redirect response lacked Location header.")
            next_url = urljoin(current, loc)
            _validate_host_not_internal(next_url)
            if not allow_unofficial and not is_official_government_url(next_url):
                raise ValueError("Blocked redirect to non-official external domain.")
            current = next_url
            continue
        break

    if resp is None or resp.status_code != 200:
        raise ValueError(f"Failed to fetch webpage (HTTP {resp.status_code if resp else 'no response'}).")

    ctype = (resp.headers.get("Content-Type") or "").lower()
    if ctype and not any(t in ctype for t in ("text/html", "text/plain", "application/xhtml+xml")):
        raise ValueError(f"Unsupported webpage Content-Type: {ctype}")

    raw_chunks = []
    total = 0
    for chunk in resp.iter_content(chunk_size=65536):
        total += len(chunk)
        if total > MAX_DOCUMENT_BYTES:
            raise ValueError("Remote webpage exceeds maximum allowed document size (10 MB).")
        raw_chunks.append(chunk)
    raw_bytes = b"".join(raw_chunks)
    html_text = raw_bytes.decode("utf-8", errors="replace")

    parser = _SafeHTMLTextExtractor()
    parser.feed(html_text)
    cleaned = clean_document_text(parser.get_text())
    if len(cleaned) < 40:
        raise ValueError("Fetched webpage yielded insufficient meaningful text content.")

    return {
        "final_url": current,
        "title": sanitize_untrusted_text(parser.title or urlparse(current).netloc, 240),
        "raw_bytes": raw_bytes,
        "pages": [{"page_reference": "web-1", "text": cleaned}],
        "ocr_used": False,
        "ocr_quality_status": "NOT_NEEDED",
        "is_official": is_official_government_url(current),
    }


def _guard_docx_zip_bomb(file_bytes: bytes) -> None:
    try:
        with zipfile.ZipFile(BytesIO(file_bytes)) as zf:
            total_uncompressed = sum(info.file_size for info in zf.infolist())
            if total_uncompressed > MAX_UNCOMPRESSED_ARCHIVE_BYTES:
                raise ValueError("Archive exceeds safe uncompressed size limit (ZIP bomb protection).")
    except zipfile.BadZipFile as exc:
        raise ValueError("Uploaded DOCX file is corrupted or not a valid OOXML archive.") from exc


def extract_document_pages(file_bytes: bytes, file_name: str) -> Dict[str, Any]:
    """Extract normalized text pages/sections safely from PDF, DOCX, TXT, HTML, or JSON."""
    if not file_bytes:
        raise ValueError("Uploaded document is empty.")
    if len(file_bytes) > MAX_DOCUMENT_BYTES:
        raise ValueError("Document exceeds maximum allowed upload limit (10 MB).")

    ext = (file_name.rsplit(".", 1)[-1] if "." in file_name else "").lower().strip()
    if ext not in {"pdf", "docx", "txt", "html", "htm", "json"}:
        raise ValueError("Unsupported document type. Allowed: pdf, docx, txt, html, json.")

    ocr_used = False
    ocr_quality_status = "NOT_NEEDED"
    pages: List[Dict[str, str]] = []

    if ext == "pdf":
        try:
            reader = PdfReader(BytesIO(file_bytes))
        except Exception as exc:
            raise ValueError(f"Invalid or unreadable PDF document: {exc}") from exc
        for idx, page in enumerate(reader.pages, start=1):
            txt = clean_document_text(page.extract_text() or "")
            if txt:
                pages.append({"page_reference": str(idx), "text": txt})

        total_chars = sum(len(p["text"]) for p in pages)
        if total_chars < 40:
            # Optional OCR path ONLY if pytesseract + pdf2image are actually installed cleanly
            try:
                import pytesseract  # type: ignore
                from pdf2image import convert_from_bytes  # type: ignore

                ocr_used = True
                images = convert_from_bytes(file_bytes, first_page=1, last_page=min(len(reader.pages), 20))
                ocr_pages: List[Dict[str, str]] = []
                for idx, img in enumerate(images, start=1):
                    ocr_txt = clean_document_text(pytesseract.image_to_string(img) or "")
                    if len(ocr_txt) >= 30:
                        ocr_pages.append({"page_reference": f"{idx} (OCR)", "text": ocr_txt})
                if sum(len(p["text"]) for p in ocr_pages) >= 40:
                    pages = ocr_pages
                    ocr_quality_status = "OCR_EXTRACTED_OK"
                else:
                    ocr_quality_status = "INSUFFICIENT_OCR_QUALITY"
                    raise ValueError(
                        "Scanned PDF yielded insufficient readable text even after OCR; please supply a clearer scan or text PDF."
                    )
            except ImportError:
                ocr_used = False
                ocr_quality_status = "INSUFFICIENT_SCANNED_TEXT_OCR_UNAVAILABLE"
                raise ValueError(
                    "Uploaded PDF contains minimal extractable text (appears scanned/image-only) and local OCR dependencies are unavailable; extraction refused rather than claiming OCR success."
                )

    elif ext == "docx":
        _guard_docx_zip_bomb(file_bytes)
        doc = DocxDocument(BytesIO(file_bytes))
        parts = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_txt:
                    parts.append(row_txt)
        cleaned = clean_document_text("\n\n".join(parts))
        if len(cleaned) < 20:
            raise ValueError("DOCX document contained insufficient readable text.")
        pages.append({"page_reference": "1", "text": cleaned})

    elif ext in {"html", "htm"}:
        parser = _SafeHTMLTextExtractor()
        parser.feed(file_bytes.decode("utf-8", errors="replace"))
        cleaned = clean_document_text(parser.get_text())
        if len(cleaned) < 20:
            raise ValueError("HTML document contained insufficient readable text.")
        pages.append({"page_reference": "1", "text": cleaned})

    elif ext == "json":
        try:
            obj = json.loads(file_bytes.decode("utf-8"))
        except Exception as exc:
            raise ValueError(f"Invalid UTF-8 JSON document: {exc}") from exc
        if isinstance(obj, dict):
            records = obj.get("sections") or obj.get("records") or [obj]
        elif isinstance(obj, list):
            records = obj
        else:
            raise ValueError("JSON document must be an object or array of knowledge items.")
        for i, rec in enumerate(records, start=1):
            if isinstance(rec, dict):
                txt = "\n".join(f"{k}: {v}" for k, v in rec.items() if v not in (None, ""))
            else:
                txt = str(rec)
            cleaned = clean_document_text(txt)
            if cleaned:
                pages.append({"page_reference": f"item-{i}", "text": cleaned})

    else:  # txt
        cleaned = clean_document_text(file_bytes.decode("utf-8", errors="replace"))
        if len(cleaned) < 20:
            raise ValueError("TXT document contained insufficient readable text.")
        pages.append({"page_reference": "1", "text": cleaned})

    if not pages:
        raise ValueError("No readable text pages were extracted from the document.")

    return {
        "pages": pages,
        "ocr_used": ocr_used,
        "ocr_quality_status": ocr_quality_status,
    }


def chunk_document_pages(
    pages: List[Dict[str, str]],
    *,
    target_tokens: Optional[int] = None,
    overlap_tokens: Optional[int] = None,
    doc_title: str = "",
) -> List[Dict[str, Any]]:
    """Structure-aware semantic chunker keeping statutory clauses/headings intact within 500–800 tokens."""
    max_tokens = max(250, min(900, target_tokens or settings.RAG_CHUNK_TOKENS))
    overlap = max(40, min(max_tokens // 3, overlap_tokens or settings.RAG_CHUNK_OVERLAP_TOKENS))

    # Build atomic section blocks first so statutory headings stay attached to their clauses
    blocks: List[Dict[str, str]] = []
    current_heading = doc_title or "General Section"

    for page in pages:
        p_ref = page.get("page_reference", "1")
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", page.get("text", "")) if p.strip()]
        for para in paragraphs:
            first_line = para.splitlines()[0].strip()
            if _SECTION_HEADING_RE.match(first_line) and len(first_line) <= 140:
                current_heading = first_line.lstrip("#").strip()
            blocks.append({
                "page_reference": p_ref,
                "section_identifier": current_heading[:180],
                "text": para,
            })

    chunks: List[Dict[str, Any]] = []
    buf_texts: List[str] = []
    buf_tokens = 0
    buf_page = blocks[0]["page_reference"] if blocks else "1"
    buf_section = blocks[0]["section_identifier"] if blocks else (doc_title or "Overview")

    def _flush() -> None:
        nonlocal buf_texts, buf_tokens
        if not buf_texts:
            return
        combined = "\n\n".join(buf_texts).strip()
        chunks.append({
            "chunk_index": len(chunks),
            "section_identifier": buf_section,
            "page_reference": buf_page,
            "token_count": _estimate_tokens(combined),
            "chunk_text": combined,
            "chunk_hash": hashlib.sha256(combined.encode("utf-8")).hexdigest(),
        })
        # Carry tail overlap paragraphs up to `overlap` tokens cleanly
        tail: List[str] = []
        tail_toks = 0
        for p in reversed(buf_texts):
            pt = _estimate_tokens(p)
            if tail_toks + pt <= overlap:
                tail.insert(0, p)
                tail_toks += pt
            else:
                break
        buf_texts = tail
        buf_tokens = tail_toks

    for blk in blocks:
        ptok = _estimate_tokens(blk["text"])
        if buf_texts and (buf_tokens + ptok > max_tokens or blk["section_identifier"] != buf_section and buf_tokens >= max_tokens // 2):
            _flush()
            if not buf_texts:
                buf_page = blk["page_reference"]
                buf_section = blk["section_identifier"]
        if not buf_texts:
            buf_page = blk["page_reference"]
            buf_section = blk["section_identifier"]
        buf_texts.append(blk["text"])
        buf_tokens += ptok

        # Handle unusually long single paragraph exceeding max_tokens cleanly by sentence grouping
        if buf_tokens > int(max_tokens * 1.15):
            sentences = re.split(r"(?<=[.!?।])\s+", "\n\n".join(buf_texts))
            buf_texts = []
            buf_tokens = 0
            for sent in sentences:
                s_tok = _estimate_tokens(sent)
                if buf_texts and buf_tokens + s_tok > max_tokens:
                    _flush()
                buf_texts.append(sent)
                buf_tokens += s_tok

    if buf_texts:
        combined = "\n\n".join(buf_texts).strip()
        # Avoid emitting duplicate chunk identical to trailing chunk from overlap alone
        if not chunks or combined != chunks[-1]["chunk_text"]:
            chunks.append({
                "chunk_index": len(chunks),
                "section_identifier": buf_section,
                "page_reference": buf_page,
                "token_count": _estimate_tokens(combined),
                "chunk_text": combined,
                "chunk_hash": hashlib.sha256(combined.encode("utf-8")).hexdigest(),
            })

    return chunks


def _persist_document_and_chunks(
    db: Session,
    *,
    doc_code: str,
    title: str,
    issuing_authority: str,
    official_source_url: Optional[str],
    document_category: str,
    department: Optional[str],
    service_name: Optional[str],
    document_version: str,
    publication_date: Optional[str],
    effective_date: Optional[str],
    expiry_or_superseded_date: Optional[str],
    language: Optional[str],
    source_classification: str,
    content_hash: str,
    pages: List[Dict[str, str]],
    uploaded_by: Optional[int],
    initial_status: str = "PENDING_VERIFICATION",
    ocr_used: bool = False,
    ocr_quality_status: str = "NOT_NEEDED",
    allow_external_embed: bool = True,
) -> KnowledgeDocument:
    existing_dup = (
        db.query(KnowledgeDocument)
        .filter(
            KnowledgeDocument.document_hash == content_hash,
            KnowledgeDocument.verification_status.notin_(["REJECTED", "ARCHIVED"]),
        )
        .first()
    )
    if existing_dup:
        raise ValueError(
            f"Duplicate knowledge document detected (matches '{existing_dup.doc_code}' — {existing_dup.title})."
        )

    full_sample = "\n".join(p["text"] for p in pages[:2])
    lang_code = (language or "").strip() or detect_language(full_sample) or "en"
    chunks = chunk_document_pages(pages, doc_title=title)

    doc = KnowledgeDocument(
        doc_code=sanitize_untrusted_text(doc_code or f"DOC-{uuid.uuid4().hex[:10].upper()}", 80),
        title=sanitize_untrusted_text(title, 255),
        issuing_authority=sanitize_untrusted_text(issuing_authority, 200),
        official_source_url=official_source_url,
        document_category=document_category if document_category in DOC_CATEGORIES else "sakala_rule",
        department=sanitize_untrusted_text(department or "", 150) or None,
        service_name=sanitize_untrusted_text(service_name or "", 180) or None,
        document_version=sanitize_untrusted_text(document_version or "1.0", 40),
        publication_date=publication_date or None,
        effective_date=effective_date or None,
        expiry_or_superseded_date=expiry_or_superseded_date or None,
        verification_status=initial_status,
        document_hash=content_hash,
        language=lang_code,
        uploaded_by=uploaded_by,
        source_classification=source_classification,
        ocr_used=ocr_used,
        ocr_quality_status=ocr_quality_status,
        chunk_count=len(chunks),
        embedding_status="PENDING",
    )
    db.add(doc)
    db.flush()

    for ch in chunks:
        db.add(
            KnowledgeChunk(
                doc_id=doc.doc_id,
                chunk_index=ch["chunk_index"],
                section_identifier=ch["section_identifier"],
                page_reference=ch["page_reference"],
                language=lang_code,
                department=doc.department,
                service_name=doc.service_name,
                document_category=doc.document_category,
                verification_status=initial_status,
                effective_date=doc.effective_date,
                token_count=ch["token_count"],
                chunk_text=ch["chunk_text"],
                chunk_hash=ch["chunk_hash"],
                retrieval_metadata_json=json.dumps(
                    {
                        "doc_code": doc.doc_code,
                        "issuing_authority": doc.issuing_authority,
                        "official_source_url": doc.official_source_url,
                        "source_classification": doc.source_classification,
                    },
                    ensure_ascii=False,
                ),
            )
        )

    if uploaded_by:
        db.add(AuditLog(user_id=uploaded_by, action=f"KB_DOCUMENT_INGEST:{doc.doc_code}:{initial_status}"))
    db.commit()
    db.refresh(doc)

    # Generate chunk embeddings cleanly without blocking if external embedding API fails
    embedding_service.sync_document_chunks(db, doc_id=doc.doc_id, allow_external=allow_external_embed)
    db.refresh(doc)
    return doc


def ingest_uploaded_knowledge_document(
    db: Session,
    *,
    file_bytes: bytes,
    file_name: str,
    title: str,
    issuing_authority: str,
    official_source_url: Optional[str],
    document_category: str,
    department: Optional[str],
    service_name: Optional[str],
    document_version: str,
    publication_date: Optional[str],
    effective_date: Optional[str],
    language: Optional[str],
    source_classification: str,
    uploaded_by: int,
) -> KnowledgeDocument:
    """Ingest uploaded government document into PENDING_VERIFICATION status (never auto-VERIFIED)."""
    if official_source_url:
        ok, safe_url = validate_safe_external_url(official_source_url)
        if not ok:
            raise ValueError(f"Unsafe official_source_url: {safe_url}")
        official_source_url = safe_url

    extracted = extract_document_pages(file_bytes, file_name)
    content_hash = hashlib.sha256(file_bytes).hexdigest()
    doc_code = f"KBDOC-{uuid.uuid4().hex[:8].upper()}"

    return _persist_document_and_chunks(
        db,
        doc_code=doc_code,
        title=title,
        issuing_authority=issuing_authority,
        official_source_url=official_source_url,
        document_category=document_category,
        department=department,
        service_name=service_name,
        document_version=document_version,
        publication_date=publication_date,
        effective_date=effective_date,
        expiry_or_superseded_date=None,
        language=language,
        source_classification=source_classification,
        content_hash=content_hash,
        pages=extracted["pages"],
        uploaded_by=uploaded_by,
        initial_status="PENDING_VERIFICATION",
        ocr_used=extracted["ocr_used"],
        ocr_quality_status=extracted["ocr_quality_status"],
    )


def ingest_verified_webpage(
    db: Session,
    *,
    url: str,
    title: Optional[str],
    issuing_authority: str,
    document_category: str,
    department: Optional[str],
    service_name: Optional[str],
    effective_date: Optional[str],
    allow_unofficial: bool,
    uploaded_by: int,
) -> KnowledgeDocument:
    """Fetch official webpage safely (with SSRF defense) and stage in PENDING_VERIFICATION."""
    fetched = fetch_verified_webpage(url, allow_unofficial=allow_unofficial)
    content_hash = hashlib.sha256(fetched["raw_bytes"]).hexdigest()
    doc_code = f"KBWEB-{uuid.uuid4().hex[:8].upper()}"

    return _persist_document_and_chunks(
        db,
        doc_code=doc_code,
        title=title or fetched["title"],
        issuing_authority=issuing_authority,
        official_source_url=fetched["final_url"],
        document_category=document_category,
        department=department,
        service_name=service_name,
        document_version="web-snapshot-1.0",
        publication_date=effective_date,
        effective_date=effective_date,
        expiry_or_superseded_date=None,
        language=None,
        source_classification="VERIFIED_PUBLIC_GOVERNMENT" if fetched["is_official"] else "SYNTHETIC_DEMONSTRATION",
        content_hash=content_hash,
        pages=fetched["pages"],
        uploaded_by=uploaded_by,
        initial_status="PENDING_VERIFICATION",
    )


def update_document_lifecycle_status(
    db: Session,
    *,
    doc_id: int,
    new_status: str,
    admin_user: User,
    superseded_by_doc_id: Optional[int] = None,
    expiry_date: Optional[str] = None,
    rejection_note: Optional[str] = None,
) -> KnowledgeDocument:
    """Transition KnowledgeDocument status & propagate verification_status onto child chunks cleanly."""
    target = new_status.strip().upper()
    if target not in DOC_LIFECYCLE_STATUSES:
        raise ValueError(f"Unsupported verification status: {new_status}")

    doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.doc_id == doc_id).first()
    if not doc:
        raise ValueError("Knowledge document not found.")

    doc.verification_status = target
    if superseded_by_doc_id is not None:
        doc.superseded_by_doc_id = superseded_by_doc_id
    if expiry_date is not None:
        doc.expiry_or_superseded_date = expiry_date
    if target == "REJECTED" and rejection_note:
        doc.ingestion_error = sanitize_untrusted_text(rejection_note, 1000)

    db.query(KnowledgeChunk).filter(KnowledgeChunk.doc_id == doc.doc_id).update({"verification_status": target})
    db.add(AuditLog(user_id=admin_user.id, action=f"KB_DOCUMENT_STATUS:{doc.doc_code}:{target}"))
    db.commit()
    db.refresh(doc)
    return doc


def bootstrap_verified_baseline_knowledge(db: Session, *, allow_external_embed: bool = False) -> int:
    """Idempotently populate verified Sakala service & statutory procedural chunks from rules_catalog.json."""
    if db.query(KnowledgeDocument).first():
        return 0

    catalog_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ai", "rules_catalog.json")
    if not os.path.exists(catalog_path):
        return 0

    with open(catalog_path, "r", encoding="utf-8") as f:
        rules = json.load(f)

    created = 0
    for rule in rules:
        code = rule.get("service_code") or f"RULE-{created + 1}"
        svc_name = rule.get("service_name", "Government Service")
        svc_kn = rule.get("service_name_kn", "")
        dept = rule.get("department", "Government of Karnataka")
        steps = "\n".join(f"- {s}" for s in rule.get("steps_en", []))
        steps_kn = "\n".join(f"- {s}" for s in rule.get("steps_kn", []))
        docs_list = ", ".join(rule.get("required_documents", []))

        text_body = (
            f"Section 1 — Service Overview: {svc_name} ({svc_kn})\n"
            f"Department: {dept}\n"
            f"Statutory Basis: {rule.get('statutory_act')}\n"
            f"Notified Sakala SLA Deadline: {rule.get('sla_days')} working days\n"
            f"Designated Officer: {rule.get('designated_officer')} | First Appellate Authority: {rule.get('first_appellate')} | Second Appellate: {rule.get('second_appellate')}\n"
            f"Compensation / Penalty Clause: {rule.get('penalty_clause')}\n"
            f"Purpose: {rule.get('purpose_en')}\n"
            f"Eligibility: {rule.get('eligibility_en')}\n"
            f"Required Documents: {docs_list}\n"
            f"Official Portal: {rule.get('official_portal_url')}\n\n"
            f"Section 2 — Step-by-Step Application Procedure:\n{steps}\n\n"
            f"Section 3 — Kannada Summary & Steps ({svc_kn}):\n"
            f"ಉದ್ದೇಶ: {rule.get('purpose_kn', '')}\n{steps_kn}\n"
            f"Tracking: {rule.get('tracking_procedure_en', '')}"
        )
        content_hash = hashlib.sha256(text_body.encode("utf-8")).hexdigest()
        _persist_document_and_chunks(
            db,
            doc_code=f"CATALOG-{code}",
            title=f"{svc_name} ({svc_kn}) — Verified Sakala Service Rule",
            issuing_authority=rule.get("source_title") or "Karnataka Sakala Mission / Seva Sindhu",
            official_source_url=rule.get("source_url") or rule.get("official_portal_url"),
            document_category="sakala_rule",
            department=dept,
            service_name=svc_name,
            document_version="2026.1",
            publication_date="2026-01-01",
            effective_date="2026-01-01",
            expiry_or_superseded_date=None,
            language="en",
            source_classification="VERIFIED_PUBLIC_GOVERNMENT",
            content_hash=content_hash,
            pages=[{"page_reference": "Catalog-1", "text": text_body}],
            uploaded_by=None,
            initial_status="VERIFIED",
            allow_external_embed=allow_external_embed,
        )
        created += 1

    # Add grounded statutory overview documents referencing verified portals cleanly (no fabricated sections)
    statutory_docs = [
        {
            "doc_code": "STAT-RTI-2005-KA",
            "title": "Right to Information (RTI) Act, 2005 & Karnataka RTI Portal Filing Overview",
            "issuing_authority": "Department of Personnel and Administrative Reforms (Karnataka RTI Online)",
            "official_source_url": "https://rtionline.karnataka.gov.in/",
            "document_category": "rti_guide",
            "department": "DPAR / Karnataka Information Commission",
            "service_name": "RTI Application & First Appeal",
            "text": (
                "Section 6(1) Request for Information: Citizens may file an application in English, Hindi, or official regional language (Kannada in Karnataka) "
                "requesting existing public records or file movement status from the Public Information Officer (PIO).\n\n"
                "Section 7(1) Disposal Timeframe: Standard statutory timeline for PIO disposal is 30 days from receipt of request (or 48 hours where life or liberty is concerned).\n\n"
                "Section 19 First Appeal: If no response is received within 30 days or the citizen is aggrieved by the PIO's decision, a First Appeal may be filed before the First Appellate Authority within 30 days. "
                "Official filing portal for Karnataka state departments: https://rtionline.karnataka.gov.in/."
            ),
        },
        {
            "doc_code": "STAT-LOKAYUKTA-KA",
            "title": "Karnataka Lokayukta & Janaspandana iPGRS Grievance Redressal Channels",
            "issuing_authority": "Karnataka Lokayukta & e-Governance Janaspandana Cell",
            "official_source_url": "https://lokayukta.karnataka.gov.in/",
            "document_category": "lokayukta_guide",
            "department": "Karnataka Lokayukta / DPAR",
            "service_name": "Grievance Escalation & Maladministration Redressal",
            "text": (
                "Section 1 — Janaspandana / iPGRS Grievance Portal (https://ipgrs.karnataka.gov.in/): Primary integrated public grievance portal of the Government of Karnataka "
                "for service delivery delays, citizen charter grievances, and departmental follow-up.\n\n"
                "Section 2 — Karnataka Lokayukta Statutory Escalation (https://lokayukta.karnataka.gov.in/): Independent statutory ombudsman institution under the Karnataka Lokayukta Act "
                "handling formal complaints supported by evidence regarding maladministration, persistent unexplained delay, or abuse of authority. Janadrishti prepares evidence-based drafts without declaring unverified allegations as verdicts."
            ),
        },
    ]
    for item in statutory_docs:
        h = hashlib.sha256(item["text"].encode("utf-8")).hexdigest()
        _persist_document_and_chunks(
            db,
            doc_code=item["doc_code"],
            title=item["title"],
            issuing_authority=item["issuing_authority"],
            official_source_url=item["official_source_url"],
            document_category=item["document_category"],
            department=item["department"],
            service_name=item["service_name"],
            document_version="2026.1",
            publication_date="2026-01-01",
            effective_date="2026-01-01",
            expiry_or_superseded_date=None,
            language="en",
            source_classification="VERIFIED_PUBLIC_GOVERNMENT",
            content_hash=h,
            pages=[{"page_reference": "Statutory-1", "text": item["text"]}],
            uploaded_by=None,
            initial_status="VERIFIED",
            allow_external_embed=allow_external_embed,
        )
        created += 1

    return created
