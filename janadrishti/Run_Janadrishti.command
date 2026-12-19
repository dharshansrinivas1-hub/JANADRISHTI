#!/usr/bin/env bash
# ==============================================================================
# Run_Janadrishti.command
# One-click macOS launcher for Janadrishti (ಜನದೃಷ್ಟಿ)
# Verifies environment, initializes database non-destructively, starts FastAPI
# backend + React/Vite frontend, handles port conflicts, logs cleanly, and
# opens Google Chrome automatically.
# ==============================================================================

set -u

# Ensure Finder double-click inherits Homebrew / macOS Python & Node binary paths
export PATH="/opt/homebrew/bin:/usr/local/bin:/Library/Frameworks/Python.framework/Versions/Current/bin:$PATH"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
FRONTEND_DIR="$SCRIPT_DIR/frontend"
LOG_DIR="$SCRIPT_DIR/logs"
PID_DIR="$LOG_DIR/.pids"

BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"
STARTUP_LOG="$LOG_DIR/startup.log"

DETACH=0
OPEN_BROWSER=1
DEV_LAUNCH=0
NO_PAUSE="${JANADRISHTI_NO_PAUSE:-0}"

for arg in ${1+"$@"}; do
  case "$arg" in
    --detach) DETACH=1; NO_PAUSE=1 ;;
    --no-browser) OPEN_BROWSER=0 ;;
    --no-pause) NO_PAUSE=1 ;;
    --dev) DEV_LAUNCH=1 ;;
  esac
done

# Terminal colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

mkdir -p "$LOG_DIR" "$PID_DIR"
: > "$STARTUP_LOG"

STARTED_BACKEND=0
STARTED_FRONTEND=0
STARTED_MYSQL=0
BACKEND_PORT=8000
FRONTEND_PORT=5173
BACKEND_PID=""
FRONTEND_PID=""

log_to_file() {
  printf "[%s] %s\n" "$(date '+%Y-%m-%d %H:%M:%S')" "$1" >> "$STARTUP_LOG"
}

step_ok() {
  echo -e "${GREEN}[OK]${NC} $1"
  log_to_file "[OK] $1"
}

step_warn() {
  echo -e "${YELLOW}[WARN]${NC} $1"
  log_to_file "[WARN] $1"
}

step_info() {
  echo -e "${BLUE}[INFO]${NC} $1"
  log_to_file "[INFO] $1"
}

fail_and_hold() {
  local message="$1"
  local hint="${2:-Check $STARTUP_LOG, $BACKEND_LOG, and $FRONTEND_LOG for details.}"
  echo ""
  echo -e "${RED}[ERROR]${NC} $message"
  echo -e "${YELLOW}Recovery:${NC} $hint"
  echo -e "${YELLOW}Logs directory:${NC} $LOG_DIR"
  log_to_file "[ERROR] $message | Hint: $hint"

  # Roll back any processes started during this failed attempt
  cleanup_started_processes 1

  if [[ "$NO_PAUSE" != "1" ]] && [[ -t 0 ]]; then
    echo ""
    read -r -p "Press Enter to close this window..." _
  fi
  exit 1
}

cleanup_started_processes() {
  local is_rollback="${1:-0}"
  if [[ "$STARTED_FRONTEND" -eq 1 ]] && [[ -n "$FRONTEND_PID" ]] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
    local fkids
    fkids="$(pgrep -P "$FRONTEND_PID" 2>/dev/null || true)"
    kill -TERM "$FRONTEND_PID" 2>/dev/null || true
    for k in $fkids; do kill -TERM "$k" 2>/dev/null || true; done
    sleep 0.5
    kill -KILL "$FRONTEND_PID" 2>/dev/null || true
    rm -f "$PID_DIR/frontend.pid" "$PID_DIR/frontend.port"
  fi
  if [[ "$STARTED_BACKEND" -eq 1 ]] && [[ -n "$BACKEND_PID" ]] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    local bkids
    bkids="$(pgrep -P "$BACKEND_PID" 2>/dev/null || true)"
    kill -TERM "$BACKEND_PID" 2>/dev/null || true
    for k in $bkids; do kill -TERM "$k" 2>/dev/null || true; done
    sleep 0.5
    kill -KILL "$BACKEND_PID" 2>/dev/null || true
    rm -f "$PID_DIR/backend.pid" "$PID_DIR/backend.port"
  fi
  if [[ "$STARTED_MYSQL" -eq 1 ]] && [[ "$is_rollback" -eq 1 ]]; then
    if command -v brew >/dev/null 2>&1; then
      brew services stop mysql >/dev/null 2>&1 || true
    elif command -v mysql.server >/dev/null 2>&1; then
      mysql.server stop >/dev/null 2>&1 || true
    fi
    rm -f "$PID_DIR/mysql_started"
  fi
}

