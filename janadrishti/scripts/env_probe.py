"""Safe environment & Gemini readiness probe (never prints API keys or DB passwords)."""

import json
import socket
import sys
from pathlib import Path
from urllib.parse import urlparse

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402


def _check_gemini_network(timeout: float = 2.5) -> bool:
    try:
        with socket.create_connection(("generativelanguage.googleapis.com", 443), timeout=timeout):
            return True
    except OSError:
        return False


def main() -> int:
    parsed_db = urlparse(settings.DATABASE_URL)
    scheme = (parsed_db.scheme or "sqlite").split("+")[0].lower()
    has_key = bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip())
    gemini_net = _check_gemini_network() if has_key else False

    payload = {
        "db_scheme": scheme,
        "db_host": parsed_db.hostname or "127.0.0.1",
        "db_port": parsed_db.port or (3306 if scheme == "mysql" else None),
        "has_gemini_key": has_key,
        "gemini_model": settings.GEMINI_MODEL,
        "gemini_reachable": gemini_net,
        "using_default_secret": "super-secret-jwt-key" in settings.SECRET_KEY or "replace-with" in settings.SECRET_KEY,
    }
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
