# Janadrishti — Deployment & Configuration Architecture Guide

## 1. Multi-Profile Environment Configuration ([backend/app/config.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/config.py))
| Profile (`APP_ENV`) | `DEV_MODE` Default | `/docs` & `/redoc` | `SECRET_KEY` Policy | Intended Use |
|---|---|---|---|---|
| `development` | `true` | Enabled | Flexible local | MacBook coding & debugging |
| `testing` | `true` | Enabled | Ephemeral in-memory | Automated `pytest` / CI checks |
| `academic_demo` | `true` | Enabled | Local `.env` | Viva & project demonstrations |
| `staging` | `false` | **Disabled** | **Fail-safe strict (>= 32 chars, non-default)** | Pre-production MySQL/HTTPS QA |
| `production` | `false` | **Disabled** | **Fail-safe strict (>= 32 chars, no `*` CORS)** | Institutional production hosting |

When `APP_ENV` is `staging` or `production`, `Settings.validate_profile(strict=True)` raises a `RuntimeError` at startup if placeholder `SECRET_KEY` values, wildcard CORS `*`, `DEV_MODE=true`, or exposed OpenAPI docs remain configured. All `GEMINI_API_KEY`, DB passwords, and JWT secrets remain strictly backend-only (verified zero `VITE_*` secret leakage in `frontend/dist/`).

## 2. Deployment Topologies

### A. Zero-Docker Local MacBook Execution (Default Academic Demo)
- `./Run_Janadrishti.command` (uses relative paths, verifies `.venv`, builds minified React `dist/` with `sourcemap: false`, runs Uvicorn on `http://127.0.0.1:8000` and `vite preview` on `http://127.0.0.1:5173`, launches Google Chrome).
- `./Stop_Janadrishti.command` & `./Restart_Janadrishti.command` safely manage only tracked Janadrishti PIDs.

### B. Containerized Production Topology ([docker-compose.prod.yml](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docker-compose.prod.yml) & [docker/nginx.https.conf](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docker/nginx.https.conf))
- **Reverse Proxy:** Nginx with HTTP->HTTPS 301 redirect, TLS 1.2/1.3, HSTS, strict CSP, `X-Frame-Options: DENY`, `client_max_body_size 10m`, disabled `autoindex`/`server_tokens`, blocked access to `.env`, `.py`, `.db`, `.map`, `backups/`, `logs/`, `scripts/`, and `/api/` reverse proxy with SSE `proxy_buffering off`.
- **Database:** MySQL 8.0 (`utf8mb4` / `utf8mb4_unicode_ci`) with healthchecks and env-injected non-default credentials (`${MYSQL_PASSWORD:?}`).
- **App Tier:** FastAPI/Uvicorn (`expose: 8000`, never exposed directly outside Docker internal network in `.prod.yml`).

> **Current Transport Status:** HTTPS (`docker/nginx.https.conf`) is prepared as a production deployment template; the local MacBook showcase runs over HTTP on loopback `127.0.0.1` (`:5173` / `:8000`) because no TLS certificate authority or public domain has been provisioned or authorized for public internet publishing.