handle_sigint() {
  echo ""
  echo -e "${YELLOW}Shutting down Janadrishti gracefully...${NC}"
  "$SCRIPT_DIR/Stop_Janadrishti.command" --quiet || cleanup_started_processes 0
  echo -e "${GREEN}[OK]${NC} Janadrishti stopped cleanly."
  exit 0
}

find_python_venv() {
  local candidates=(
    "$BACKEND_DIR/.venv"
    "$BACKEND_DIR/venv"
    "$SCRIPT_DIR/.venv"
    "$(dirname "$SCRIPT_DIR")/.venv"
  )
  for dir in "${candidates[@]}"; do
    if [[ -x "$dir/bin/python" ]]; then
      echo "$dir"
      return 0
    fi
  done
  return 1
}

is_port_busy() {
  local port="$1"
  lsof -nP -iTCP:"$port" -sTCP:LISTEN -t >/dev/null 2>&1
}

port_owner_name() {
  local port="$1"
  local pid
  pid="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null | head -n 1 || true)"
  if [[ -n "$pid" ]]; then
    ps -p "$pid" -o comm= 2>/dev/null | xargs basename 2>/dev/null || echo "PID $pid"
  else
    echo "unknown process"
  fi
}

is_janadrishti_backend_at_port() {
  local port="$1"
  local body
  body="$(curl -sf --max-time 2 "http://127.0.0.1:${port}/" 2>/dev/null || true)"
  [[ "$body" == *"Janadrishti"* ]]
}

is_janadrishti_frontend_at_port() {
  local port="$1"
  local body
  body="$(curl -sf --max-time 2 "http://localhost:${port}/" 2>/dev/null || curl -sf --max-time 2 "http://127.0.0.1:${port}/" 2>/dev/null || true)"
  [[ "$body" == *"Janadrishti"* || "$body" == *"root"* ]]
}

find_free_port() {
  local start_port="$1"
  local end_port="$2"
  local p="$start_port"
  while [[ "$p" -le "$end_port" ]]; do
    if ! is_port_busy "$p"; then
      echo "$p"
      return 0
    fi
    p=$((p + 1))
  done
  return 1
}

json_field() {
  local json_str="$1"
  local field="$2"
  "$VENV_PYTHON" - "$json_str" "$field" <<'PY'
import json, sys
data = json.loads(sys.argv[1])
val = data
for part in sys.argv[2].split("."):
    if isinstance(val, dict):
        val = val.get(part)
    else:
        val = None
if val is None:
    print("")
elif isinstance(val, bool):
    print("true" if val else "false")
else:
    print(str(val))
PY
}

open_frontend_browser() {
  local url="$1"
  if [[ "$OPEN_BROWSER" -eq 0 ]]; then
    step_info "Browser auto-launch skipped (--no-browser)"
    return 0
  fi

  if open -Ra "Google Chrome" >/dev/null 2>&1; then
    if open -a "Google Chrome" "$url" >/dev/null 2>&1; then
      step_ok "Opening Google Chrome ($url)"
      return 0
    fi
  fi

  step_warn "Google Chrome not found — opening default macOS web browser instead."
  if open "$url" >/dev/null 2>&1; then
    step_ok "Opened default browser ($url)"
  else
    step_warn "Could not open browser automatically. Please visit: $url"
  fi
}

