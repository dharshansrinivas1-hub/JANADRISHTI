#!/usr/bin/env bash
# ==============================================================================
# Stop_Janadrishti.command
# Safely stops Janadrishti processes started by Run_Janadrishti.command.
# Never terminates unrelated Python, Node.js, or pre-existing MySQL services.
# ==============================================================================

set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="$SCRIPT_DIR/logs"
PID_DIR="$LOG_DIR/.pids"
STARTUP_LOG="$LOG_DIR/startup.log"

QUIET=0
NO_PAUSE="${JANADRISHTI_NO_PAUSE:-0}"
for arg in ${1+"$@"}; do
  case "$arg" in
    --quiet) QUIET=1; NO_PAUSE=1 ;;
    --no-pause) NO_PAUSE=1 ;;
  esac
done

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
RED='\033[0;31m'
NC='\033[0m'

mkdir -p "$LOG_DIR" "$PID_DIR"

log_line() {
  local msg="$1"
  printf "[%s] %s\n" "$(date '+%Y-%m-%d %H:%M:%S')" "$msg" >> "$STARTUP_LOG"
  if [[ "$QUIET" -eq 0 ]]; then
    echo -e "$msg"
  fi
}

is_janadrishti_process() {
  local pid="$1"
  local expected_tag="$2"
  if [[ -z "$pid" ]] || ! kill -0 "$pid" 2>/dev/null; then
    return 1
  fi
  local cmdline
  cmdline="$(ps -p "$pid" -o command= 2>/dev/null || true)"
  if [[ -z "$cmdline" ]]; then
    return 1
  fi
  case "$expected_tag" in
    backend)
      [[ "$cmdline" == *"uvicorn"* && "$cmdline" == *"app.main:app"* ]] && return 0
      ;;
    frontend)
      if [[ "$cmdline" == *"vite"* || "$cmdline" == *"npm"* ]] || pgrep -P "$pid" -f "vite" >/dev/null 2>&1; then
        return 0
      fi
      ;;
  esac
  return 1
}

stop_tracked_service() {
  local name="$1"
  local pid_file="$PID_DIR/${name}.pid"
  local port_file="$PID_DIR/${name}.port"

  if [[ ! -f "$pid_file" ]]; then
    if [[ -f "$port_file" ]]; then
      rm -f "$port_file"
    fi
    return 1
  fi

  local pid
  pid="$(cat "$pid_file" 2>/dev/null | tr -d '[:space:]')"
  rm -f "$pid_file" "$port_file"

  if ! is_janadrishti_process "$pid" "$name"; then
    log_line "${YELLOW}[INFO]${NC} No active tracked Janadrishti ${name} PID (${pid:-none}) found."
    return 1
  fi

  # Terminate direct child processes started under this wrapper first (e.g. npm -> node/vite)
  local children
  children="$(pgrep -P "$pid" 2>/dev/null || true)"

  kill -TERM "$pid" 2>/dev/null || true
  if [[ -n "$children" ]]; then
    for cpid in $children; do
      kill -TERM "$cpid" 2>/dev/null || true
    done
  fi

  local waited=0
  while kill -0 "$pid" 2>/dev/null && [[ "$waited" -lt 25 ]]; do
    sleep 0.2
    waited=$((waited + 1))
  done

  if kill -0 "$pid" 2>/dev/null; then
    kill -KILL "$pid" 2>/dev/null || true
  fi
  if [[ -n "$children" ]]; then
    for cpid in $children; do
      if kill -0 "$cpid" 2>/dev/null; then
        kill -KILL "$cpid" 2>/dev/null || true
      fi
    done
  fi

  log_line "${GREEN}[OK]${NC} Stopped Janadrishti ${name} (PID: ${pid})"
  return 0
}

if [[ "$QUIET" -eq 0 ]]; then
  echo -e "${CYAN}========================================${NC}"
  echo -e "${CYAN}         STOPPING JANADRISHTI           ${NC}"
  echo -e "${CYAN}========================================${NC}"
fi

stopped_any=0
if stop_tracked_service "frontend"; then
  stopped_any=1
fi
if stop_tracked_service "backend"; then
  stopped_any=1
fi

# Only stop local MySQL if Run_Janadrishti.command itself started it
MYSQL_FLAG_FILE="$PID_DIR/mysql_started"
if [[ -f "$MYSQL_FLAG_FILE" ]]; then
  mysql_flag="$(cat "$MYSQL_FLAG_FILE" 2>/dev/null | tr -d '[:space:]')"
  rm -f "$MYSQL_FLAG_FILE"
  if [[ "$mysql_flag" == "1" ]]; then
    if command -v brew >/dev/null 2>&1; then
      brew services stop mysql >/dev/null 2>&1 || true
      log_line "${GREEN}[OK]${NC} Stopped launcher-initiated local MySQL service"
    elif command -v mysql.server >/dev/null 2>&1; then
      mysql.server stop >/dev/null 2>&1 || true
      log_line "${GREEN}[OK]${NC} Stopped launcher-initiated mysql.server"
    fi
  fi
fi

if [[ "$stopped_any" -eq 0 ]] && [[ "$QUIET" -eq 0 ]]; then
  echo -e "${YELLOW}[INFO]${NC} No tracked Janadrishti processes are currently running."
fi

if [[ "$QUIET" -eq 0 ]] && [[ "$NO_PAUSE" != "1" ]] && [[ -t 0 ]]; then
  echo ""
  read -r -p "Press Enter to close this window..." _
fi

exit 0
