import os
from pathlib import Path
from typing import Dict

BACKEND_DIR = Path(__file__).resolve().parent.parent  # janadrishti/backend
PROJECT_ROOT = BACKEND_DIR.parent  # janadrishti/
ENV_CANDIDATES = [BACKEND_DIR / ".env", PROJECT_ROOT / ".env"]
_ENV_MTIMES: Dict[Path, float] = {}


def _parse_env_file(env_path: Path) -> Dict[str, str]:
    parsed: Dict[str, str] = {}
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
                value = value[1:-1]
            else:
                # Strip unquoted inline comments (e.g. KEY=value # comment)
                if " #" in value:
                    value = value.split(" #", 1)[0]
            if key:
                parsed[key] = value.strip()
    except OSError:
        pass
    return parsed


def _load_dotenv_if_present(force_reload: bool = False) -> None:
    """Resolve and load .env using absolute paths relative to source code, independent of CWD."""
    for env_path in ENV_CANDIDATES:
        if not env_path.is_file():
            continue
        try:
            _ENV_MTIMES[env_path] = env_path.stat().st_mtime
        except OSError:
            pass
        for key, value in _parse_env_file(env_path).items():
            current = os.environ.get(key)
            # Load if unset, empty whitespace, or explicitly reloading modified .env
            if force_reload or current is None or not current.strip():
                os.environ[key] = value


_load_dotenv_if_present(force_reload=False)


def _split_models(raw: str) -> list[str]:
    return [m.strip() for m in raw.split(",") if m.strip()]


def _resolve_database_url(raw_url: str) -> str:
    """Resolve relative SQLite paths cleanly against BACKEND_DIR instead of volatile CWD."""
    raw = (raw_url or "sqlite:///./janadrishti.db").strip()
    if raw.startswith("sqlite:///./"):
        rel_path = raw[len("sqlite:///./"):]
        return f"sqlite:///{(BACKEND_DIR / rel_path).resolve()}"
    return raw


_WEAK_SECRET_VALUES = {
    "",
    "super-secret-jwt-key-for-janadrishti-123456",
    "changeme",
    "secret",
    "dev-secret",
}
SUPPORTED_APP_ENVS = ("development", "testing", "academic_demo", "staging", "production")


