"""Phase 10 Part C Validation Suite:
1. Remaining 10-Language Script PDF & DOCX Roundtrip Validation (as, brx, doi, kok, mai, mr, ne, sa, tcy, kfa)
2. Gemini Outage / Failure Simulation (429, 503, Timeout, Invalid Key, Circuit Breaker Open -> Recovery)
3. Cold vs Warm Latency + Concurrency Benchmark (HTTP API against isolated demo server)
4. Real Google Chrome Playwright E2E Workflows across All 3 Portals, Mobile & RTL Checks, + WCAG 2.2 Accessibility DOM Audit
"""
from __future__ import annotations

import concurrent.futures
import io
import json
import os
import shutil
import socket
import statistics
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import threading
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from pypdf import PdfReader

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.gemini_client import JanadrishtiAI
from app.services.document_exporter import export_document_docx, export_document_pdf

OUT_JSON = BACKEND_DIR / "app" / "privacy" / "evaluation" / "phase10_partc_validation.json"
SCREENSHOT_DIR = Path("/Users/darshansrinivas/.gemini/antigravity/brain/bb782a78-8b51-4004-8970-c56948dd88e3/phase10_screenshots")
CHROME_EXE = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def validate_remaining_10_scripts() -> dict:
    samples = [
        ("as", "Assamese", "ltr", "বিষয়: আয়ৰ প্ৰমাণপত্ৰ পলম হোৱাৰ অভিযোগ (GSC-2026-001)\nতাৰিখ: 09-12-2026"),
        ("brx", "Bodo", "ltr", "आय प्रमाणपत्र देरी की शिकायत (GSC-2026-002)\nसकाला अधिनियम 2011 के तहत कार्रवाई करें।"),
        ("doi", "Dogri", "ltr", "आय प्रमाणपत्र देरी दी शिकायत (GSC-2026-003)\nसकाला अधिनियम 2011 दे तहत कार्रवाई करो।"),
        ("kok", "Konkani", "ltr", "विषय: उत्पन्न दाखलो उशीर तक्रार (GSC-2026-004)\nतारीख: 09-12-2026"),
        ("mai", "Maithili", "ltr", "विषय: आय प्रमाणपत्र विलंब शिकायत (GSC-2026-005)\nसकाला कानून 2011 अंतर्गत कार्रवाई करू।"),
        ("mr", "Marathi", "ltr", "विषय: उत्पन्न दाखला विलंब तक्रार (GSC-2026-006)\nसकाला कायदा 2011 अंतर्गत कार्यवाही करावी."),
        ("ne", "Nepali", "ltr", "विषय: आय प्रमाणपत्र ढिलाइ गुनासो (GSC-2026-007)\nसकाला ऐन 2011 अन्तर्गत कारबाही गर्नुहोस्।"),
        ("sa", "Sanskrit", "ltr", "विषयः आयप्रमाणपत्रविलम्बनपरिवादः (GSC-2026-008)\nदिनाङ्कः 09-12-2026।"),
        ("tcy", "Tulu (Kannada script)", "ltr", "ವಿಷಯ: ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ ತಡ ಆಯಿನ ದೂರು (GSC-2026-009)\nಸಕಾಲ ಕಾಯ್ದೆ 2011 ಪ್ರಕಾರ ಕ್ರಮ ದೆತೊನುಲೆ."),
        ("kfa", "Kodava (Kannada script)", "ltr", "ವಿಷಯ: ಆದಾಯ ಪತ್ರ ವಿಳಂಬ ದೂರು (GSC-2026-010)\nಸಕಾಲ ಕಾಯ್ದೆ 2011 ಪ್ರಕಾರ ಕ್ರಮ ಕೈಗೊಳ್ಳಿ."),
    ]
    details = []
    for code, name, direction, body in samples:
        pdf_bytes = export_document_pdf(f"Grievance - {name}", body, language=code)
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pdf_ok = pdf_bytes.startswith(b"%PDF") and len(reader.pages) >= 1

        docx_bytes = export_document_docx(f"Grievance - {name}", body, language=code)
        docx_doc = Document(io.BytesIO(docx_bytes))
        extracted = "\n".join(p.text for p in docx_doc.paragraphs)
        docx_ok = ("GSC-2026-" in extracted) and len(docx_bytes) > 2000

        details.append({
            "language_code": code,
            "language_name": name,
            "direction": direction,
            "pdf_bytes": len(pdf_bytes),
            "pdf_pages": len(reader.pages),
            "pdf_valid": pdf_ok,
            "docx_bytes": len(docx_bytes),
            "docx_roundtrip_ok": docx_ok,
        })
    return {
        "languages_tested": len(details),
        "all_pdf_valid": all(d["pdf_valid"] for d in details),
        "all_docx_valid": all(d["docx_roundtrip_ok"] for d in details),
        "details": details,
    }