clear 2>/dev/null || true
echo -e "${CYAN}${BOLD}========================================${NC}"
echo -e "${CYAN}${BOLD}           JANADRISHTI                  ${NC}"
echo -e "${CYAN}  GenAI for Governance Transparency     ${NC}"
echo -e "${CYAN}${BOLD}========================================${NC}"
echo ""
log_to_file "=== Janadrishti Launcher Started (PROJECT_DIR=$SCRIPT_DIR) ==="

# ------------------------------------------------------------------------------
# Step 1: Verify core project directories & system binaries
# ------------------------------------------------------------------------------
if [[ ! -f "$BACKEND_DIR/app/main.py" ]] || [[ ! -f "$FRONTEND_DIR/package.json" ]]; then
  fail_and_hold \
    "Invalid project layout detected under $SCRIPT_DIR." \
    "Place Run_Janadrishti.command in the root janadrishti folder containing backend/ and frontend/."
fi

if ! command -v python3 >/dev/null 2>&1; then
  fail_and_hold \
    "Python 3 is not installed." \
    "Install Python 3.11+ via Homebrew ('brew install python') or https://www.python.org/downloads/macos/."
fi

if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
  fail_and_hold \
    "Python 3.10 or newer is required (found: $(python3 --version 2>&1))." \
    "Upgrade Python via 'brew install python'."
fi

if ! command -v node >/dev/null 2>&1; then
  fail_and_hold \
    "Node.js is not installed." \
    "Install Node.js 18+ via Homebrew ('brew install node') or https://nodejs.org/."
fi

if ! command -v npm >/dev/null 2>&1; then
  fail_and_hold \
    "npm is not installed." \
    "Reinstall Node.js via 'brew install node'."
fi

step_ok "Checking system requirements ($(python3 --version 2>&1), Node $(node -v 2>&1))"

# ------------------------------------------------------------------------------
# Step 2: Python virtual environment & cached backend dependencies
# ------------------------------------------------------------------------------
VENV_DIR="$(find_python_venv || true)"
if [[ -z "$VENV_DIR" ]]; then
  step_info "Creating Python virtual environment at backend/.venv..."
  if ! python3 -m venv "$BACKEND_DIR/.venv" >> "$STARTUP_LOG" 2>&1; then
    fail_and_hold \
      "Failed to create Python virtual environment at $BACKEND_DIR/.venv." \
      "Ensure write permissions on the project folder and Python venv support."
  fi
  VENV_DIR="$BACKEND_DIR/.venv"
fi

VENV_PYTHON="$VENV_DIR/bin/python"
if [[ ! -x "$VENV_PYTHON" ]]; then
  fail_and_hold \
    "Python interpreter missing inside virtual environment ($VENV_DIR)." \
    "Remove $VENV_DIR and re-run Run_Janadrishti.command."
fi

step_ok "Python environment ready ($("$VENV_PYTHON" --version 2>&1))"

REQ_FILE="$BACKEND_DIR/requirements.txt"
REQ_STAMP="$VENV_DIR/.janadrishti_req.sha256"
CUR_REQ_HASH="$(shasum -a 256 "$REQ_FILE" | awk '{print $1}')"
OLD_REQ_HASH=""
[[ -f "$REQ_STAMP" ]] && OLD_REQ_HASH="$(cat "$REQ_STAMP" 2>/dev/null || true)"

NEED_PIP=0
if [[ "$CUR_REQ_HASH" != "$OLD_REQ_HASH" ]]; then
  NEED_PIP=1
elif ! "$VENV_PYTHON" -c "import fastapi, uvicorn, sqlalchemy, jose, bcrypt, google.genai, fpdf, docx" >/dev/null 2>&1; then
  NEED_PIP=1
fi

if [[ "$NEED_PIP" -eq 1 ]]; then
  step_info "Installing/updating backend Python dependencies..."
  if ! "$VENV_PYTHON" -m pip install -r "$REQ_FILE" >> "$STARTUP_LOG" 2>&1; then
    fail_and_hold \
      "Failed to install backend Python dependencies from requirements.txt." \
      "Check internet access and inspect $STARTUP_LOG."
  fi
  echo "$CUR_REQ_HASH" > "$REQ_STAMP"
fi
step_ok "Backend dependencies ready"

