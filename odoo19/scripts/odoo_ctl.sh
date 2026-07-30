#!/usr/bin/env bash
# Agent-friendly Odoo control: start detaches and exits 0.
# Usage:
#   ./scripts/odoo_ctl.sh start|stop|restart|status
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${ODOO_PORT:-8071}"
PIDFILE="$ROOT/odoo.pid"
PYTHON="$ROOT/.venv/Scripts/python.exe"
BIN="$ROOT/server/odoo-bin"
CONF="$ROOT/config/odoo.conf"
LOG="$ROOT/logs/odoo.log"

listening_pids() {
  # Prefer grep (Git Bash); fall back to rg if present.
  if command -v rg >/dev/null 2>&1; then
    netstat -ano 2>/dev/null | rg "${PORT}.*LISTENING" | awk '{print $NF}' | sort -u
  else
    netstat -ano 2>/dev/null | grep "${PORT}" | grep "LISTENING" | awk '{print $NF}' | sort -u
  fi
}

cmd_stop() {
  local pids
  pids="$(listening_pids || true)"
  if [[ -f "$PIDFILE" ]]; then
    kill "$(cat "$PIDFILE")" 2>/dev/null || taskkill //PID "$(cat "$PIDFILE")" //F 2>/dev/null || true
    rm -f "$PIDFILE"
  fi
  if [[ -n "${pids:-}" ]]; then
    for p in $pids; do
      kill "$p" 2>/dev/null || taskkill //PID "$p" //F 2>/dev/null || true
    done
  fi
  sleep 1
  echo "stopped"
}

cmd_start() {
  if [[ -n "$(listening_pids || true)" ]]; then
    echo "already listening on $PORT: $(listening_pids)"
    exit 0
  fi
  mkdir -p "$ROOT/logs"
  # Detach from this shell so later stop does not mark this invocation as failed.
  "$PYTHON" "$BIN" --config "$CONF" --pidfile "$PIDFILE" >>"$LOG" 2>&1 &
  disown $! 2>/dev/null || true
  for _ in $(seq 1 40); do
    if [[ -n "$(listening_pids || true)" ]]; then
      echo "started pid=$(listening_pids | head -1) port=$PORT"
      exit 0
    fi
    sleep 0.5
  done
  echo "failed to start; see $LOG" >&2
  exit 1
}

cmd_status() {
  local pids
  pids="$(listening_pids || true)"
  if [[ -n "$pids" ]]; then
    echo "up pids=$pids port=$PORT"
    exit 0
  fi
  echo "down"
  exit 1
}

case "${1:-status}" in
  start) cmd_start ;;
  stop) cmd_stop ;;
  restart) cmd_stop; cmd_start ;;
  status) cmd_status ;;
  *)
    echo "usage: $0 start|stop|restart|status" >&2
    exit 2
    ;;
esac
