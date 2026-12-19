"""Gemini SDK (google-genai) client + grounded Sakala RAG engine for Janadrishti."""

import json
import logging
import os
import random
import re
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Generator, List, Optional

from google import genai
from google.genai import types

from app.ai.language import normalize_multilingual_query
from app.ai.prompts import (
    CORE_SYSTEM_INSTRUCTION,
    INTENT_CLASSIFICATION_SYSTEM,
    LETTER_GENERATION_SYSTEM,
    NL_QUERY_SYSTEM,
)
from app.config import refresh_env_if_changed, settings
from app.security import sanitize_ai_output, sanitize_untrusted_text

logger = logging.getLogger(__name__)


class JanadrishtiAI:
    def __init__(self):
        self.api_key: str = settings.GEMINI_API_KEY
        self.model_name: str = settings.GEMINI_MODEL
        self.fallback_models: List[str] = settings.GEMINI_FALLBACK_MODELS or [
            "gemini-2.5-flash",
            "gemini-3.7-flash",
            "gemini-3.8-flash",
            "gemini-3.5-flash",
            "gemini-3.6-flash",
        ]
        self.client: Optional[genai.Client] = None
        self.has_api: bool = False
        self.last_error: Optional[str] = None
        # Phase 9 Gemini Resilience: Circuit Breaker state
        self._consecutive_failures: int = 0
        self._circuit_open_until: float = 0.0
        self._circuit_failure_threshold: int = 3
        self._circuit_cooldown_seconds: float = 30.0
        self._total_fallback_events: int = 0

        # Load local RAG Sakala rules catalog
        self.rules: List[Dict[str, Any]] = []
        try:
            catalog_path = os.path.join(os.path.dirname(__file__), "rules_catalog.json")
            if os.path.exists(catalog_path):
                with open(catalog_path, "r", encoding="utf-8") as f:
                    self.rules = json.load(f)
                logger.info(f"RAG rules catalog loaded with {len(self.rules)} entries.")
            else:
                logger.warning("RAG rules catalog not found! Running with empty rules list.")
        except Exception as exc:
            logger.error(f"Error loading rules catalog: {type(exc).__name__}")

        self._init_client()

    def _init_client(self) -> None:
        self.api_key = (settings.GEMINI_API_KEY or "").strip()
        if not self.api_key:
            self.client = None
            self.has_api = False
            self.last_error = "GEMINI_API_KEY is not configured."
            logger.info("No GEMINI_API_KEY configured. Running in grounded offline RAG mode.")
            return

        try:
            timeout_ms = max(3000, int(settings.GEMINI_TIMEOUT_SECONDS * 1000))
            self.client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
            self.has_api = True
            self.last_error = None
            logger.info(f"google.genai Client initialized (model={self.model_name}).")
        except Exception as exc:
            self.client = None
            self.has_api = False
            self.last_error = f"Client initialization error: {type(exc).__name__}"
            logger.error(f"Failed to configure google.genai Client: {type(exc).__name__}")

    def refresh_if_env_updated(self) -> bool:
        """Hot-reload Gemini client automatically when .env changes on disk."""
        if refresh_env_if_changed():
            self.model_name = settings.GEMINI_MODEL
            self.fallback_models = settings.GEMINI_FALLBACK_MODELS or [
                "gemini-2.5-flash",
                "gemini-3.1-flash-lite",
                "gemini-4-hydrogen",
                "gemma-4-26b-a4b-it",
            ]
            self._init_client()
            return True
        return False

    def reconfigure(self, api_key: Optional[str] = None, model_name: Optional[str] = None) -> None:
        """Allow dynamic reconfiguration (useful in tests or runtime env updates)."""
        if api_key is not None:
            settings.GEMINI_API_KEY = api_key
        if model_name is not None:
            self.model_name = model_name
        self._init_client()

    def _candidate_models(self) -> List[str]:
        candidates = [self.model_name] + list(self.fallback_models or []) + [
            "gemini-3.1-flash-lite",
            "gemini-4-hydrogen",
            "gemma-4-26b-a4b-it",
        ]
        deprecated = {"gemini-1.5-flash", "gemini-1.5-pro", "gemini-2.0-flash", "gemini-2.0-flash-lite"}
        seen = set()
        ordered: List[str] = []
        for m in candidates:
            clean = (m or "").strip()
            if clean and clean not in deprecated and clean not in seen:
                seen.add(clean)
                ordered.append(clean)
        return ordered

    def _is_retryable_error(self, exc: Exception) -> bool:
        msg = str(exc).lower()
        return any(tok in msg for tok in ("timeout", "503", "unavailable", "deadline"))

    def _is_quota_or_unavailable(self, exc: Exception) -> bool:
        msg = str(exc).lower()
        return any(tok in msg for tok in ("429", "resource_exhausted", "quota", "404", "not found", "not supported", "invalid model"))

    def get_resilience_status(self) -> Dict[str, Any]:
        """Return safe circuit-breaker & provider availability status (never exposes API keys)."""
        now = time.monotonic()
        is_open = now < self._circuit_open_until
        return {
            "provider": "google-genai",
            "model": self.model_name,
            "configured": bool(self.has_api and self.client is not None),
            "circuit_state": "OPEN" if is_open else ("HALF_OPEN" if self._consecutive_failures > 0 else "CLOSED"),
            "consecutive_failures": self._consecutive_failures,
            "cooldown_remaining_seconds": round(max(0.0, self._circuit_open_until - now), 2),
            "total_fallback_events": self._total_fallback_events,
            "last_error": self.last_error,
        }

    def reset_circuit_breaker(self) -> None:
        self._consecutive_failures = 0
        self._circuit_open_until = 0.0
        self.last_error = None

    def _generate_with_retry(
        self,
        contents: Any,
        config: Optional[types.GenerateContentConfig] = None,
    ) -> Any:
        """Execute models.generate_content with bounded jittered exponential backoff, model fallback & circuit breaker."""
        if not self.has_api or self.client is None:
            raise RuntimeError("Gemini API is not configured.")

        now = time.monotonic()
        if now < self._circuit_open_until:
            self._total_fallback_events += 1
            raise RuntimeError("Gemini circuit breaker is temporarily OPEN after repeated provider outages; deterministic fallback active.")

        last_exc: Optional[Exception] = None
        for model in self._candidate_models():
            for attempt in range(settings.GEMINI_MAX_RETRIES + 1):
                try:
                    response = self.client.models.generate_content(
                        model=model,
                        contents=contents,
                        config=config,
                    )
                    self.last_error = None
                    self._consecutive_failures = 0
                    self._circuit_open_until = 0.0
                    return response
                except Exception as exc:
                    last_exc = exc
                    if self._is_quota_or_unavailable(exc):
                        logger.warning(f"Gemini model '{model}' quota exhausted or unavailable, switching immediately to fallback model.")
                        break
                    if self._is_retryable_error(exc) and attempt < settings.GEMINI_MAX_RETRIES:
                        jitter = random.uniform(0.05, 0.25)
                        backoff = min(3.5, 0.4 * (2 ** attempt) + jitter)
                        time.sleep(backoff)
                        continue
                    logger.error(f"Gemini API error on model '{model}': {type(exc).__name__}")
                    break

        self._consecutive_failures += 1
        self._total_fallback_events += 1
        if self._consecutive_failures >= self._circuit_failure_threshold:
            self._circuit_open_until = time.monotonic() + self._circuit_cooldown_seconds
        self.last_error = sanitize_ai_output(str(last_exc)) if last_exc else "Gemini request failed."
        raise RuntimeError(self.last_error)

    def generate_text(
        self,
        prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
        system_instruction: str = CORE_SYSTEM_INSTRUCTION,
        response_mime_type: Optional[str] = None,
        tools: Optional[List[types.Tool]] = None,
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        """Generate content via google.genai with optional history, tools, and search grounding extraction."""
        contents = self._build_contents(prompt, history=history)
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            response_mime_type=response_mime_type,
            tools=tools,
        )
        response = self._generate_with_retry(contents=contents, config=config)
        text = getattr(response, "text", "") or ""
        grounding_sources = self._extract_grounding_sources(response)
        function_calls = self._extract_function_calls(response)
        return {
            "text": sanitize_ai_output(text),
            "grounding_sources": grounding_sources,
            "function_calls": function_calls,
            "raw_response": response,
        }

    def run_tool_chat(
        self,
        prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
        function_declarations: Optional[List[types.FunctionDeclaration]] = None,
        tool_executor: Optional[Callable[[str, Dict[str, Any]], Dict[str, Any]]] = None,
        enable_google_search: bool = False,
        system_instruction: str = CORE_SYSTEM_INSTRUCTION,
        max_tool_turns: int = 3,
    ) -> Dict[str, Any]:
        """
        Run Gemini generation with structured function-calling loop and/or Search grounding.
        """
        contents = self._build_contents(prompt, history=history)
        tool_list: List[types.Tool] = []
        if function_declarations:
            tool_list.append(types.Tool(function_declarations=function_declarations))
        elif enable_google_search:
            tool_list.append(types.Tool(google_search=types.GoogleSearch()))

        executed_tools: List[Dict[str, Any]] = []
        grounding_sources: List[Dict[str, Any]] = []

        for _ in range(max_tool_turns):
            config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.3,
                tools=tool_list or None,
            )
            response = self._generate_with_retry(contents=contents, config=config)
            grounding_sources.extend(self._extract_grounding_sources(response))
            calls = self._extract_function_calls(response)

            if not calls or not tool_executor:
                text = getattr(response, "text", "") or ""
                return {
                    "text": sanitize_ai_output(text),
                    "executed_tools": executed_tools,
                    "grounding_sources": grounding_sources,
                }

            # Append model turn + function responses
            candidates = getattr(response, "candidates", None) or []
            if candidates and getattr(candidates[0], "content", None):
                contents.append(candidates[0].content)

            fn_response_parts = []
            for call in calls:
                fn_name = call["name"]
                fn_args = call.get("args") or {}
                tool_result = tool_executor(fn_name, fn_args)
                executed_tools.append({"name": fn_name, "args": fn_args, "result": tool_result})
                fn_response_parts.append(
                    types.Part.from_function_response(
                        name=fn_name,
                        response={"result": tool_result},
                    )
                )
            contents.append(types.Content(role="user", parts=fn_response_parts))

        # Final synthesis turn if tool loop reached max_tool_turns
        final_resp = self._generate_with_retry(
            contents=contents,
            config=types.GenerateContentConfig(system_instruction=system_instruction, temperature=0.3),
        )
        return {
            "text": sanitize_ai_output(getattr(final_resp, "text", "") or ""),
            "executed_tools": executed_tools,
            "grounding_sources": grounding_sources,
        }

    def stream_text(
        self,
        prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
        system_instruction: str = CORE_SYSTEM_INSTRUCTION,
    ) -> Generator[str, None, None]:
        """Yield streamed text chunks from google.genai when configured."""
        if not self.has_api or self.client is None:
            raise RuntimeError("Gemini API is not configured.")
        contents = self._build_contents(prompt, history=history)
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.3,
        )
        for model in self._candidate_models():
            try:
                for chunk in self.client.models.generate_content_stream(
                    model=model,
                    contents=contents,
                    config=config,
                ):
                    chunk_text = getattr(chunk, "text", None)
                    if chunk_text:
                        yield sanitize_ai_output(chunk_text)
                return
            except Exception as exc:
                if self._is_quota_or_unavailable(exc) or self._is_retryable_error(exc):
                    continue
                raise

    def transcribe_audio(
        self,
        audio_bytes: bytes,
        mime_type: str = "audio/webm",
        language_hint: str = "en",
    ) -> str:
        """Transcribe transient in-memory microphone audio using multimodal Gemini. Never persists audio."""
        if not audio_bytes:
            return ""
        if not self.has_api or self.client is None:
            raise RuntimeError("Gemini API is not configured for audio fallback transcription.")
        prompt = (
            f"Transcribe the citizen's spoken audio accurately in its original spoken language "
            f"(expected language hint: {language_hint or 'auto'}). "
            "Return ONLY the clean verbatim transcript text with zero commentary. If silent or unintelligible, return empty string."
        )
        part = types.Part.from_bytes(data=audio_bytes, mime_type=mime_type)
        resp = self._generate_with_retry(
            contents=[part, prompt],
            config=types.GenerateContentConfig(temperature=0.1),
        )
        txt = (getattr(resp, "text", "") or "").strip()
        if txt.upper() in ("SILENT", "NONE", "EMPTY", "[SILENT]"):
            return ""
        return sanitize_ai_output(txt)

    def _build_contents(
        self,
        prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> List[types.Content]:
        contents: List[types.Content] = []
        if history:
            for item in history[-12:]:
                role = "model" if item.get("role") == "assistant" else "user"
                msg_text = sanitize_untrusted_text(item.get("content", ""), max_len=2500)
                if msg_text:
                    contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg_text)]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=prompt)]))
        return contents

    def _extract_function_calls(self, response: Any) -> List[Dict[str, Any]]:
        calls: List[Dict[str, Any]] = []
        direct_calls = getattr(response, "function_calls", None)
        if direct_calls:
            for fc in direct_calls:
                calls.append({
                    "name": getattr(fc, "name", ""),
                    "args": dict(getattr(fc, "args", {}) or {}),
                })
            return calls

        candidates = getattr(response, "candidates", None) or []
        for cand in candidates:
            content = getattr(cand, "content", None)
            parts = getattr(content, "parts", None) or []
            for p in parts:
                fc = getattr(p, "function_call", None)
                if fc:
                    calls.append({
                        "name": getattr(fc, "name", ""),
                        "args": dict(getattr(fc, "args", {}) or {}),
                    })
        return calls

    def _extract_grounding_sources(self, response: Any) -> List[Dict[str, Any]]:
        sources: List[Dict[str, Any]] = []
        candidates = getattr(response, "candidates", None) or []
        for cand in candidates:
            gm = getattr(cand, "grounding_metadata", None)
            if not gm:
                continue
            chunks = getattr(gm, "grounding_chunks", None) or []
            for ch in chunks:
                web = getattr(ch, "web", None)
                if web and getattr(web, "uri", None):
                    url = web.uri
                    title = getattr(web, "title", None) or url
                    sources.append({
                        "title": sanitize_untrusted_text(title, 150),
                        "url": url,
                        "is_official": any(s in url.lower() for s in (".gov.in", ".nic.in", ".rbi.org.in")),
                        "source_type": "official_live_web" if any(s in url.lower() for s in (".gov.in", ".nic.in")) else "live_web_search",
                        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    })
        return sources

    def search_rules(self, query: str, allow_default: bool = False) -> Optional[Dict[str, Any]]:
        """Multilingual TF/keyword matcher on the Sakala RAG rules catalog."""
        if not self.rules:
            return None
        _, enriched = normalize_multilingual_query(query or "")
        query_lower = enriched.lower()
        stopwords = {
            "what", "where", "when", "which", "who", "whom", "whose", "why", "how",
            "the", "and", "for", "with", "from", "into", "about", "that", "this",
            "are", "was", "were", "will", "can", "could", "should", "would", "have",
            "has", "had", "does", "did", "not", "you", "your", "want", "need",
            "apply", "application", "certificate", "service", "services", "procedure", "status", "karnataka",
            "documents", "required", "explain", "binary", "search", "python",
            "issue", "new", "get", "check", "open", "website", "portal", "page",
            "official", "india", "indian", "government", "days", "long", "take", "much",
            "permit", "delayed", "delay", "pending", "sakala", "deadline", "sla", "working",
            "guarantee", "acknowledgment", "number", "overdue", "beyond", "past", "timeline",
            "statutory", "renewal", "correction", "address", "complaint", "appeal",
        }
        raw_words = re.findall(r"[a-z0-9\u0C80-\u0CFF-]+", query_lower)
        words = [w for w in raw_words if len(w) >= 2 and w not in stopwords]

        best_match = None
        highest_score = 0

        for rule in self.rules:
            score = 0
            svc_en = rule.get("service_name", "").lower()
            svc_kn = rule.get("service_name_kn", "").lower()
            svc_kn_compact = svc_kn.replace(" ", "")
            code = rule.get("service_code", "").lower()
            dept = rule.get("department", "").lower()
            proc = rule.get("procedure", "").lower()
            purpose = rule.get("purpose_en", "").lower()

            svc_tokens = set(re.findall(r"[a-z0-9-]+", svc_en)) - stopwords
            dept_tokens = set(re.findall(r"[a-z0-9-]+", dept)) - stopwords
            proc_tokens = set(re.findall(r"[a-z0-9-]+", proc + " " + purpose)) - stopwords

            if svc_en and svc_en in query_lower:
                score += 40
            if svc_kn and (svc_kn in query_lower or svc_kn_compact in query_lower.replace(" ", "")):
                score += 40
            svc_hits = 0
            for w in set(words):
                if w == code:
                    score += 24
                if w in svc_tokens:
                    score += 18
                    svc_hits += 1
                elif len(w) >= 4 and w in svc_kn:
                    score += 14
                if w in dept_tokens:
                    score += 4
                if w in proc_tokens:
                    score += 2
            if svc_tokens and svc_hits >= max(1, len(svc_tokens)):
                score += 15

            if score > highest_score:
                highest_score = score
                best_match = rule

        if best_match and highest_score >= 12:
            return best_match
        return self.rules[0] if allow_default else None

    def classify_intent(self, text: str) -> Dict[str, Any]:
        """Classify citizen grievance text and retrieve grounded Sakala rules without assuming unverified SLAs."""
        retrieved_context = self.search_rules(text, allow_default=False) or {}

        if self.has_api:
            try:
                rule_block = (
                    json.dumps(retrieved_context, indent=2, ensure_ascii=False)
                    if retrieved_context
                    else "NO VERIFIED MATCHING SERVICE RULE FOUND. Set service_code to null and do NOT invent any SLA days or statutory deadlines."
                )
                prompt = (
                    f"{INTENT_CLASSIFICATION_SYSTEM}\n\n"
                    f"RAG GROUNDED CONTEXT (Sakala Rules Database):\n"
                    f"{rule_block}\n\n"
                    f"User Query:\n{sanitize_untrusted_text(text, 2000)}"
                )
                res = self.generate_text(
                    prompt=prompt,
                    system_instruction=CORE_SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                )
                parsed = json.loads(self.clean_json_string(res["text"]))
                parsed["service_code"] = retrieved_context.get("service_code")
                parsed["service_name_en"] = retrieved_context.get("service_name")
                parsed["department_name_en"] = retrieved_context.get("department")
                parsed["sla_days"] = retrieved_context.get("sla_days")
                return parsed
            except Exception as exc:
                logger.error(f"Gemini RAG classify error: {type(exc).__name__}. Using offline fallback.")

        # Offline grounded matcher
        action = "IPGRS"
        text_lower = text.lower()
        if any(w in text_lower for w in ["delay", "time", "sla", "exceed", "late", "pending", "days", "ತಿಂಗಳು", "ನಿಧಾನ", "ವಿಳಂಬ"]):
            action = "SAKALA_APPEAL"
        elif any(w in text_lower for w in ["status", "where is", "information", "details", "copy", "files", "ದಾಖಲೆ", "ಮಾಹಿತಿ", "rti"]):
            action = "RTI"
        elif any(w in text_lower for w in ["bribe", "corruption", "money", "demand", "officer", "pay", "ಲಂಚ", "ಭ್ರಷ್ಟಾಚಾರ"]):
            action = "LOKAYUKTA"

        sla_days = retrieved_context.get("sla_days")
        stat_act = retrieved_context.get("statutory_act")
        svc_name = retrieved_context.get("service_name") or "Unverified Government Service"
        dept_name = retrieved_context.get("department") or "Government of Karnataka"

        if not retrieved_context or sla_days is None:
            action_map = {
                "SAKALA_APPEAL": {
                    "en": "Applicable Sakala SLA days could not be verified automatically for this service. Please confirm the service name and check official Sakala rules on https://sakala.kar.nic.in/ before filing an appeal.",
                    "kn": "ಈ ಸೇವೆಗೆ ಅನ್ವಯವಾಗುವ ಸಕಾಲ ಗಡುವು ಸ್ವಯಂಚಾಲಿತವಾಗಿ ದೃಢೀಕರಿಸಲಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು https://sakala.kar.nic.in/ ಪೋರ್ಟಲ್‌ನಲ್ಲಿ ನಿಯಮವನ್ನು ಪರಿಶೀಲಿಸಿ.",
                },
                "IPGRS": {
                    "en": "The specific service rule could not be verified automatically; you may submit a general public grievance on Janaspandana / iPGRS (https://ipgrs.karnataka.gov.in/) with exact application details.",
                    "kn": "ನಿರ್ದಿಷ್ಟ ಸೇವಾ ನಿಯಮ ದೃಢೀಕರಿಸಲಾಗಲಿಲ್ಲ; ನೀವು ಜನಸ್ಪಂದನ / ಐಪಿಜಿಆರ್‌ಎಸ್ ಪೋರ್ಟಲ್ ಮೂಲಕ ಅರ್ಜಿ ವಿವರಗಳೊಂದಿಗೆ ದೂರು ಸಲ್ಲಿಸಬಹುದು.",
                },
                "RTI": {
                    "en": "Statutory RTI Section 6(1) requests existing public records from the concerned Public Information Officer (RTI Act 2005). Specific departmental SLA could not be verified.",
                    "kn": "ಮಾಹಿತಿ ಹಕ್ಕು ಕಾಯ್ದೆ 2005 ಕಲಂ 6(1) ಅಡಿಯಲ್ಲಿ ಸಾರ್ವಜನಿಕ ದಾಖಲೆಗಳಿಗಾಗಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಬಹುದು. ಸೇವಾ ಗಡುವು ದೃಢೀಕರಿಸಲಾಗಲಿಲ್ಲ.",
                },
                "LOKAYUKTA": {
                    "en": "Procedural grievances regarding persistent administrative delay may be submitted with documentary proof via Karnataka Lokayukta portal (https://lokayukta.karnataka.gov.in/). Service SLA requires verification.",
                    "kn": "ಆಡಳಿತಾತ್ಮಕ ವಿಳಂಬದ ಕುರಿತು ದಾಖಲೆಗಳೊಂದಿಗೆ ಕರ್ನಾಟಕ ಲೋಕಾಯುಕ್ತ ಪೋರ್ಟಲ್‌ಗೆ ಸಲ್ಲಿಸಬಹುದು. ಸೇವಾ ಗಡುವು ಪರಿಶೀಲಿಸಬೇಕಾಗಿದೆ.",
                },
            }
        else:
            action_map = {
                "SAKALA_APPEAL": {
                    "en": f"File Sakala Appeal (Form 1) if processing time has exceeded the verified SLA of {sla_days} working days under {stat_act}.",
                    "kn": f"ದೃಢೀಕೃತ ಸಕಾಲ ಗಡುವು {sla_days} ಕಾರ್ಯದಿನಗಳನ್ನು ಮೀರಿದ್ದರಿಂದ {stat_act} ಅಡಿಯಲ್ಲಿ ಮೇಲ್ಮನವಿ ಸಲ್ಲಿಸಿ.",
                },
                "IPGRS": {
                    "en": f"Submit Janaspandana / iPGRS Grievance regarding {svc_name}.",
                    "kn": f"ನಿಮ್ಮ {svc_name} ಅರ್ಜಿಯ ಬಗ್ಗೆ ಜನಸ್ಪಂದನ / ಐಪಿಜಿಆರ್‌ಎಸ್ ಮೂಲಕ ದೂರು ಸಲ್ಲಿಸಿ.",
                },
                "RTI": {
                    "en": "File an RTI Application to request file status information from the PIO under Section 6(1) of RTI Act 2005.",
                    "kn": "ಮಾಹಿತಿ ಹಕ್ಕು ಕಾಯ್ದೆಯ ಕಲಂ 6(1) ರ ಅಡಿಯಲ್ಲಿ ಮಾಹಿತಿ ಕೋರಿ ಆರ್‌ಟಿಐ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ.",
                },
                "LOKAYUKTA": {
                    "en": "Approach Karnataka Lokayukta regarding persistent administrative grievances with supporting records.",
                    "kn": "ಆಡಳಿತಾತ್ಮಕ ಲೋಪಗಳ ವಿರುದ್ಧ ಪೂರಕ ದಾಖಲೆಗಳೊಂದಿಗೆ ಕರ್ನಾಟಕ ಲೋಕಾಯುಕ್ತಕ್ಕೆ ದೂರು ನೀಡಿ.",
                },
            }

        return {
            "service_code": retrieved_context.get("service_code"),
            "service_name_en": svc_name,
            "service_name_kn": retrieved_context.get("service_name_kn", svc_name),
            "department_name_en": dept_name,
            "department_name_kn": dept_name,
            "sla_days": sla_days,
            "rule_verified": bool(retrieved_context and sla_days is not None),
            "suggested_action": action,
            "action_reason_en": action_map[action]["en"],
            "action_reason_kn": action_map[action]["kn"],
            "suggested_letter_title_en": f"Application for {svc_name} under {action}",
            "suggested_letter_title_kn": f"{action} ಅಡಿಯಲ್ಲಿ {svc_name} ಗಾಗಿ ಅರ್ಜಿ",
        }

    def generate_letter(self, text: str, service: Dict[str, Any], action_type: str, citizen: Dict[str, str]) -> Dict[str, str]:
        """Generate complaint or RTI letters grounded in verified Sakala rules without fabricated SLAs."""
        svc_code = service.get("service_code", "") or service.get("name_en", "")
        retrieved_context = self.search_rules(svc_code or text, allow_default=False) or {}

        if self.has_api:
            try:
                citizen_str = json.dumps(citizen, indent=2, ensure_ascii=False)
                context_block = (
                    json.dumps(retrieved_context, indent=2, ensure_ascii=False)
                    if retrieved_context
                    else "NO VERIFIED SERVICE RULE FOUND. Do NOT invent any SLA deadline, fee amount, compensation rate, or appellate officer designation; use neutral bracketed placeholders where official specifics are unverified."
                )
                prompt = (
                    f"{LETTER_GENERATION_SYSTEM}\n\n"
                    f"RAG GROUNDING LAWS & APP DATA:\n"
                    f"{context_block}\n\n"
                    f"Action Type: {action_type}\n\n"
                    f"Citizen Details: {citizen_str}\n\n"
                    f"User Issue Description: {sanitize_untrusted_text(text, 2000)}\n\n"
                    f"CRITICAL CONSTRAINT: Focus strictly on procedural rules, dates, and citizen entitlements. Never declare any named individual corrupt and never invent unverified statutory deadlines."
                )
                res = self.generate_text(
                    prompt=prompt,
                    system_instruction=CORE_SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                )
                parsed = json.loads(self.clean_json_string(res["text"]))
                return {
                    "generated_letter_en": sanitize_ai_output(parsed.get("generated_letter_en", "")),
                    "generated_letter_kn": sanitize_ai_output(parsed.get("generated_letter_kn", "")),
                }
            except Exception as exc:
                logger.error(f"Gemini generate letter error: {type(exc).__name__}. Using offline fallback.")

        # Offline template generation using strictly verified context (no arbitrary 15-day defaults)
        citizen_name = citizen.get("name") or "[Applicant Name]"
        citizen_address = citizen.get("address") or "[Applicant Address]"
        citizen_phone = citizen.get("phone") or "[Phone Number]"
        date_str = datetime.now(timezone.utc).strftime("%d-%m-%Y")

        svc_name = retrieved_context.get("service_name") or service.get("name_en") or "[Government Service]"
        officer = retrieved_context.get("designated_officer") or "[Designated Officer — Verify Officially]"
        first_appeal_officer = retrieved_context.get("first_appellate") or "[First Appellate Authority — Verify Officially]"
        penalty = retrieved_context.get("penalty_clause") or "applicable statutory provisions upon verification"
        sla = retrieved_context.get("sla_days") if retrieved_context else service.get("sla_days")
        dept = retrieved_context.get("department") or service.get("department_name_en") or "[Concerned Government Department]"
        sla_phrase_en = f"{sla} working days" if sla is not None else "[applicable Sakala deadline pending official verification]"
        sla_phrase_kn = f"{sla} ಕಾರ್ಯದಿನಗಳು" if sla is not None else "[ಅಧಿಕೃತ ಪರಿಶೀಲನೆಗೆ ಬಾಕಿ ಇರುವ ಸಕಾಲ ಗಡುವು]"

        if action_type == "RTI":
            en_letter = f"""To,
The Public Information Officer (PIO),
Office of the {dept},
Karnataka.

Subject: Request for Information under Section 6(1) of the Right to Information Act, 2005.

Respected Sir/Madam,

I, {citizen_name}, residing at {citizen_address}, hereby request you to provide the following details regarding my application for {svc_name}:

1. Provide the current status of my application for {svc_name}.
2. Provide the name and designation of the official currently holding the file.
3. Provide the movement log of actions taken on my application from the date of receipt to the present day.
4. Under Section 7(1) of the RTI Act, please furnish this information within the statutory 30 days.

Application fee of Rs. 10/- is enclosed via prescribed mode.

Sincerely,
{citizen_name}
Mobile: {citizen_phone}
Date: {date_str}"""

            kn_letter = f"""ಗೆ,
ಸಾರ್ವಜನಿಕ ಮಾಹಿತಿ ಅಧಿಕಾರಿ (PIO),
{dept} ಕಛೇರಿ,
ಕರ್ನಾಟಕ ಸರ್ಕಾರ.

ವಿಷಯ: ಮಾಹಿತಿ ಹಕ್ಕು ಕಾಯ್ದೆ 2005 ರ ಕಲಂ 6(1) ರ ಅಡಿಯಲ್ಲಿ ಮಾಹಿತಿ ಕೋರಿ ಅರ್ಜಿ.

ಮಾನ್ಯರೇ,

ನಾನು, {citizen_name}, ವಿಳಾಸ: {citizen_address}, {svc_name} ಸೇವೆಗಾಗಿ ಸಲ್ಲಿಸಿದ ನನ್ನ ಅರ್ಜಿಗೆ ಸಂಬಂಧಿಸಿದಂತೆ ಈ ಕೆಳಗಿನ ಮಾಹಿತಿಯನ್ನು ನೀಡಲು ಕೋರುತ್ತೇನೆ:

1. ನಾನು ಸಲ್ಲಿಸಿದ {svc_name} ಅರ್ಜಿಯ ಪ್ರಸ್ತುತ ಸ್ಥಿತಿಗತಿಯ ವಿವರಗಳು.
2. ನನ್ನ ಕಡತವು ಸದ್ಯಕ್ಕೆ ಯಾವ ಅಧಿಕಾರಿಯ ಹಂತದಲ್ಲಿ ಬಾಕಿ ಉಳಿದಿದೆ ಎಂಬ ವಿವರ.
3. ಕಡತ ಸ್ವೀಕರಿಸಿದ ದಿನದಿಂದ ಇಂದಿನವರೆಗೆ ಕೈಗೊಂಡ ಕ್ರಮಗಳ ವಿವರ.
4. ಮಾಹಿತಿ ಹಕ್ಕು ಕಾಯ್ದೆ ಕಲಂ 7(1) ರ ಅಡಿಯಲ್ಲಿ 30 ದಿನಗಳ ಒಳಗಾಗಿ ಮಾಹಿತಿ ನೀಡಲು ವಿನಂತಿ.

ಧನ್ಯವಾದಗಳೊಂದಿಗೆ,
{citizen_name}
ಮೊಬೈಲ್: {citizen_phone}
ದಿನಾಂಕ: {date_str}"""

        elif action_type == "SAKALA_APPEAL":
            en_letter = f"""To,
The Designated First Appellate Authority ({first_appeal_officer}),
Office of the {dept},
Karnataka.

Subject: Form 1 - First Appeal under Section 6 of the Karnataka Sakala Services Act, 2011.

Respected Sir/Madam,

I, {citizen_name}, residing at {citizen_address}, had applied for '{svc_name}' under the Karnataka Sakala Services Act, 2011.

The statutory delivery deadline is {sla_phrase_en}. However, the service has not been delivered within the stipulated timeline.

Therefore, I request the First Appellate Authority to:
1. Direct the Designated Officer ({officer}) to process and deliver the service immediately.
2. Call for an explanation for the delay beyond {sla_phrase_en}.
3. Consider compensatory penalty provisions under {penalty}.

Sincerely,
{citizen_name}
Mobile: {citizen_phone}
Date: {date_str}"""

            kn_letter = f"""ಗೆ,
ನಿಯೋಜಿತ ಪ್ರಥಮ ಮೇಲ್ಮನವಿ ಪ್ರಾಧಿಕಾರ ({first_appeal_officer}),
{dept} ಕಛೇರಿ,
ಕರ್ನಾಟಕ ಸರ್ಕಾರ.

ವಿಷಯ: ಕರ್ನಾಟಕ ಸಕಾಲ ಸೇವೆಗಳ ಕಾಯ್ದೆ 2011 ರ ಕಲಂ 6 ರ ಅಡಿಯಲ್ಲಿ ಪ್ರಥಮ ಮೇಲ್ಮನವಿ (ನಮೂನೆ-1).

ಮಾನ್ಯರೇ,

ನಾನು, {citizen_name}, ವಿಳಾಸ: {citizen_address}, ಸಕಾಲ ಕಾಯ್ದೆಯಡಿ '{svc_name}' ಸೇವೆಗಾಗಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಿದ್ದೆನು.

ಸಕಾಲ ನಿಯಮಾವಳಿಗಳ ಪ್ರಕಾರ {sla_phrase_kn} ಇದ್ದರೂ ಸಹ ಸೇವೆ ಇನ್ನೂ ಲಭ್ಯವಾಗಿಲ್ಲ.

ಆದ್ದರಿಂದ, ಮೇಲ್ಮನವಿ ಪ್ರಾಧಿಕಾರವು:
1. ನಿಯೋಜಿತ ಅಧಿಕಾರಿಗೆ ({officer}) ತಕ್ಷಣವೇ ಸೇವೆ ಒದಗಿಸಲು ನಿರ್ದೇಶನ ನೀಡಬೇಕು.
2. ವಿಳಂಬಕ್ಕೆ ಕಾರಣ ಕೇಳಿ ನಿಯಮಾನುಸಾರ ಕ್ರಮ ಕೈಗೊಳ್ಳಬೇಕು.
3. {penalty} ಅಡಿಯಲ್ಲಿ ಪರಿಹಾರ ಪರಿಗಣಿಸಲು ವಿನಂತಿ.

ಧನ್ಯವಾದಗಳೊಂದಿಗೆ,
{citizen_name}
ಮೊಬೈಲ್: {citizen_phone}
ದಿನಾಂಕ: {date_str}"""

        else:
            en_letter = f"""To,
The Grievance Redressal Officer,
Janaspandana / Integrated Public Grievance Redressal System (iPGRS),
Government of Karnataka.

Subject: Grievance regarding delayed delivery of '{svc_name}' in {dept}.

Respected Sir/Madam,

I, {citizen_name}, residing at {citizen_address}, submit this grievance regarding my application for '{svc_name}' under {dept}.

Issue summary: {sanitize_untrusted_text(text, 600)}

I kindly request the department to review the pending application status and facilitate timely resolution in accordance with Karnataka Citizen Charter norms.

Sincerely,
{citizen_name}
Mobile: {citizen_phone}
Date: {date_str}"""

            kn_letter = f"""ಗೆ,
ಕುಂದುಕೊರತೆ ನಿವಾರಣಾ ಅಧಿಕಾರಿ,
ಜನಸ್ಪಂದನ / ಐಪಿಜಿಆರ್‌ಎಸ್ (iPGRS),
ಕರ್ನಾಟಕ ಸರ್ಕಾರ.

ವಿಷಯ: {dept} ಇಲಾಖೆಯಲ್ಲಿ '{svc_name}' ಸೇವೆ ವಿಳಂಬದ ಕುರಿತು ಕುಂದುಕೊರತೆ ಅರ್ಜಿ.

ಮಾನ್ಯರೇ,

ನಾನು, {citizen_name}, ವಿಳಾಸ: {citizen_address}, {dept} ಇಲಾಖೆಯಲ್ಲಿ '{svc_name}' ಸೇವೆಗಾಗಿ ಸಲ್ಲಿಸಿದ ಅರ್ಜಿಗೆ ಸಕಾಲಿಕ ಸ್ಪಂದನೆ ಸಿಗದಿರುವುದರಿಂದ ಈ ದೂರನ್ನು ಸಲ್ಲಿಸುತ್ತಿದ್ದೇನೆ.

ನನ್ನ ಅರ್ಜಿಯನ್ನು ಪರಿಶೀಲಿಸಿ ನಿಯಮಾನುಸಾರ ಶೀಘ್ರವಾಗಿ ಸೇವೆ ಒದಗಿಸಲು ಸಹಕರಿಸಬೇಕಾಗಿ ವಿನಂತಿ.

ಧನ್ಯವಾದಗಳೊಂದಿಗೆ,
{citizen_name}
ಮೊಬೈಲ್: {citizen_phone}
ದಿನಾಂಕ: {date_str}"""

        return {
            "generated_letter_en": en_letter.strip(),
            "generated_letter_kn": kn_letter.strip(),
        }

    def process_nl_query(self, query: str, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Process natural language query on analytics records using Gemini or grounded fallback."""
        if self.has_api:
            try:
                records_snippet = json.dumps(records[:50], default=str, ensure_ascii=False)
                prompt = (
                    f"{NL_QUERY_SYSTEM}\n\n"
                    f"User Query:\n{sanitize_untrusted_text(query, 1000)}\n\n"
                    f"Records:\n{records_snippet}"
                )
                res = self.generate_text(
                    prompt=prompt,
                    system_instruction=CORE_SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                )
                parsed = json.loads(self.clean_json_string(res["text"]))
                matching_ids = set(parsed.get("matching_ids", []))
                matching_records = [r for r in records if r["id"] in matching_ids] if matching_ids else records[:3]
                return {
                    "answer_en": parsed.get("answer_en", "Query analyzed."),
                    "answer_kn": parsed.get("answer_kn", "ಪ್ರಶ್ನೆಯನ್ನು ವಿಶ್ಲೇಷಿಸಲಾಗಿದೆ."),
                    "results": matching_records,
                }
            except Exception as exc:
                logger.error(f"Gemini NL query error: {type(exc).__name__}. Using offline fallback.")

        query_lower = (query or "").lower()
        matching_ids: List[Any] = []

        num_match = re.search(r"(?:exceeded|more than|above|>|over)\s+(\d+)\s*days?", query_lower)
        day_threshold = int(num_match.group(1)) if num_match else (15 if "15" in query_lower else None)

        if day_threshold is not None and ("exceed" in query_lower or "more than" in query_lower or "days" in query_lower):
            property_filter = any(w in query_lower for w in ("khata", "property", "ಆಸ್ತಿ", "ಖಾತಾ"))
            for rec in records:
                svc = rec.get("service_name_en", "").lower()
                if rec.get("elapsed_days", 0) > day_threshold:
                    if not property_filter or ("khata" in svc or "property" in svc or "building" in svc):
                        matching_ids.append(rec["id"])
            ans_en = f"Found {len(matching_ids)} record(s) exceeding {day_threshold} days" + (
                " for property/khata services." if property_filter else "."
            )
            ans_kn = f"{day_threshold} ದಿನಗಳನ್ನು ಮೀರಿದ {len(matching_ids)} ದಾಖಲೆಗಳು ಕಂಡುಬಂದಿವೆ."
        elif "delayed" in query_lower or "delay" in query_lower or "ವಿಳಂಬ" in query_lower:
            for rec in records:
                if rec.get("status") == "DELAYED":
                    matching_ids.append(rec["id"])
            ans_en = f"Found {len(matching_ids)} record(s) flagged as Delayed."
            ans_kn = f"ಪ್ರಸ್ತುತ ವಿಳಂಬವಾಗಿರುವ {len(matching_ids)} ದಾಖಲೆಗಳು ಕಂಡುಬಂದಿವೆ."
        elif "khata" in query_lower or "property" in query_lower or "ಖಾತಾ" in query_lower:
            for rec in records:
                name_en = rec.get("service_name_en", "").lower()
                if "khata" in name_en or "property" in name_en or "ec" in name_en:
                    matching_ids.append(rec["id"])
            ans_en = f"Found {len(matching_ids)} record(s) tracking property-related services."
            ans_kn = f"ಆಸ್ತಿಗೆ ಸಂಬಂಧಿಸಿದ ಸೇವೆಗಳ {len(matching_ids)} ದಾಖಲೆಗಳು ಕಂಡುಬಂದಿವೆ."
        else:
            matching_ids = [rec["id"] for rec in records[:3]]
            ans_en = f"Displaying {len(matching_ids)} matching record(s) from the index."
            ans_kn = f"ಸೂಚ್ಯಂಕದಿಂದ {len(matching_ids)} ದಾಖಲೆಗಳನ್ನು ತೋರಿಸಲಾಗುತ್ತಿದೆ."

        matching_records = [r for r in records if r["id"] in matching_ids]
        return {
            "answer_en": ans_en,
            "answer_kn": ans_kn,
            "results": matching_records,
        }

    def clean_json_string(self, text: str) -> str:
        text = (text or "").strip()
        match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return text


janadrishti_ai = JanadrishtiAI()
