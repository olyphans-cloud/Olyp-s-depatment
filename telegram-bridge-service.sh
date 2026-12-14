#!/usr/bin/env bash
set -u

BASE=/home/ubuntu/OLYPHANTS/.telegram_reporter
RUN="$BASE/run"
PID_FILE="$RUN/bridge.pid"
LOCK_FILE="$RUN/bridge.lock"
SERVICE_LOG="$BASE/bridge_service.log"
PYTHON=/usr/bin/python3
REPORTER="$BASE/reporter.py"
OPENCODE_BIN=/home/ubuntu/.opencode/bin/opencode
TOKEN_CFG="$BASE/config.json"

mkdir -p "$RUN"

export PATH="/home/ubuntu/.opencode/bin:$PATH"

log() {
  printf '%s %s\n' "$(date '+%F %T %Z')" "$*" >> "$SERVICE_LOG"
}

pid_alive() {
  local p=${1:-} state
  [[ $p =~ ^[0-9]+$ ]] || return 1
  state=$(awk '{print $3}' /proc/$p/stat 2>/dev/null || true)
  [ -n "$state" ] || return 1
  [ "$state" != Z ] || return 1
  kill -0 "$p" 2>/dev/null
}

same_root() {
  local p=${1:-}
  [ -r "/proc/$p/root" ] || return 1
  [ "$(readlink /proc/$p/root 2>/dev/null)" = "$(readlink /proc/self/root 2>/dev/null)" ]
}

read_pid() {
  local p
  [ -f "$PID_FILE" ] || return 1
  p=$(tr -d '[:space:]' < "$PID_FILE" 2>/dev/null)
  [[ $p =~ ^[0-9]+$ ]] || return 1
  printf '%s\n' "$p"
}

is_our_listener() {
  local p=$1 cmd
  [ -r "/proc/$p/cmdline" ] || return 1
  cmd=$(tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null)
  [[ $cmd == *reporter.py*listen* ]] || return 1
  same_root "$p"
}

pollers_excluding() {
  local exclude=${1:-0}
  EXCLUDE_PID=$exclude TOKEN_CFG=$TOKEN_CFG "$PYTHON" - <<'PY'
import os
exclude=int(os.environ.get('EXCLUDE_PID','0'))
token=''
try:
    import json
    token=str(json.load(open(os.environ['TOKEN_CFG'])).get('token') or '')
except Exception:
    token=''
found=[]
for d in os.listdir('/proc'):
    if not d.isdigit() or int(d)==exclude: continue
    p='/proc/'+d
    try:
        cmd=open(p+'/cmdline','rb').read().replace(b'\0',b' ').decode(errors='replace')
        env=open(p+'/environ','rb').read().replace(b'\0',b'\n').decode(errors='replace')
    except Exception:
        continue
    if ('reporter.py' in cmd and 'listen' in cmd) or (token and (token in cmd or token in env)):
        found.append(d)
print(' '.join(found))
PY
}

cmd_start() {
  local p others
  exec 9>"$LOCK_FILE"
  flock -n 9 || { printf 'start already in progress\n'; return 0; }
  p=$(read_pid 2>/dev/null || true)
  if [ -n "$p" ] && pid_alive "$p" && is_our_listener "$p"; then
    printf 'telegram listener already running pid=%s\n' "$p"
    return 0
  fi
  others=$(pollers_excluding "$p")
  if [ -n "$others" ]; then
    printf 'refusing start: other poller with same token detected pid=%s\n' "$others"
    log "start refused: other poller pids=$others"
    return 1
  fi
  setsid env OLYPHANTS_OPENCODE_BIN=$OPENCODE_BIN "$PYTHON" "$REPORTER" listen >> "$SERVICE_LOG" 2>&1 < /dev/null &
  p=$!
  printf '%s\n' "$p" > "$PID_FILE"
  log "listener started pid=$p"
  printf 'listener started pid=%s\n' "$p"
}

cmd_stop() {
  local p i others
  p=$(read_pid 2>/dev/null || true)
  if [ -n "$p" ] && pid_alive "$p" && is_our_listener "$p"; then
    kill -TERM "$p" 2>/dev/null || true
    for i in 1 2 3 4 5 6 7 8 9 10; do
      pid_alive "$p" || break
      sleep 1
    done
    if pid_alive "$p"; then kill -KILL "$p" 2>/dev/null || true; fi
    log "listener stopped pid=$p"
  fi
  rm -f "$PID_FILE"
  others=$(pollers_excluding 0)
  if [ -n "$others" ]; then
    printf 'warning: other poller still present pid=%s\n' "$others"
  else
    printf 'listener stopped\n'
  fi
}

cmd_status() {
  local p others
  p=$(read_pid 2>/dev/null || true)
  others=$(pollers_excluding "$p")
  if [ -n "$p" ] && pid_alive "$p" && is_our_listener "$p"; then
    printf 'listener: RUNNING pid=%s\n' "$p"
  else
    printf 'listener: STOPPED\n'
  fi
  printf 'other_pollers: %s\n' "${others:-none}"
  printf 'service_log: %s\n' "$SERVICE_LOG"
}

cmd_pollers() {
  pollers_excluding 0
}

case "${1:-status}" in
  start) cmd_start ;;
  stop) cmd_stop ;;
  restart) cmd_stop; sleep 2; cmd_start ;;
  status) cmd_status ;;
  pollers) cmd_pollers ;;
  *) printf 'usage: %s {start|stop|restart|status|pollers}\n' "$0"; exit 2 ;;
esac
