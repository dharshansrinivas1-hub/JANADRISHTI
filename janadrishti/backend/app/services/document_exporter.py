"""Multilingual PDF (fpdf2 + HarfBuzz OpenType shaping) and DOCX (python-docx) exporter."""

import glob
import io
import os
from typing import List, Optional, Tuple

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from fpdf import FPDF

from app.services.multilingual_writer import is_rtl_language


def _find_first_existing(patterns: List[str]) -> Optional[str]:
    for pat in patterns:
        if "*" in pat:
            matches = sorted(glob.glob(pat))
            if matches:
                return matches[0]
        elif os.path.exists(pat):
            return pat
    return None


def _discover_multilingual_fonts() -> List[Tuple[str, str]]:
    """
    Locate true OpenType/TrueType fonts on macOS (AssetsV2 + Supplemental) and Linux
    so Indian scripts + Urdu RTL shape accurately via HarfBuzz in fpdf2.
    """
    font_candidates = [
        ("BaseArial", [
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]),
        ("Kannada", [
            "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/NotoSerifKannada.ttc",
            "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/BalooTammaKannada.ttc",
            "/System/Library/Fonts/Supplemental/Kannada Sangam MN.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf",
        ]),
        ("Devanagari", [
            "/System/Library/Fonts/Kohinoor.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        ]),
        ("Tamil", [
            "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/TiroTamil.ttc",
            "/System/Library/Fonts/Supplemental/Tamil Sangam MN.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf",
        ]),
        ("Telugu", [
            "/System/Library/Fonts/KohinoorTelugu.ttc",
            "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/TiroTelugu.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
        ]),
        ("Malayalam", [
            "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/BalooChettanMalayalam.ttc",
            "/System/Library/Fonts/Supplemental/Malayalam Sangam MN.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansMalayalam-Regular.ttf",
        ]),
        ("Bangla", [
            "/System/Library/Fonts/KohinoorBangla.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf",
        ]),
        ("Gujarati", [
            "/System/Library/Fonts/KohinoorGujarati.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansGujarati-Regular.ttf",
        ]),
        ("Gurmukhi", [
            "/System/Library/Fonts/Supplemental/Gurmukhi Sangam MN.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansGurmukhi-Regular.ttf",
        ]),
        ("Oriya", [
            "/System/Library/Fonts/Supplemental/Oriya Sangam MN.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansOriya-Regular.ttf",
        ]),
        ("Urdu", [
            "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/BalooBhaijaanUrdu-Regular.ttf",
            "/System/Library/Fonts/Supplemental/Al Nile.ttc",
            "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
        ]),
        ("OlChiki", [
            "/System/Library/Fonts/Supplemental/NotoSansOlChiki-Regular.ttf",
            "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/NotoSansOlChiki*.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansOlChiki-Regular.ttf",
        ]),
        ("MeeteiMayek", [
            "/System/Library/Fonts/Supplemental/NotoSansMeeteiMayek-Regular.ttf",
            "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/NotoSansMeeteiMayek*.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansMeeteiMayek-Regular.ttf",
        ]),
    ]
    resolved: List[Tuple[str, str]] = []
    for name, paths in font_candidates:
        found = _find_first_existing(paths)
        if found:
            resolved.append((name, found))
    return resolved


def export_document_pdf(title: str, content: str, language: str = "English") -> bytes:
    """Render Unicode / Indic / RTL Urdu PDF using fpdf2 + HarfBuzz shaping."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    fonts = _discover_multilingual_fonts()
    loaded_names: List[str] = []
    for fname, fpath in fonts:
        try:
            pdf.add_font(fname, "", fpath)
            loaded_names.append(fname)
        except Exception:
            continue

    if loaded_names:
        primary = loaded_names[0]
        fallbacks = loaded_names[1:]
        pdf.set_font(primary, "", 11)
        if fallbacks:
            pdf.set_fallback_fonts(fallbacks)
    else:
        pdf.set_font("Helvetica", "", 11)

    rtl_doc = is_rtl_language(language, content)

    # Header block (always LTR brand header)
    pdf.set_text_shaping(use_shaping_engine=True, direction="ltr")
    pdf.set_font_size(14)
    pdf.multi_cell(pdf.epw, 8, title or "Janadrishti Document", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font_size(9)
    pdf.set_text_color(100, 116, 139)
    pdf.multi_cell(pdf.epw, 6, f"Janadrishti (ಜನದೃಷ್ಟಿ) | Language: {language}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_draw_color(203, 213, 225)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(5)

    # Document Body with per-paragraph direction detection
    pdf.set_text_color(15, 23, 42)
    pdf.set_font_size(11)

    for line in (content or "").splitlines():
        if not line.strip():
            pdf.ln(4)
            continue
        line_rtl = rtl_doc or is_rtl_language(None, line)
        direction = "rtl" if line_rtl else "ltr"
        align = "R" if line_rtl else "L"
        pdf.set_text_shaping(use_shaping_engine=True, direction=direction)
        pdf.multi_cell(pdf.epw, 7, line, align=align, new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


def _set_paragraph_bidi(paragraph) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    pPr.append(bidi)


def export_document_docx(title: str, content: str, language: str = "English") -> bytes:
    """Render full-Unicode DOCX document preserving Indian scripts and RTL Urdu paragraph layout."""
    doc = Document()

    style = doc.styles["Normal"]
    style.font.name = "Arial Unicode MS"
    style.font.size = Pt(11)

    heading = doc.add_heading(title or "Janadrishti Document", level=1)
    heading.runs[0].font.size = Pt(15)

    meta = doc.add_paragraph(f"Generated via Janadrishti (ಜನದೃಷ್ಟಿ) | Language: {language}")
    meta.runs[0].font.size = Pt(9)

    rtl_doc = is_rtl_language(language, content)
    for line in (content or "").splitlines():
        p = doc.add_paragraph(line)
        if rtl_doc or is_rtl_language(None, line):
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            _set_paragraph_bidi(p)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()