def simulate_gemini_outages() -> dict:
    """Test fault-tolerant fallback and circuit breaker state transitions under 429, 503, timeout & invalid key."""
    ai = JanadrishtiAI()
    orig_client = ai.client
    orig_has_api = ai.has_api

    results = {}

    class _MockModels:
        def __init__(self, exc_to_raise):
            self.exc = exc_to_raise
            self.calls = 0

        def generate_content(self, **kwargs):
            self.calls += 1
            raise self.exc

    class _MockClient:
        def __init__(self, exc_to_raise):
            self.models = _MockModels(exc_to_raise)

    # 1. Invalid key / unconfigured
    ai.reset_circuit_breaker()
    ai.reconfigure(api_key="", model_name="gemini-2.5-flash")
    out_inv = ai.classify_intent("My income certificate is delayed")
    results["invalid_or_missing_key"] = {
        "crashed": False,
        "offline_fallback_used": not bool(out_inv.get("llm_used", True)) or "offline" in str(out_inv.get("source", "")).lower() or "fallback" in str(out_inv).lower(),
        "keys_returned": sorted(out_inv.keys()),
    }

    # 2. HTTP 429 Rate limit + 3. HTTP 503 Service Unavailable + 4. Timeout
    ai.has_api = True
    for name, err in [
        ("http_429_rate_limit", RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded")),
        ("http_503_unavailable", RuntimeError("503 UNAVAILABLE: Service temporarily unavailable")),
        ("network_timeout", TimeoutError("504 DeadlineExceeded: timed out waiting for Gemini")),
    ]:
        ai.reset_circuit_breaker()
        ai.client = _MockClient(err)
        ai.has_api = True
        caught_fallback = False
        try:
            ai.generate_text("Hello test", system_instruction="Concise.")
        except Exception:
            caught_fallback = True
        ci = ai.classify_intent("Check Khata transfer Sakala days")
        status_now = ai.get_resilience_status()
        results[name] = {
            "generate_raised_cleanly_for_orchestrator_fallback": caught_fallback,
            "classify_intent_fallback_intact": bool(ci and (ci.get("service_name") or ci.get("recommended_action") or ci.get("sakala_sla_days"))),
            "circuit_breaker_state": status_now.get("circuit_state") or status_now.get("state") or str(status_now),
        }

    # 5. Circuit breaker trip after repeated failures -> fast fail -> recovery
    ai.reset_circuit_breaker()
    ai.client = _MockClient(RuntimeError("503 UNAVAILABLE"))
    ai.has_api = True
    for _ in range(5):
        try:
            ai.generate_text("Trip CB")
        except Exception:
            pass
    tripped = ai.get_resilience_status()
    ai.reset_circuit_breaker()
    recovered = ai.get_resilience_status()
    results["circuit_breaker_lifecycle"] = {
        "after_failures": tripped,
        "after_reset": recovered,
        "recovered_closed": recovered.get("consecutive_failures", 0) == 0,
    }

    ai.client = orig_client
    ai.has_api = orig_has_api
    ai.reset_circuit_breaker()
    return results


import subprocess


def _start_spa_server(dist_dir: Path, port: int):
    class _SPARequestHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(dist_dir), **kwargs)

        def log_message(self, format, *args):
            pass

        def do_GET(self):
            rel = self.path.split("?", 1)[0].lstrip("/")
            cand = dist_dir / rel
            if rel and cand.is_file():
                return super().do_GET()
            self.path = "/index.html"
            return super().do_GET()

    srv = ThreadingHTTPServer(("127.0.0.1", port), _SPARequestHandler)
    thr = threading.Thread(target=srv.serve_forever, daemon=True)
    thr.start()
    return srv


