import os
import sys
import logging

# Ensure backend directory is in the python path for direct file executions
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import re
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware
from app.ai.gemini_client import janadrishti_ai
from app.auth.utils import get_admin_user
from app.config import settings
from app.database import engine, Base, ensure_schema_upgrades, get_db
from app.models import TranslationSetting, User
from app.auth.router import router as auth_router
from app.routers.grievances import router as grievances_router
from app.routers.rti import router as rti_router
from app.routers.analytics import router as analytics_router
from app.routers.admin import router as admin_router
from app.routers.admin_assistant import router as oversight_assistant_router
from app.routers.assistant import router as assistant_router
from app.routers.citizen_tools import router as citizen_tools_router
from app.routers.datasets import router as datasets_router
from app.routers.ml import router as ml_router
from app.routers.websites import router as websites_router
from app.routers.workflow import router as workflow_router
from app.routers.governance import router as governance_router
from app.routers.privacy import router as privacy_router
from app.seed_data import seed_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize database and seed records on startup
try:
    logger.info("Initializing database schema...")
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)
    logger.info("Database schema initialized. Seeding default data...")
    seed_db()
except Exception as e:
    logger.error(f"Database initialization/seeding failed: {e}")

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="GenAI for Governance Transparency in Karnataka - Upgraded Multilingual Assistant, Website Registry & Analytics",
    version="2.0.0",
    docs_url="/docs" if settings.ENABLE_API_DOCS else None,
    redoc_url="/redoc" if settings.ENABLE_API_DOCS else None,
    openapi_url="/openapi.json" if settings.ENABLE_API_DOCS else None,
)

MAX_REQUEST_BODY_BYTES = 2 * 1024 * 1024  # 2 MB
_SENSITIVE_PATH_PROBE_RE = re.compile(
    r"(\/\.(env|git|vscode|idea)|\.py$|\.pyc$|\.db$|\.sqlite|\.sql$|\.log$|\.bak$|\.zip$|\.pem$|\.key$)",
    re.IGNORECASE,
)


class SecurityAndHardeningMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        raw_path = request.url.path or "/"
        if ".." in raw_path or "\x00" in raw_path or _SENSITIVE_PATH_PROBE_RE.search(raw_path):
            return JSONResponse(status_code=403, content={"detail": "Access to sensitive or internal paths is forbidden."})

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > MAX_REQUEST_BODY_BYTES:
                    return JSONResponse(status_code=413, content={"detail": "Request payload exceeds size limit."})
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header."})

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(), geolocation=(), payment=(), usb=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: https:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' data: https://fonts.gstatic.com; "
            "script-src 'self'; connect-src 'self' http://127.0.0.1:* http://localhost:* https:; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        )
        if not settings.DEV_MODE or request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        if raw_path.startswith(f"{settings.API_V1_STR}/auth") or raw_path.startswith(f"{settings.API_V1_STR}/assistant") or raw_path.startswith(f"{settings.API_V1_STR}/admin"):
            response.headers["Cache-Control"] = "no-store, private"
        return response


app.add_middleware(SecurityAndHardeningMiddleware)

# Restricted CORS Configuration (no wildcard origins with credentials)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1):(3000|417[0-9]|517[3-9]|518[0-5])$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


@app.exception_handler(Exception)
async def safe_global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error on {request.method} {request.url.path}: {type(exc).__name__}")
    return JSONResponse(status_code=500, content={"detail": "An internal server error occurred."})

# Register routers
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(grievances_router, prefix=settings.API_V1_STR)
app.include_router(rti_router, prefix=settings.API_V1_STR)
app.include_router(analytics_router, prefix=settings.API_V1_STR)
app.include_router(admin_router, prefix=settings.API_V1_STR)
app.include_router(oversight_assistant_router, prefix=settings.API_V1_STR)
app.include_router(assistant_router, prefix=settings.API_V1_STR)
app.include_router(citizen_tools_router, prefix=settings.API_V1_STR)
app.include_router(datasets_router, prefix=settings.API_V1_STR)
app.include_router(ml_router, prefix=settings.API_V1_STR)
app.include_router(websites_router, prefix=settings.API_V1_STR)
app.include_router(workflow_router, prefix=settings.API_V1_STR)
app.include_router(governance_router, prefix=settings.API_V1_STR)
app.include_router(privacy_router, prefix=settings.API_V1_STR)


@app.get(f"{settings.API_V1_STR}/translations/public")
def get_public_translation_settings(db: Session = Depends(get_db)):
    rows = db.query(TranslationSetting).all()
    disabled_codes = [r.lang_code for r in rows if not r.enabled]
    overrides = {}
    for r in rows:
        try:
            parsed = json.loads(r.custom_overrides_json or "{}")
            if parsed:
                overrides[r.lang_code] = parsed
        except Exception:
            pass
    return {"disabled_codes": disabled_codes, "overrides": overrides}


@app.get(f"{settings.API_V1_STR}/admin/openapi.json", include_in_schema=False)
def admin_protected_openapi(admin: User = Depends(get_admin_user)):
    """Admin-only OpenAPI schema access when public docs are disabled in production."""
    return app.openapi()


@app.get(f"{settings.API_V1_STR}/admin/docs", include_in_schema=False)
def admin_protected_docs(admin: User = Depends(get_admin_user)):
    """Admin-only Swagger UI access."""
    return get_swagger_ui_html(
        openapi_url=f"{settings.API_V1_STR}/admin/openapi.json",
        title=f"{settings.PROJECT_NAME} Admin API Docs",
    )


@app.get("/")
def read_root():
    info = {
        "project": "Janadrishti (ಜನದೃಷ್ಟಿ)",
        "description": "GenAI for Governance Transparency in Karnataka",
        "version": "2.0.0",
        "status": "Running",
    }
    if settings.ENABLE_API_DOCS:
        info["api_docs"] = "/docs"
    return info


@app.get(f"{settings.API_V1_STR}/health")
def health_check():
    janadrishti_ai.refresh_if_env_updated()
    return {
        "status": "ok",
        "gemini_configured": bool(janadrishti_ai.has_api and janadrishti_ai.client is not None),
        "model": janadrishti_ai.model_name,
        "docs_enabled": settings.ENABLE_API_DOCS,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=settings.DEV_MODE)