# ------------------------------------------------------------------------------
# Step 3: Frontend Node dependencies (cached via SHA-256)
# ------------------------------------------------------------------------------
PKG_HASH_SRC="$FRONTEND_DIR/package.json"
[[ -f "$FRONTEND_DIR/package-lock.json" ]] && PKG_HASH_SRC="$FRONTEND_DIR/package-lock.json"
PKG_STAMP="$FRONTEND_DIR/node_modules/.janadrishti_pkg.sha256"
CUR_PKG_HASH="$(shasum -a 256 "$PKG_HASH_SRC" | awk '{print $1}')"
OLD_PKG_HASH=""
[[ -f "$PKG_STAMP" ]] && OLD_PKG_HASH="$(cat "$PKG_STAMP" 2>/dev/null || true)"

if [[ ! -x "$FRONTEND_DIR/node_modules/.bin/vite" ]] || [[ "$CUR_PKG_HASH" != "$OLD_PKG_HASH" ]]; then
  step_info "Installing/updating frontend Node.js dependencies..."
  if ! (cd "$FRONTEND_DIR" && npm install >> "$STARTUP_LOG" 2>&1); then
    fail_and_hold \
      "Failed to install frontend npm dependencies." \
      "Check internet connection and run 'npm install' inside $FRONTEND_DIR."
  fi
  mkdir -p "$FRONTEND_DIR/node_modules"
  echo "$CUR_PKG_HASH" > "$PKG_STAMP"
fi
step_ok "Frontend dependencies ready"

# ------------------------------------------------------------------------------
# Step 4: Environment file & safe configuration check
# ------------------------------------------------------------------------------
if [[ ! -f "$BACKEND_DIR/.env" ]] && [[ ! -f "$SCRIPT_DIR/.env" ]]; then
  if [[ -f "$SCRIPT_DIR/.env.example" ]]; then
    cp "$SCRIPT_DIR/.env.example" "$BACKEND_DIR/.env"
    step_info "Created default backend/.env from .env.example (edit to add GEMINI_API_KEY)."
  else
    step_warn "No .env or .env.example found; running with built-in safe SQLite & fallback defaults."
  fi
fi

PROBE_JSON="$("$VENV_PYTHON" "$SCRIPT_DIR/scripts/env_probe.py" 2>/dev/null || true)"
if [[ -z "$PROBE_JSON" ]]; then
  fail_and_hold \
    "Failed to load backend configuration (app/config.py)." \
    "Verify syntax of backend/.env and inspect $STARTUP_LOG."
fi

DB_SCHEME="$(json_field "$PROBE_JSON" "db_scheme")"
DB_HOST="$(json_field "$PROBE_JSON" "db_host")"
DB_PORT="$(json_field "$PROBE_JSON" "db_port")"
HAS_GEMINI="$(json_field "$PROBE_JSON" "has_gemini_key")"
GEMINI_MODEL="$(json_field "$PROBE_JSON" "gemini_model")"
GEMINI_REACHABLE="$(json_field "$PROBE_JSON" "gemini_reachable")"

# ------------------------------------------------------------------------------
# Step 5: Database verification & non-destructive startup / migration
# ------------------------------------------------------------------------------
DB_RES="$("$VENV_PYTHON" "$SCRIPT_DIR/scripts/db_check.py" 2>>"$STARTUP_LOG" || true)"
DB_OK="$(json_field "$DB_RES" "ok" 2>/dev/null || echo "false")"

if [[ "$DB_OK" != "true" ]] && [[ "$DB_SCHEME" == "mysql" ]]; then
  step_info "MySQL (${DB_HOST}:${DB_PORT}) not reachable — attempting to start local MySQL service..."
  if command -v brew >/dev/null 2>&1 && brew services list 2>/dev/null | grep -q "mysql"; then
    brew services start mysql >> "$STARTUP_LOG" 2>&1 || true
    STARTED_MYSQL=1
    echo "1" > "$PID_DIR/mysql_started"
  elif command -v mysql.server >/dev/null 2>&1; then
    mysql.server start >> "$STARTUP_LOG" 2>&1 || true
    STARTED_MYSQL=1
    echo "1" > "$PID_DIR/mysql_started"
  fi

  # Wait up to 15s for MySQL to accept connections
  for _ in $(seq 1 30); do
    DB_RES="$("$VENV_PYTHON" "$SCRIPT_DIR/scripts/db_check.py" 2>>"$STARTUP_LOG" || true)"
    DB_OK="$(json_field "$DB_RES" "ok" 2>/dev/null || echo "false")"
    [[ "$DB_OK" == "true" ]] && break
    sleep 0.5
  done
