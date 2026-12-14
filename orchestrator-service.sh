#!/usr/bin/env bash
set -u

ROOT=/home/ubuntu/OLYPHANTS
RUN="$ROOT/.run"
ORCH_DIR="$ROOT/.orchestrator"
PID_FILE="$RUN/orchestrator.pid"
LOCK_FILE="$RUN/orchestrator.lock"
LOG_FILE="$ORCH_DIR/service.log"
PYTHON=$(command -v python3)

mkdir -p "$RUN" "$ORCH_DIR"

log() {
  printf '%s %s\n' "$(date '+%F %T %Z')" "$*" >> "$LOG_FILE"
}

pid_alive() {
  local p=${1:-} state
  [[ $p =~ ^[0-9]+$ ]] || return 1
  state=$(awk '{print $3}' /proc/$p/stat 2>/dev/null || true)
  [ -n "$state" ] || return 1
  [ "$state" = Z ] && return 1
  kill -0 "$p" 2>/dev/null
}

read_pid() {
  local p
  [ -f "$PID_FILE" ] || return 1
  p=$(tr -d '[:space:]' < "$PID_FILE" 2>/dev/null)
  [[ $p =~ ^[0-9]+$ ]] || return 1
  printf '%s\n' "$p"
}

process_matches() {
  local p=$1 cmd
  [ -r "/proc/$p/cmdline" ] || return 1
  cmd=$(tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null)
  [[ $cmd == *orchestrator.py* && $cmd == *serve* ]]
}

find_pid() {
  local p d
  p=$(read_pid 2>/dev/null || true)
  if [ -n "$p" ] && pid_alive "$p" && process_matches "$p"; then
    printf '%s\n' "$p"
    return 0
  fi
  for d in /proc/[0-9]*; do
    p=${d#/proc/}
    [ "$p" = "$$" ] && continue
    if pid_alive "$p" && process_matches "$p"; then
      printf '%s\n' "$p"
      return 0
    fi
  done
  return 1
}

start_service() {
  local p
  if find_pid >/dev/null 2>&1; then
    printf 'orchestrator already running pid=%s\n' "$(find_pid)"
    return 0
  fi
  exec 9>"$LOCK_FILE"
  flock -n 9 || { printf 'orchestrator lock active\n'; return 1; }
  cd "$ROOT" || return 1
  setsid nohup "$PYTHON" orchestrator.py serve >> "$LOG_FILE" 2>&1 < /dev/null &
  p=$!
  printf '%s\n' "$p" > "$PID_FILE"
  log "orchestrator started pid=$p"
  printf 'orchestrator started pid=%s\n' "$p"
}

stop_service() {
  local p i
  p=$(find_pid 2>/dev/null || true)
  if [ -n "$p" ]; then
    kill -TERM "$p" 2>/dev/null || true
    for i in 1 2 3 4 5 6 7 8 9 10; do
      pid_alive "$p" || break
      sleep 1
    done
    if pid_alive "$p"; then
      kill -KILL "$p" 2>/dev/null || true
    fi
    log "orchestrator stopped pid=$p"
    printf 'orchestrator stopped pid=%s\n' "$p"
  else
    printf 'orchestrator not running\n'
  fi
  rm -f "$PID_FILE"
}

status_service() {
  local p
  p=$(find_pid 2>/dev/null || true)
  if [ -n "$p" ]; then
    printf 'orchestrator: RUNNING pid=%s\n' "$p"
  else
    printf 'orchestrator: STOPPED\n'
  fi
  if [ -f "$ORCH_DIR/EMERGENCY_STOP" ]; then
    printf 'emergency:    ACTIVE\n'
  else
    printf 'emergency:    inactive\n'
  fi
  printf 'log:          %s\n' "$LOG_FILE"
}

case "${1:-status}" in
  start) start_service ;;
  stop) stop_service ;;
  restart) stop_service; sleep 1; start_service ;;
  status) status_service ;;
  *) printf 'usage: %s {start|stop|restart|status}\n' "$0"; exit 2 ;;
esac