class Settings:
    PROJECT_NAME: str = "Janadrishti"
    API_V1_STR: str = "/api"

    def __init__(self) -> None:
        self.load_from_env()

    def load_from_env(self) -> None:
        self.APP_ENV: str = (os.getenv("APP_ENV") or "development").strip().lower()
        if self.APP_ENV not in SUPPORTED_APP_ENVS:
            self.APP_ENV = "development"
        self.SECRET_KEY: str = os.getenv("SECRET_KEY", "super-secret-jwt-key-for-janadrishti-123456")
        self.ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", str(60 * 24 * 7)))
        self.DATABASE_URL: str = _resolve_database_url(os.getenv("DATABASE_URL", "sqlite:///./janadrishti.db"))

        # Gemini API configuration (google-genai SDK)
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        self.GEMINI_EMBEDDING_MODEL: str = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip()
        _raw_fallbacks = _split_models(
            os.getenv(
                "GEMINI_FALLBACK_MODELS",
                "gemini-2.5-flash,gemini-3.1-flash-lite,gemini-4-hydrogen,gemini-3.7-flash,gemma-4-26b-a4b-it",
            )
        )
        _deprecated = {"gemini-1.5-flash", "gemini-1.5-pro", "gemini-2.0-flash", "gemini-2.0-flash-lite"}
        self.GEMINI_FALLBACK_MODELS: list[str] = [m for m in _raw_fallbacks if m not in _deprecated]
        for _healthy in ("gemini-3.1-flash-lite", "gemini-4-hydrogen", "gemini-3.7-flash", "gemma-4-26b-a4b-it"):
            if _healthy not in self.GEMINI_FALLBACK_MODELS:
                self.GEMINI_FALLBACK_MODELS.append(_healthy)
        self.GEMINI_TIMEOUT_SECONDS: float = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "25.0"))
        self.GEMINI_MAX_RETRIES: int = int(os.getenv("GEMINI_MAX_RETRIES", "2"))
        self.RAG_CHUNK_TOKENS: int = int(os.getenv("RAG_CHUNK_TOKENS", "600"))
        self.RAG_CHUNK_OVERLAP_TOKENS: int = int(os.getenv("RAG_CHUNK_OVERLAP_TOKENS", "100"))

        # Search, CORS, API docs & rate-limit settings
        self.ENABLE_GEMINI_WEB_SEARCH: bool = os.getenv("ENABLE_GEMINI_WEB_SEARCH", "true").lower() in ("1", "true", "yes")
        self.RATE_LIMIT_REQUESTS_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "90"))
        self.DEV_MODE: bool = os.getenv(
            "DEV_MODE",
            "false" if self.APP_ENV in ("staging", "production") else "true",
        ).lower() in ("1", "true", "yes")
        self.ENABLE_API_DOCS: bool = os.getenv(
            "ENABLE_API_DOCS",
            "false" if self.APP_ENV in ("staging", "production") or not self.DEV_MODE else "true",
        ).lower() in ("1", "true", "yes")
        self.CORS_ORIGINS: list[str] = _split_models(
            os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://localhost:4173,http://127.0.0.1:4173",
            )
        )

        # Optional Email Delivery (SMTP) for Verified Password Reset Links
        self.SMTP_HOST: str = os.getenv("SMTP_HOST", "").strip()
        self.SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
        self.SMTP_USER: str = os.getenv("SMTP_USER", "").strip()
        self.SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
        self.SMTP_FROM: str = os.getenv("SMTP_FROM", "").strip()
        self.SMTP_USE_TLS: bool = os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes")
        self.FRONTEND_BASE_URL: str = os.getenv("FRONTEND_BASE_URL", "http://127.0.0.1:5173").strip().rstrip("/")

    def is_email_delivery_configured(self) -> bool:
        """Return True only when an explicit outbound SMTP server and sender address are configured."""
        return bool(self.SMTP_HOST and self.SMTP_FROM)

    def validate_profile(self, strict: bool = False) -> list[str]:
        """Validate deployment configuration security invariants for strict/production profiles."""
        issues: list[str] = []
        is_strict = strict or self.APP_ENV in ("staging", "production")
        if is_strict:
            if (self.SECRET_KEY or "").strip() in _WEAK_SECRET_VALUES or len((self.SECRET_KEY or "").strip()) < 32:
                issues.append("SECRET_KEY must be at least 32 characters and must not use the default development placeholder in staging/production.")
            if "*" in self.CORS_ORIGINS:
                issues.append("Wildcard '*' in CORS_ORIGINS is prohibited in staging/production.")
            if self.DEV_MODE:
                issues.append("DEV_MODE must be false in staging/production.")
            if self.ENABLE_API_DOCS:
                issues.append("ENABLE_API_DOCS must be false in staging/production.")
        if issues and is_strict:
            raise RuntimeError("Invalid security configuration for deployment profile: " + "; ".join(issues))
        return issues

    def reload_from_env(self) -> None:
        _load_dotenv_if_present(force_reload=True)
        self.load_from_env()


settings = Settings()
settings.validate_profile(strict=False)


def refresh_env_if_changed() -> bool:
    """Detect runtime edits/creations of .env and reload Gemini settings cleanly."""
    changed = False
    for env_path in ENV_CANDIDATES:
        exists = env_path.is_file()
        prev_mtime = _ENV_MTIMES.get(env_path)
        if exists:
            try:
                cur_mtime = env_path.stat().st_mtime
                if prev_mtime is None or cur_mtime != prev_mtime:
                    changed = True
            except OSError:
                pass
    if changed:
        settings.reload_from_env()
    return changed