fi

if [[ "$DB_OK" != "true" ]]; then
  DB_ERR="$(json_field "$DB_RES" "error" 2>/dev/null || echo "Database check failed")"
  fail_and_hold \
    "Database connection failed ($DB_SCHEME): $DB_ERR" \
    "Ensure MySQL is running & credentials in backend/.env are valid, or use SQLite default."
fi

step_ok "Database connection established ($DB_SCHEME; existing records preserved)"

# ------------------------------------------------------------------------------
# Step 6: Port checks & existing Janadrishti instance reuse
# ------------------------------------------------------------------------------
BACKEND_REUSED=0
FRONTEND_REUSED=0

if is_port_busy "$BACKEND_PORT"; then
  if is_janadrishti_backend_at_port "$BACKEND_PORT"; then
    ENV_CHANGED=0
    if [[ -f "$PID_DIR/backend.pid" ]]; then
      if { [[ -f "$BACKEND_DIR/.env" ]] && [[ "$BACKEND_DIR/.env" -nt "$PID_DIR/backend.pid" ]]; } || \
         { [[ -f "$SCRIPT_DIR/.env" ]] && [[ "$SCRIPT_DIR/.env" -nt "$PID_DIR/backend.pid" ]]; }; then
        ENV_CHANGED=1
      fi
    fi
    if [[ "$ENV_CHANGED" -eq 1 ]]; then
      step_info "Environment configuration (.env) updated — restarting backend cleanly..."
      "$SCRIPT_DIR/Stop_Janadrishti.command" --quiet || true
      sleep 0.5
    else
      BACKEND_REUSED=1
      step_info "Existing Janadrishti backend detected on port $BACKEND_PORT — reusing instance."
    fi
  else
    OWNER="$(port_owner_name "$BACKEND_PORT")"
    step_warn "Port $BACKEND_PORT is occupied by unrelated process ($OWNER). Selecting alternate port..."
    ALT_BACK="$(find_free_port 8001 8015 || true)"
    if [[ -z "$ALT_BACK" ]]; then
      fail_and_hold "All backend ports 8000-8015 are occupied." "Free a port and retry."
    fi
    BACKEND_PORT="$ALT_BACK"
    step_info "Using backend port $BACKEND_PORT (will not stop unrelated process on 8000)."
  fi
fi

if is_port_busy "$FRONTEND_PORT"; then
  if [[ "$BACKEND_REUSED" -eq 1 ]] && is_janadrishti_frontend_at_port "$FRONTEND_PORT"; then
    FRONTEND_REUSED=1
    step_info "Existing Janadrishti frontend detected on port $FRONTEND_PORT — reusing instance."
  else
    OWNER="$(port_owner_name "$FRONTEND_PORT")"
    step_warn "Port $FRONTEND_PORT is occupied by unrelated process ($OWNER). Selecting alternate port..."
    ALT_FRONT="$(find_free_port 5174 5185 || true)"
    if [[ -z "$ALT_FRONT" ]]; then
      fail_and_hold "All frontend ports 5173-5185 are occupied." "Free a port and retry."
    fi
    FRONTEND_PORT="$ALT_FRONT"
    step_info "Using frontend port $FRONTEND_PORT (will not stop unrelated process on 5173)."
  fi
fi

BACKEND_URL="http://127.0.0.1:${BACKEND_PORT}"
FRONTEND_URL="http://127.0.0.1:${FRONTEND_PORT}"

if [[ "$DEV_LAUNCH" -eq 1 ]]; then
  RUNTIME_DEV_MODE="true"
  RUNTIME_API_DOCS="true"
else
  RUNTIME_DEV_MODE="false"
  RUNTIME_API_DOCS="false"
