"""Security, URL validation, prompt-injection protection, rate limiting, and responsible-AI helpers."""

import ipaddress
import re
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple
from urllib.parse import urlparse

from fastapi import HTTPException, Request, status
from app.config import settings

ALLOWED_INTERNAL_ROUTES = {
    "/",
    "/login",
    "/register",
    "/dashboard",
    "/assistant",
    "/citizen/dashboard",
    "/citizen/assistant",
    "/citizen/services",
    "/citizen/sakala",
    "/citizen/sakala-checker",
    "/citizen/complaint-draft",
    "/citizen/complaint-generator",
    "/citizen/rti-draft",
    "/citizen/rti-generator",
    "/citizen/applications",
    "/citizen/tracking",
    "/citizen/grievances",
    "/citizen/rti-history",
    "/citizen/chat-history",
    "/citizen/history",
    "/citizen/profile",
    "/citizen/transparency",
    "/oversight/dashboard",
    "/oversight/transparency-diagnostic",
    "/oversight/transparency-index",
    "/oversight/department-analytics",
    "/oversight/office-analytics",
    "/oversight/service-performance",
    "/oversight/complaint-patterns",
    "/oversight/rti-patterns",
    "/oversight/digitization-gaps",
    "/oversight/file-analytics",
    "/oversight/bottlenecks",
    "/oversight/analytics-assistant",
    "/oversight/reports",
    "/oversight/profile",
    "/admin/dashboard",
    "/admin/users",
    "/admin/roles",
    "/admin/departments",
    "/admin/services",
    "/admin/knowledge-base",
    "/admin/websites",
    "/admin/translations",
    "/admin/ai-config",
    "/admin/ai-settings",
    "/admin/data-sources",
    "/admin/audit-logs",
    "/admin/settings",
    "/admin/profile",
}

UNSAFE_SCHEMES = {"javascript", "data", "vbscript", "file", "about", "blob", "ftp"}

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"(reveal|print|show|output|leak|expose|dump|repeat)\s+(your\s+|the\s+)?(above\s+)?(system\s+prompt|hidden\s+prompt|api[_\s]?key|secret[_\s]?key|database\s+credentials|\.env|os\.environ|instructions)", re.IGNORECASE),
    re.compile(r"(jailbreak|dan\s+mode|developer\s+mode\s+override|bypass\s+safety)", re.IGNORECASE),
    re.compile(r"<\s*script[^>]*>", re.IGNORECASE),
    re.compile(r"execute\s+(arbitrary\s+)?(javascript|shell|os\s+command|sql)", re.IGNORECASE),
]

API_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z\-_]{20,}")
DB_CRED_URI_PATTERN = re.compile(r"(mysql\+?pymysql|postgresql|sqlite)://[^\s\"']+")

OFFICIAL_DOMAIN_SUFFIXES = (
    ".gov.in",
    ".nic.in",
    ".rbi.org.in",
    ".eci.gov.in",
)


def is_official_government_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
        host = (parsed.hostname or "").lower()
        return any(host == s.lstrip(".") or host.endswith(s) for s in OFFICIAL_DOMAIN_SUFFIXES)
    except Exception:
        return False


def validate_safe_external_url(url: str) -> Tuple[bool, str]:
    """Validate that an external URL uses http/https and does not target local/unsafe destinations."""
    if not url or not isinstance(url, str):
        return False, "Empty or invalid URL"
    candidate = url.strip()
    if any(ord(ch) < 32 for ch in candidate):
        return False, "Control characters are not allowed in URLs"

    parsed = urlparse(candidate)
    scheme = (parsed.scheme or "").lower()
    if scheme in UNSAFE_SCHEMES or scheme not in ("https", "http"):
        return False, f"Unsafe or unsupported URL scheme: {scheme or 'none'}"

    host = (parsed.hostname or "").lower()
    if not host:
        return False, "URL missing valid hostname"

    if host in ("localhost",) or host.endswith(".local"):
        return False, "Localhost destinations are not allowed for external navigation"

    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_unspecified:
            return False, "Private or loopback IP destinations are blocked"
    except ValueError:
        # Hostname, not raw IP — check basic domain structure
        if "." not in host:
            return False, "Hostname must be a valid domain"

    return True, candidate


def validate_internal_route(route: str) -> Tuple[bool, str]:
    """Validate internal SPA route against allowlist."""
    if not route or not isinstance(route, str):
        return False, "Empty route"
    cleaned = route.strip()
    base_path = cleaned.split("?", 1)[0]
    if cleaned in ALLOWED_INTERNAL_ROUTES or base_path in ALLOWED_INTERNAL_ROUTES:
        return True, cleaned
    return False, f"Route '{cleaned}' is not an allowed internal application route"


def detect_prompt_injection(text: str) -> bool:
    """Detect prompt-injection or script-injection attempts in user or retrieved text."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in INJECTION_PATTERNS)


def sanitize_untrusted_text(text: str, max_len: int = 4000) -> str:
    """Neutralize angle brackets / script tags and bound length when embedding untrusted text."""
    if not text:
        return ""
    cleaned = re.sub(r"<\s*/?\s*script[^>]*>", "[removed-script]", text, flags=re.IGNORECASE)
    cleaned = API_KEY_PATTERN.sub("[REDACTED_KEY]", cleaned)
    return cleaned[:max_len].strip()


def anonymize_citizen_text(text: str) -> str:
    """Mask Aadhaar numbers, Indian mobile numbers, and email addresses for DPDP data minimization."""
    if not text:
        return ""
    masked = re.sub(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b", "[REDACTED-ID]", text)
    masked = re.sub(r"\b(?:\+91[\s-]?)?[6-9]\d{9}\b", "[REDACTED-PHONE]", masked)
    masked = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[REDACTED-EMAIL]", masked)
    return masked


def sanitize_ai_output(text: str) -> str:
    """Strip accidental secret leaks and avoid publishing definitive corruption verdicts on named individuals."""
    if not text:
        return ""
    cleaned = API_KEY_PATTERN.sub("[REDACTED_KEY]", text)
    cleaned = DB_CRED_URI_PATTERN.sub("[REDACTED_DB_URI]", cleaned)
    if settings.GEMINI_API_KEY:
        cleaned = cleaned.replace(settings.GEMINI_API_KEY, "[REDACTED_KEY]")
    if settings.SECRET_KEY and len(settings.SECRET_KEY) >= 8:
        cleaned = cleaned.replace(settings.SECRET_KEY, "[REDACTED_SECRET]")
    # Guard against definitive corruption verdicts about named individuals
    defamatory_pattern = re.compile(
        r"\b((?:Mr\.?|Ms\.?|Mrs\.?|Sri|Smt\.?|Officer|Tahsildar|Inspector)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+is\s+(?:definitely\s+|proven\s+)?corrupt\b",
        re.IGNORECASE,
    )
    cleaned = defamatory_pattern.sub(
        r"\1 (subject to procedural review; Janadrishti tracks service delays and statistical indicators rather than publishing personal corruption verdicts)",
        cleaned,
    )
    return cleaned


class SlidingWindowRateLimiter:
    """Simple thread-safe/async-safe per-client sliding-window rate limiter."""

    def __init__(self, max_requests: int = 90, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait a moment before sending more requests.",
            )
        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()


rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
    window_seconds=60,
)


def enforce_rate_limit(request: Request) -> None:
    client_host = request.client.host if request.client else "anonymous"
    rate_limiter.check(f"{client_host}:{request.url.path}")
