"""Live web search integration using Gemini Search Grounding with safe fallback & source classification."""

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List
import requests
from app.config import settings
from app.security import (
    detect_prompt_injection,
    is_official_government_url,
    sanitize_untrusted_text,
    validate_safe_external_url,
)

logger = logging.getLogger(__name__)

CURRENT_INFO_TRIGGERS = (
    "latest", "recent", "current", "today", "2025", "2026", "new scheme",
    "notification", "recruitment", "deadline", "last date", "update",
    "news", "announcement", "circular", "budget", "eligibility", "changed",
    "ಇತ್ತೀಚಿನ", "ಹೊಸ ಯೋಜನೆ", "ಅಧಿಸೂಚನೆ", "ಕೊನೆಯ ದಿನಾಂಕ",
)


def needs_live_search(query: str) -> bool:
    q = (query or "").lower()
    return any(t in q for t in CURRENT_INFO_TRIGGERS)


def _classify_source(url: str) -> Dict[str, Any]:
    official = is_official_government_url(url)
    return {
        "is_official": official,
        "source_type": "official_live_web" if official else "unverified_web",
    }


def search_public_web(query: str, max_results: int = 4) -> Dict[str, Any]:
    """
    Perform lightweight public web lookup (DuckDuckGo Instant Answer API) when Gemini grounding
    is unavailable. Never pretends live search succeeded if network/provider fails.
    """
    clean_q = sanitize_untrusted_text(query, max_len=250)
    if not clean_q:
        return {
            "available": False,
            "status": "empty_query",
            "results": [],
            "message": "Search query was empty.",
        }

    try:
        resp = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": clean_q, "format": "json", "no_html": 1, "skip_disambig": 1},
            timeout=5,
            headers={"User-Agent": "Janadrishti-GovTransparency/2.0"},
        )
        if resp.status_code != 200:
            return {
                "available": False,
                "status": f"http_{resp.status_code}",
                "results": [],
                "message": "Live search provider returned a non-200 status.",
            }
        payload = resp.json()
        results: List[Dict[str, Any]] = []
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        abstract_url = payload.get("AbstractURL") or ""
        abstract_text = payload.get("AbstractText") or ""
        heading = payload.get("Heading") or clean_q
        if abstract_url and abstract_text:
            ok, safe_url = validate_safe_external_url(abstract_url)
            if ok and not detect_prompt_injection(abstract_text):
                meta = _classify_source(safe_url)
                results.append({
                    "title": sanitize_untrusted_text(heading, 140),
                    "url": safe_url,
                    "snippet": sanitize_untrusted_text(abstract_text, 400),
                    "date": today,
                    **meta,
                })

        for topic in payload.get("RelatedTopics", []):
            if len(results) >= max_results:
                break
            if isinstance(topic, dict) and topic.get("FirstURL") and topic.get("Text"):
                ok, safe_url = validate_safe_external_url(topic["FirstURL"])
                snippet = sanitize_untrusted_text(topic["Text"], 350)
                if ok and not detect_prompt_injection(snippet):
                    meta = _classify_source(safe_url)
                    results.append({
                        "title": snippet.split(" - ")[0][:120],
                        "url": safe_url,
                        "snippet": snippet,
                        "date": today,
                        **meta,
                    })

        # Prioritize official .gov.in / .nic.in links first
        results.sort(key=lambda r: 1 if r.get("is_official") else 0, reverse=True)

        if not results:
            return {
                "available": True,
                "status": "no_instant_results",
                "results": [],
                "message": "Live lookup completed but returned no instant web summary for this query.",
            }

        return {
            "available": True,
            "status": "ok",
            "results": results[:max_results],
            "message": f"Retrieved {len(results[:max_results])} web result(s).",
        }
    except Exception as exc:
        logger.warning(f"Live public web search unavailable: {type(exc).__name__}")
        return {
            "available": False,
            "status": "unavailable",
            "results": [],
            "message": "Live web search is currently unavailable in this environment (offline or network restricted).",
        }