fi

# ------------------------------------------------------------------------------
# Step 7: Start Backend if not already running (bound strictly to 127.0.0.1)
# ------------------------------------------------------------------------------
if [[ "$BACKEND_REUSED" -eq 0 ]]; then
  : > "$BACKEND_LOG"
  DEV_MODE="$RUNTIME_DEV_MODE" ENABLE_API_DOCS="$RUNTIME_API_DOCS" \
    CORS_ORIGINS="http://127.0.0.1:${FRONTEND_PORT},http://localhost:${FRONTEND_PORT}" \
    PYTHONPATH="$BACKEND_DIR" "$VENV_PYTHON" "$SCRIPT_DIR/scripts/spawn_bg.py" \
    "$BACKEND_DIR" "$BACKEND_LOG" "$PID_DIR/backend.pid" \
    "$VENV_PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port "$BACKEND_PORT"
  BACKEND_PID="$(cat "$PID_DIR/backend.pid" 2>/dev/null || true)"
  STARTED_BACKEND=1
  echo "$BACKEND_PORT" > "$PID_DIR/backend.port"

  READY_BACK=0
  for _ in $(seq 1 60); do
    if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
      break
    fi
    if curl -sf --max-time 1 "${BACKEND_URL}/" >/dev/null 2>&1; then
      READY_BACK=1
      break
    fi
    sleep 0.5
  done

  if [[ "$READY_BACK" -ne 1 ]]; then
    echo ""
    echo -e "${RED}Last lines of backend.log:${NC}"
    tail -n 20 "$BACKEND_LOG" 2>/dev/null || true
    fail_and_hold \
      "Backend server failed to start on ${BACKEND_URL}." \
      "Inspect $BACKEND_LOG for Python or database errors."
  fi
fi
step_ok "Backend server running (${BACKEND_URL})"

# ------------------------------------------------------------------------------
# Step 8: Build & Serve Production Frontend Assets (or --dev HMR server)
# ------------------------------------------------------------------------------
if [[ "$FRONTEND_REUSED" -eq 0 ]]; then
  : > "$FRONTEND_LOG"
  if [[ "$DEV_LAUNCH" -eq 1 ]]; then
    VITE_API_BASE_URL="$BACKEND_URL" "$VENV_PYTHON" "$SCRIPT_DIR/scripts/spawn_bg.py" \
      "$FRONTEND_DIR" "$FRONTEND_LOG" "$PID_DIR/frontend.pid" \
      "$FRONTEND_DIR/node_modules/.bin/vite" --port "$FRONTEND_PORT" --host 127.0.0.1
  else
    SRC_HASH="$(find "$FRONTEND_DIR/src" "$FRONTEND_DIR/index.html" "$FRONTEND_DIR/vite.config.js" -type f 2>/dev/null | sort | xargs shasum -a 256 | shasum -a 256 | awk '{print $1}')"
    DIST_STAMP_VAL="${SRC_HASH}:${BACKEND_URL}"
    DIST_STAMP_FILE="$FRONTEND_DIR/dist/.janadrishti_dist.stamp"
    OLD_DIST_STAMP=""
    [[ -f "$DIST_STAMP_FILE" ]] && OLD_DIST_STAMP="$(cat "$DIST_STAMP_FILE" 2>/dev/null || true)"
    if [[ ! -f "$FRONTEND_DIR/dist/index.html" ]] || [[ "$DIST_STAMP_VAL" != "$OLD_DIST_STAMP" ]]; then
      step_info "Building hardened frontend production bundle (sourcemap disabled)..."
      if ! (cd "$FRONTEND_DIR" && VITE_API_BASE_URL="$BACKEND_URL" npm run build >> "$STARTUP_LOG" 2>&1); then
        fail_and_hold "Frontend production build failed." "Inspect $STARTUP_LOG."
      fi
      echo "$DIST_STAMP_VAL" > "$DIST_STAMP_FILE"
    fi
    "$VENV_PYTHON" "$SCRIPT_DIR/scripts/spawn_bg.py" \
      "$FRONTEND_DIR" "$FRONTEND_LOG" "$PID_DIR/frontend.pid" \
      "$FRONTEND_DIR/node_modules/.bin/vite" preview --port "$FRONTEND_PORT" --host 127.0.0.1 --strictPort
  fi
  FRONTEND_PID="$(cat "$PID_DIR/frontend.pid" 2>/dev/null || true)"
  STARTED_FRONTEND=1
  echo "$FRONTEND_PORT" > "$PID_DIR/frontend.port"

  READY_FRONT=0
  for _ in $(seq 1 60); do
    if ! kill -0 "$FRONTEND_PID" 2>/dev/null; then
      break
    fi
    if curl -sf --max-time 1 "${FRONTEND_URL}/" >/dev/null 2>&1 || curl -sf --max-time 1 "http://127.0.0.1:${FRONTEND_PORT}/" >/dev/null 2>&1; then
      READY_FRONT=1
      break
    fi
    sleep 0.5
  done

  if [[ "$READY_FRONT" -ne 1 ]]; then
    echo ""
    echo -e "${RED}Last lines of frontend.log:${NC}"
    tail -n 20 "$FRONTEND_LOG" 2>/dev/null || true
    fail_and_hold \
      "Frontend server failed to start on ${FRONTEND_URL}." \
      "Inspect $FRONTEND_LOG for Vite or Node errors."
  fi