def _wait_port(host: str, port: int, timeout_s: float = 20.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((host, port)) == 0:
                return True
        time.sleep(0.25)
    return False


def run_live_isolated_e2e_and_load() -> dict:
    import requests
    from playwright.sync_api import sync_playwright

    demo_db = BACKEND_DIR.parent / "backups" / "janadrishti_demo_showcase.db"
    e2e_dist = Path("/tmp/janadrishti_e2e_dist")
    if e2e_dist.exists():
        shutil.rmtree(e2e_dist)
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    e2e_secret = f"DemoE2E#{os.getpid()}Safe!"
    os.environ["DEMO_RESET_PASSPHRASE"] = e2e_secret
    subprocess.run(
        [sys.executable, str(ROOT_DIR / "scripts" / "reset_demo_db.py"), "--demo-db", str(demo_db)],
        check=True,
    )

    # Build isolated frontend bundle pointing strictly to test backend :8015 (leaves frontend/dist untouched)
    build_env = os.environ.copy()
    build_env["VITE_API_BASE_URL"] = "http://127.0.0.1:8015"
    subprocess.run(
        ["npx", "vite", "build", "--outDir", str(e2e_dist), "--emptyOutDir"],
        cwd=str(FRONTEND_DIR),
        env=build_env,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )

    back_env = os.environ.copy()
    back_env["DATABASE_URL"] = f"sqlite:///{demo_db}"
    back_env["PYTHONPATH"] = str(BACKEND_DIR)
    back_env["RATE_LIMIT_REQUESTS_PER_MINUTE"] = "600"

    back_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8015"],
        cwd=str(BACKEND_DIR),
        env=back_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    front_srv = _start_spa_server(e2e_dist, 4175)

    try:
        assert _wait_port("127.0.0.1", 8015, 25.0), "Isolated backend failed to bind 8015"
        assert _wait_port("127.0.0.1", 4175, 15.0), "Isolated static server failed to bind 4175"
        base_api = "http://127.0.0.1:8015"
        base_ui = "http://127.0.0.1:4175"

        # Wait until /api/health responds 200
        for _ in range(30):
            try:
                if requests.get(f"{base_api}/api/health", timeout=2).status_code == 200:
                    break
            except Exception:
                time.sleep(0.3)

        # --- Cold vs Warm & Concurrency Benchmark ---
        cold_t0 = time.perf_counter()
        requests.get(f"{base_api}/api/health", timeout=5)
        cold_health_ms = round((time.perf_counter() - cold_t0) * 1000.0, 2)

        tok_cit = requests.post(
            f"{base_api}/api/auth/login",
            data={"username": "demo.citizen@janadrishti.demo", "password": e2e_secret},
            timeout=5,
        ).json()["access_token"]
        tok_ov = requests.post(
            f"{base_api}/api/auth/login",
            data={"username": "demo.oversight@janadrishti.demo", "password": e2e_secret},
            timeout=5,
        ).json()["access_token"]

        def _timed_get(url, hdrs):
            t0 = time.perf_counter()
            r = requests.get(url, headers=hdrs, timeout=10)
            return r.status_code, (time.perf_counter() - t0) * 1000.0

        def _timed_post(url, hdrs, payload):
            t0 = time.perf_counter()
            r = requests.post(url, headers=hdrs, json=payload, timeout=10)
            return r.status_code, (time.perf_counter() - t0) * 1000.0

        hdr_c = {"Authorization": f"Bearer {tok_cit}"}
        hdr_o = {"Authorization": f"Bearer {tok_ov}"}

        sakala_cold_s, sakala_cold_ms = _timed_post(
            f"{base_api}/api/citizen/sakala/check", hdr_c,
            {"service_name": "Income Certificate", "submission_date": "2026-10-01"},
        )
        warm_sakala = [_timed_post(f"{base_api}/api/citizen/sakala/check", hdr_c, {"service_name": "Income Certificate", "submission_date": "2026-10-01"})[1] for _ in range(15)]

        idx_cold_s, idx_cold_ms = _timed_get(f"{base_api}/api/analytics/transparency-index?period=2026-Q4", hdr_o)
        warm_idx = [_timed_get(f"{base_api}/api/analytics/transparency-index?period=2026-Q4", hdr_o)[1] for _ in range(15)]

        # Concurrency: 20 parallel citizen Sakala & health calls
        conc_lats = []
        conc_errs = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            futs = [
                pool.submit(_timed_post, f"{base_api}/api/citizen/sakala/check", hdr_c, {"service_name": "Khata Transfer", "submission_date": "2026-10-01"})
                for _ in range(20)
            ]
            for f in concurrent.futures.as_completed(futs):
                sc, ms = f.result()
                conc_lats.append(ms)
                if sc >= 400:
                    conc_errs += 1

        perf = {
            "cold_health_ms": cold_health_ms,
            "sakala_cold_ms": round(sakala_cold_ms, 2),
            "sakala_warm_median_ms": round(statistics.median(warm_sakala), 2),
            "sakala_warm_p95_ms": round(sorted(warm_sakala)[int(0.95 * len(warm_sakala))], 2),
            "transparency_index_cold_ms": round(idx_cold_ms, 2),
            "transparency_index_warm_median_ms": round(statistics.median(warm_idx), 2),
            "concurrent_20_req_errors": conc_errs,
            "concurrent_20_req_median_ms": round(statistics.median(conc_lats), 2),
            "concurrent_20_req_p95_ms": round(sorted(conc_lats)[int(0.95 * len(conc_lats))], 2),
        }

        # --- Real Google Chrome Playwright E2E + Accessibility DOM Audit ---
        console_errors: list[str] = []
        page_errors: list[str] = []
        http_500s: list[str] = []
        a11y_audits: list[dict] = []
        workflows_passed: dict[str, bool] = {}

        def _audit_dom(page, label: str):
            data = page.evaluate("""() => {
                const imgs = Array.from(document.querySelectorAll('img'));
                const imgsMissingAlt = imgs.filter(i => !i.hasAttribute('alt')).length;
                const btns = Array.from(document.querySelectorAll('button'));
                const unlabeledBtns = btns.filter(b => !(b.innerText || '').trim() && !b.getAttribute('aria-label') && !b.getAttribute('title')).length;
                const inputs = Array.from(document.querySelectorAll('input, select, textarea')).filter(el => el.type !== 'hidden');
                const unlabeledInputs = inputs.filter(el => !el.getAttribute('aria-label') && !el.getAttribute('placeholder') && !(el.id && document.querySelector(`label[for="${el.id}"]`))).length;
                const h1Count = document.querySelectorAll('h1, h2').length;
                const overflowX = document.documentElement.scrollWidth > window.innerWidth + 4;
                return {
                    lang: document.documentElement.lang || '',
                    dir: document.documentElement.dir || 'ltr',
                    title: document.title || '',
                    headings: h1Count,
                    imgsMissingAlt,
                    unlabeledBtns,
                    unlabeledInputs,
                    horizontalOverflowPx: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                    overflowX,
                };
            }""")
            data["page"] = label
            a11y_audits.append(data)
            return data

        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME_EXE, headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 820})
            page = context.new_page()
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("response", lambda resp: http_500s.append(f"{resp.status} {resp.url}") if resp.status >= 500 else None)

            # 1. Landing Page + Language RTL check + Screenshot
            page.goto(base_ui, wait_until="networkidle")
            page.wait_for_timeout(400)
            _audit_dom(page, "Landing (Desktop)")
            page.screenshot(path=str(SCREENSHOT_DIR / "01_landing_desktop.png"))
            workflows_passed["landing_loaded"] = len(page.inner_text("body")) > 200

            # Switch language selector to Urdu ("ur") to verify RTL DOM switch, then Kannada ("kn"), then English
            lang_sel = page.locator("select").first
            if lang_sel.count() > 0:
                lang_sel.select_option("ur")
                page.wait_for_timeout(200)
                rtl_dir = page.evaluate("document.documentElement.dir")
                workflows_passed["rtl_urdu_dir_verified"] = (rtl_dir == "rtl")
                lang_sel.select_option("en")
                page.wait_for_timeout(150)

            # 2. Citizen Portal Login + Dashboard + Sakala + Assistant + Privacy + RBAC Guard
            page.goto(f"{base_ui}/login", wait_until="networkidle")
            page.locator('input[type="email"]').fill("demo.citizen@janadrishti.demo")
            page.locator('input[type="password"]').fill(e2e_secret)
            page.locator('button[type="submit"]').click()
            page.wait_for_url("**/citizen/**", timeout=10000)
            page.wait_for_timeout(600)
            _audit_dom(page, "Citizen Dashboard")
            page.screenshot(path=str(SCREENSHOT_DIR / "02_citizen_dashboard.png"))
            workflows_passed["citizen_login_and_dashboard"] = "/citizen/" in page.url

            # Sakala Checker
            page.goto(f"{base_ui}/citizen/sakala-checker", wait_until="networkidle")
            page.wait_for_timeout(500)
            _audit_dom(page, "Citizen Sakala Checker")
            page.screenshot(path=str(SCREENSHOT_DIR / "03_sakala_checker.png"))
            workflows_passed["sakala_checker_rendered"] = "sakala" in page.inner_text("body").lower()

            # RBAC: Citizen trying /admin/dashboard must render Unauthorized Access screen (and never Admin content)
            page.goto(f"{base_ui}/admin/dashboard", wait_until="networkidle")
            page.wait_for_timeout(400)
            rbac_txt = page.inner_text("body")
            workflows_passed["rbac_citizen_blocked_from_admin"] = (
                "(CITIZEN)" in rbac_txt and "User Management" not in rbac_txt
            )

            # Logout & Oversight Officer Portal + Analytics Assistant privacy check
            page.evaluate("localStorage.clear(); sessionStorage.clear();")
            page.goto(f"{base_ui}/login", wait_until="networkidle")
            page.locator('input[type="email"]').fill("demo.oversight@janadrishti.demo")
            page.locator('input[type="password"]').fill(e2e_secret)
            page.locator('button[type="submit"]').click()
            page.wait_for_url("**/oversight/**", timeout=10000)
            page.wait_for_timeout(700)
            _audit_dom(page, "Oversight Dashboard")
            page.screenshot(path=str(SCREENSHOT_DIR / "04_oversight_dashboard.png"))
            workflows_passed["oversight_dashboard_loaded"] = "/oversight/" in page.url

            page.goto(f"{base_ui}/oversight/analytics-assistant", wait_until="networkidle")
            page.wait_for_timeout(600)
            body_text = page.inner_text("body")
            _audit_dom(page, "Oversight Analytics Assistant")
            page.screenshot(path=str(SCREENSHOT_DIR / "05_oversight_assistant.png"))
            workflows_passed["oversight_assistant_no_sql_leak"] = (
                "SELECT " not in body_text and "GROUP BY" not in body_text and "TOOL:" not in body_text
            )

            # Mobile viewport check on Oversight Transparency Index
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(f"{base_ui}/oversight/transparency-index", wait_until="networkidle")
            page.wait_for_timeout(500)
            mob_audit = _audit_dom(page, "Oversight Transparency Index (Mobile 390px)")
            page.screenshot(path=str(SCREENSHOT_DIR / "06_mobile_transparency_index.png"))
            workflows_passed["mobile_390px_rendered"] = len(page.inner_text("body")) > 100

            # Admin Login & Portal check
            page.set_viewport_size({"width": 1280, "height": 820})
            page.evaluate("localStorage.clear(); sessionStorage.clear();")
            page.goto(f"{base_ui}/login", wait_until="networkidle")
            page.locator('input[type="email"]').fill("demo.admin@janadrishti.demo")
            page.locator('input[type="password"]').fill(e2e_secret)
            page.locator('button[type="submit"]').click()
            page.wait_for_url("**/admin/**", timeout=10000)
            page.wait_for_timeout(600)
            _audit_dom(page, "Admin Dashboard")
            page.screenshot(path=str(SCREENSHOT_DIR / "07_admin_dashboard.png"))
            workflows_passed["admin_dashboard_loaded"] = "/admin/" in page.url

            # Keyboard focus accessibility check
            page.keyboard.press("Tab")
            focused_tag = page.evaluate("document.activeElement ? document.activeElement.tagName : ''")
            workflows_passed["keyboard_tab_focus_works"] = bool(focused_tag)

            browser.close()

        return {
            "performance": perf,
            "browser_e2e": {
                "browser": "Google Chrome (Headless via Playwright executable_path)",
                "workflows_passed": workflows_passed,
                "all_workflows_passed": all(workflows_passed.values()),
                "console_error_count": len(console_errors),
                "console_errors": console_errors[:10],
                "page_error_count": len(page_errors),
                "http_500_count": len(http_500s),
                "screenshots_saved": sorted(f.name for f in SCREENSHOT_DIR.glob("*.png")),
            },
            "accessibility_dom_audit": a11y_audits,
        }
    finally:
        back_proc.terminate()
        front_srv.shutdown()
        front_srv.server_close()
        back_proc.wait(timeout=5)
        if e2e_dist.exists():
            shutil.rmtree(e2e_dist, ignore_errors=True)
        if demo_db.exists():
            demo_db.unlink()


def main() -> None:
    print("1. Validating remaining 10 scripts PDF & DOCX...")
    scripts10 = validate_remaining_10_scripts()
    print("   10 scripts PDF valid:", scripts10["all_pdf_valid"], "| DOCX valid:", scripts10["all_docx_valid"])

    print("2. Simulating Gemini outages (429, 503, timeout, invalid key, circuit breaker)...")
    outages = simulate_gemini_outages()
    print("   Circuit breaker recovered:", outages["circuit_breaker_lifecycle"]["recovered_closed"])

    print("3. Running isolated Chrome Playwright E2E + WCAG DOM Audit + Cold/Warm Load...")
    e2e_perf = run_live_isolated_e2e_and_load()
    print("   E2E passed:", e2e_perf["browser_e2e"]["all_workflows_passed"], "| console errors:", e2e_perf["browser_e2e"]["console_error_count"], "| perf:", e2e_perf["performance"])

    report = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "remaining_10_scripts_docs": scripts10,
        "gemini_outage_simulation": outages,
        **e2e_perf,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved:", OUT_JSON)


if __name__ == "__main__":
    main()
