#!/usr/bin/env bash
# ==============================================================================
# Restart_Janadrishti.command
# Safely stops the active Janadrishti instance and starts a fresh one,
# opening Google Chrome once ready.
# ==============================================================================

set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${CYAN}========================================${NC}"
echo -e "${CYAN}        RESTARTING JANADRISHTI          ${NC}"
echo -e "${CYAN}========================================${NC}"

"$SCRIPT_DIR/Stop_Janadrishti.command" --quiet || true
sleep 0.5

exec "$SCRIPT_DIR/Run_Janadrishti.command" ${1+"$@"}