fi
step_ok "Frontend server running (${FRONTEND_URL})"

# ------------------------------------------------------------------------------
# Step 9: Gemini readiness status (honest reporting)
# ------------------------------------------------------------------------------
if [[ "$HAS_GEMINI" == "true" ]] && [[ "$GEMINI_REACHABLE" == "true" ]]; then
  step_ok "Gemini configuration detected (model: ${GEMINI_MODEL})"
elif [[ "$HAS_GEMINI" == "true" ]] && [[ "$GEMINI_REACHABLE" == "false" ]]; then
  step_warn "Gemini API key configured, but network/Gemini host is unreachable (offline fallback active)"
else
  step_warn "GEMINI_API_KEY not set in backend/.env (running with grounded offline fallback)"
fi

# ------------------------------------------------------------------------------
# Step 10: Launch Google Chrome
# ------------------------------------------------------------------------------
open_frontend_browser "$FRONTEND_URL"

echo ""
echo -e "${GREEN}${BOLD}JANADRISHTI IS READY${NC}"
echo ""
echo -e "Frontend: ${CYAN}${FRONTEND_URL}${NC}"
echo -e "Backend:  ${CYAN}${BACKEND_URL}${NC}"
echo -e "Logs:     ${LOG_DIR}"
echo ""

if [[ "$DETACH" -eq 1 ]]; then
  echo -e "Detached mode active. Run ${BOLD}./Stop_Janadrishti.command${NC} to stop servers."
  exit 0
fi

# If both servers were already running before this launch, leave them running cleanly
if [[ "$STARTED_BACKEND" -eq 0 ]] && [[ "$STARTED_FRONTEND" -eq 0 ]]; then
  echo -e "${YELLOW}Existing Janadrishti instance is active in background.${NC}"
  echo -e "Use ${BOLD}Stop_Janadrishti.command${NC} whenever you want to stop it."
  if [[ "$NO_PAUSE" != "1" ]] && [[ -t 0 ]]; then
    echo ""
    read -r -p "Press Enter to close this window..." _
  fi
  exit 0
fi

trap handle_sigint INT TERM

echo -e "Press ${BOLD}Ctrl+C${NC} to stop Janadrishti (or double-click ${BOLD}Stop_Janadrishti.command${NC})."
echo -e "${CYAN}========================================${NC}"

# Monitor spawned processes while terminal stays open
while true; do
  if [[ "$STARTED_BACKEND" -eq 1 ]] && ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    fail_and_hold "Backend process exited unexpectedly." "Inspect $BACKEND_LOG."
  fi
  if [[ "$STARTED_FRONTEND" -eq 1 ]] && ! kill -0 "$FRONTEND_PID" 2>/dev/null; then
    fail_and_hold "Frontend process exited unexpectedly." "Inspect $FRONTEND_LOG."
  fi
  sleep 2
done
