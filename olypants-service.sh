#!/usr/bin/env bash
set -u

ROOT=/home/ubuntu/OLYPHANTS
RUN="$ROOT/.run"
SERVICE_LOG="$ROOT/service.log"
SERVER_LOG="$ROOT/server.log"
TUNNEL_LOG="$ROOT/tunnel.log"
URL_FILE="$ROOT/tunnel_url.txt"
SERVER_PID="$RUN/server.pid"
TUNNEL_PID="$RUN/tunnel.pid"
SERVICE_PID="$RUN/service.pid"
SERVICE_LOCK="$RUN/service.lock"
TOKEN_FILE="$RUN/tunnel_token"
HOST_FILE="$RUN/tunnel_hostname"
FP_FILE="$RUN/tunnel_fingerprint"
FAIL_FILE="$RUN/named_fail"
START_FILE="$RUN/tunnel_started"
TUNNEL_PERSIST_FILE="$RUN/tunnel_persist"
TUNNEL_DISABLE_FILE="$RUN/tunnel_disabled"
ENV_FILE=${OLYPHANTS_TUNNEL_ENV_FILE:-$ROOT/.env.tunnel}
CLOUDFLARED=/data/data/com.termux/files/usr/bin/cloudflared
PYTHON=$(command -v python3)
ORIGIN=https://127.0.0.1:8443
INTERVAL=${OLYPHANTS_CHECK_INTERVAL:-10}
NAMED_TOKEN=""
TUNNEL_ARGS=()
TUNNEL_MODE="quick"
TUNNEL_CFG=""
STOPPING=0

mkdir -p "$RUN"

log() {
  printf '%s %s\n' "$(date '+%F %T %Z')" "$*" >> "$SERVICE_LOG"
}

rotate() {
  local f=$1 sz
  [ -f "$f" ] || return 0
  sz=$(stat -c %s "$f" 2>/dev/null || echo 0)
  if [ "$sz" -gt 2097152 ]; then mv -f "$f" "$f.1"; fi
}

pid_alive() {
  local p=${1:-} state
  [[ $p =~ ^[0-9]+$ ]] || return 1
  state=$(awk '{print $3}' /proc/$p/stat 2>/dev/null || true)
  [ -n "$state" ] || return 1
  if [ "$state" = Z ]; then
    wait "$p" 2>/dev/null || true
    return 1
  fi
  kill -0 "$p" 2>/dev/null
}

same_root() {
  local p=${1:-}
  [ -r "/proc/$p/root" ] || return 1
  [ "$(readlink /proc/$p/root 2>/dev/null)" = "$(readlink /proc/self/root 2>/dev/null)" ]
}

read_pid() {
  local f=$1 p
  [ -f "$f" ] || return 1
  p=$(tr -d '[:space:]' < "$f" 2>/dev/null)
  [[ $p =~ ^[0-9]+$ ]] || return 1
  printf '%s\n' "$p"
}

process_matches() {
  local p=$1 kind=$2 cmd
  [ -r "/proc/$p/cmdline" ] || return 1
  cmd=$(tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null)
  case "$kind" in
    server)
      [[ $cmd == *server.py* ]] || return 1
      ;;
    tunnel)
      [[ $cmd == *cloudflared* ]] || return 1
      ;;
    supervisor)
      [[ $cmd == *olypants-service.sh* && $cmd == *supervisor* ]] || return 1
      ;;
    *) return 1 ;;
  esac
  same_root "$p"
}

find_pid() {
  local kind=$1 f=$2 p d
  p=$(read_pid "$f" 2>/dev/null || true)
  if [ -n "$p" ] && pid_alive "$p" && process_matches "$p" "$kind"; then
    printf '%s\n' "$p"
    return 0
  fi
  for d in /proc/[0-9]*; do
    p=${d#/proc/}
    [ "$p" = "$$" ] && continue
    if pid_alive "$p" && process_matches "$p" "$kind"; then
      printf '%s\n' "$p"
      return 0
    fi
  done
  return 1
}

load_tunnel_env() {
  NAMED_TOKEN=""
  unset OLYPHANTS_TUNNEL_TOKEN
  [ -f "$ENV_FILE" ] || return 0
  local mode line key val
  mode=$(stat -c %a "$ENV_FILE" 2>/dev/null || echo 000)
  if (( (8#$mode & 077) != 0 )); then
    log "env file rejected: permissions $mode"
    return 1
  fi
  while IFS= read -r line || [ -n "$line" ]; do
    line=${line%$'\r'}
    case "$line" in ''|'#'*) continue ;; esac
    [[ $line == *=* ]] || continue
    key=${line%%=*}
    val=${line#*=}
    key=$(printf '%s' "$key" | tr -d '[:space:]')
    case "$key" in
      OLYPHANTS_TUNNEL_TOKEN|OLYPHANTS_TUNNEL_HOSTNAME|OLYPHANTS_TUNNEL_CONFIG)
        val=${val#\"}
        val=${val%\"}
        val=${val#\'}
        val=${val%\'}
        export "$key=$val"
        ;;
    esac
  done < "$ENV_FILE"
  if [ -n "${OLYPHANTS_TUNNEL_TOKEN:-}" ]; then
    NAMED_TOKEN=$OLYPHANTS_TUNNEL_TOKEN
    unset OLYPHANTS_TUNNEL_TOKEN
  fi
}

config_fingerprint() {
  local src=""
  [ -n "$NAMED_TOKEN" ] && src+="token:$NAMED_TOKEN"
  [ -n "${OLYPHANTS_TUNNEL_CONFIG:-}" ] && src+="config:${OLYPHANTS_TUNNEL_CONFIG}"
  [ -f "$ROOT/tunnel/token.txt" ] && src+="filetoken:$(stat -c %Y "$ROOT/tunnel/token.txt")"
  [ -f "$ROOT/tunnel/config.yml" ] && src+="fileconfig:$(stat -c %Y "$ROOT/tunnel/config.yml")"
  printf '%s' "$src" | sha256sum | awk '{print $1}'
}

sync_config_fingerprint() {
  local fp
  fp=$(config_fingerprint)
  if [ "$(cat "$FP_FILE" 2>/dev/null)" != "$fp" ]; then
    printf '%s' "$fp" > "$FP_FILE"
    rm -f "$FAIL_FILE"
    log "tunnel configuration changed"
  fi
}

named_failures() {
  local n
  n=$(cat "$FAIL_FILE" 2>/dev/null || echo 0)
  [[ $n =~ ^[0-9]+$ ]] || n=0
  printf '%s\n' "$n"
}

select_tunnel_mode() {
  local n
  n=$(named_failures)
  if [ "$n" -ge 3 ]; then printf 'quick\n'; return; fi
  if [ -n "$NAMED_TOKEN" ] || [ -f "$ROOT/tunnel/token.txt" ]; then printf 'token\n'; return; fi
  if [ -n "${OLYPHANTS_TUNNEL_CONFIG:-}" ] && [ -f "${OLYPHANTS_TUNNEL_CONFIG}" ] && grep -q '^tunnel:' "${OLYPHANTS_TUNNEL_CONFIG}" 2>/dev/null; then printf 'named\n'; return; fi
  if [ -f "$ROOT/tunnel/config.yml" ] && grep -q '^tunnel:' "$ROOT/tunnel/config.yml" 2>/dev/null; then printf 'named\n'; return; fi
  printf 'quick\n'
}

resolve_tunnel_args() {
  local token_path cfg hline
  TUNNEL_ARGS=()
  TUNNEL_CFG=""
  case "$TUNNEL_MODE" in
    token)
      if [ -n "$NAMED_TOKEN" ]; then
        umask 077
        printf '%s' "$NAMED_TOKEN" > "$TOKEN_FILE"
        chmod 600 "$TOKEN_FILE" 2>/dev/null || true
        token_path=$TOKEN_FILE
      else
        token_path="$ROOT/tunnel/token.txt"
      fi
      TUNNEL_ARGS=(tunnel run --token-file "$token_path")
      ;;
    named)
      if [ -n "${OLYPHANTS_TUNNEL_CONFIG:-}" ]; then TUNNEL_CFG=${OLYPHANTS_TUNNEL_CONFIG}; else TUNNEL_CFG="$ROOT/tunnel/config.yml"; fi
      TUNNEL_ARGS=(tunnel --config "$TUNNEL_CFG")
      ;;
    *)
      TUNNEL_MODE=quick
      TUNNEL_ARGS=(tunnel --url "$ORIGIN" --no-tls-verify)
      ;;
  esac
  TUNNEL_ARGS+=(--no-autoupdate)
  hline=""
  if [ -n "${OLYPHANTS_TUNNEL_HOSTNAME:-}" ]; then
    hline="hostname: ${OLYPHANTS_TUNNEL_HOSTNAME}"
  elif [ "$TUNNEL_MODE" != quick ] && [ -n "$TUNNEL_CFG" ] && [ -f "$TUNNEL_CFG" ]; then
    hline=$(grep -m1 -E '^[[:space:]]*hostname[[:space:]]*:' "$TUNNEL_CFG" 2>/dev/null || true)
  fi
  if [ -n "$hline" ]; then
    local host
    host=${hline#*:}
    host=$(printf '%s' "$host" | tr -d '[:space:]')
    if [ -n "$host" ]; then printf '%s\n' "$host" > "$HOST_FILE"; else rm -f "$HOST_FILE"; fi
  else
    rm -f "$HOST_FILE"
  fi
}

server_health() {
  local code
  code=$(curl -ks -o /dev/null -w '%{http_code}' --max-time 5 "$ORIGIN/" 2>/dev/null || true)
  [ "$code" = 200 ] || [ "$code" = 302 ]
}

stop_pid() {
  local p=$1 name=$2 i
  if pid_alive "$p" && process_matches "$p" "$name"; then
    kill -TERM "$p" 2>/dev/null || true
    for i in 1 2 3 4 5 6 7 8 9 10; do
      pid_alive "$p" || break
      sleep 1
    done
    if pid_alive "$p"; then
      kill -KILL "$p" 2>/dev/null || true
    fi
    log "stopped $name pid=$p"
  fi
}

start_server() {
  cd "$ROOT" || return 1
  setsid env OLYPHANTS_DASHBOARD=1 OLYPHANTS_WP_RUN_TIMEOUT=7200 "$PYTHON" server.py >> "$SERVER_LOG" 2>&1 < /dev/null 9>&- &
  local p=$!
  printf '%s\n' "$p" > "$SERVER_PID"
  log "server started pid=$p"
}

start_tunnel() {
  cd "$ROOT" || return 1
  local p
  rm -f "$URL_FILE"
  TUNNEL_MODE=$(select_tunnel_mode)
  resolve_tunnel_args
  printf '%s\n' "$TUNNEL_MODE" > "$RUN/tunnel_mode"
  setsid env OLYPHANTS_TUNNEL=1 "$CLOUDFLARED" "${TUNNEL_ARGS[@]}" >> "$TUNNEL_LOG" 2>&1 < /dev/null 9>&- &
  p=$!
  printf '%s\n' "$p" > "$TUNNEL_PID"
  printf '%s\n' "$(date +%s)" > "$START_FILE"
  log "tunnel started pid=$p mode=$TUNNEL_MODE"
}

refresh_url() {
  local mode u host
  mode=$(cat "$RUN/tunnel_mode" 2>/dev/null || echo quick)
  if [ "$mode" = quick ]; then
    u=$(grep -aoE 'https://[a-z0-9-]+\.trycloudflare\.com' "$TUNNEL_LOG" 2>/dev/null | tail -1 || true)
  else
    host=$(cat "$HOST_FILE" 2>/dev/null || true)
    if [ -n "$host" ]; then u="https://$host"; else u="pending"; fi
  fi
  if [ -n "$u" ]; then
    printf '%s\n' "$u" > "$URL_FILE"
  else
    rm -f "$URL_FILE"
  fi
}

ensure_server() {
  local p
  p=$(find_pid server "$SERVER_PID" 2>/dev/null || true)
  if [ -n "$p" ]; then
    printf '%s\n' "$p" > "$SERVER_PID"
    if ! server_health; then
      log "server unhealthy pid=$p restarting"
      stop_pid "$p" server
      rm -f "$SERVER_PID"
      start_server
    fi
  else
    start_server
  fi
}

ensure_tunnel() {
  local p current n now started
  current=$(cat "$RUN/tunnel_mode" 2>/dev/null || echo unknown)
  p=$(find_pid tunnel "$TUNNEL_PID" 2>/dev/null || true)
  if [ -f "$TUNNEL_DISABLE_FILE" ]; then
    [ -n "$p" ] && stop_pid "$p" tunnel
    rm -f "$TUNNEL_PID" "$URL_FILE"
    return 0
  fi
  if [ -n "$p" ]; then
    printf '%s\n' "$p" > "$TUNNEL_PID"
    if [ "$current" != quick ]; then
      now=$(date +%s)
      started=$(cat "$START_FILE" 2>/dev/null || printf '%s' "$now")
      if [ $((now - started)) -ge 120 ]; then rm -f "$FAIL_FILE"; fi
    fi
  else
    if [ "$current" != quick ] && [ "$current" != unknown ]; then
      n=$(($(named_failures) + 1))
      printf '%s\n' "$n" > "$FAIL_FILE"
      log "named tunnel exited pid=$p failures=$n"
      if [ "$n" -ge 3 ]; then log "falling back to quick tunnel"; fi
    fi
    start_tunnel
  fi
  refresh_url
}

stop_children() {
  local p
  p=$(read_pid "$TUNNEL_PID" 2>/dev/null || true)
  if [ -f "$TUNNEL_PERSIST_FILE" ] && [ ! -f "$TUNNEL_DISABLE_FILE" ] && [ -n "$p" ] && pid_alive "$p" && process_matches "$p" tunnel; then
    log "tunnel preserved pid=$p"
  else
    [ -n "$p" ] && stop_pid "$p" tunnel
    rm -f "$TUNNEL_PID"
  fi
  p=$(read_pid "$SERVER_PID" 2>/dev/null || true)
  [ -n "$p" ] && stop_pid "$p" server
  rm -f "$SERVER_PID" "$URL_FILE" "$TOKEN_FILE" "$HOST_FILE" "$START_FILE"
}

supervisor() {
  exec 9>"$SERVICE_LOCK"
  flock -n 9 || { log "supervisor already running"; exit 0; }
  printf '%s\n' "$$" > "$SERVICE_PID"
  trap 'STOPPING=1; stop_children; rm -f "$SERVICE_PID"; log "supervisor stopped"; exit 0' TERM INT
  rotate "$SERVICE_LOG"
  rotate "$SERVER_LOG"
  rotate "$TUNNEL_LOG"
  load_tunnel_env || true
  sync_config_fingerprint
  log "supervisor started pid=$$"
  while [ "$STOPPING" -eq 0 ]; do
    sync_config_fingerprint
    ensure_server
    ensure_tunnel
    sleep "$INTERVAL"
  done
}

cmd_start() {
  local p
  p=$(find_pid supervisor "$SERVICE_PID" 2>/dev/null || true)
  if [ -n "$p" ]; then
    printf 'supervisor already running pid=%s\n' "$p"
    return 0
  fi
  setsid nohup bash "$0" supervisor >> "$SERVICE_LOG" 2>&1 < /dev/null &
  p=$!
  printf '%s\n' "$p" > "$SERVICE_PID"
  printf 'supervisor started pid=%s\n' "$p"
}

cmd_stop() {
  local p i
  p=$(find_pid supervisor "$SERVICE_PID" 2>/dev/null || true)
  if [ -n "$p" ]; then
    kill -TERM "$p" 2>/dev/null || true
    for i in 1 2 3 4 5 6 7 8 9 10; do
      pid_alive "$p" || break
      sleep 1
    done
    if pid_alive "$p"; then kill -KILL "$p" 2>/dev/null || true; fi
  fi
  stop_children
  rm -f "$SERVICE_PID"
  printf 'services stopped\n'
}

cmd_status() {
  local sp tp pp url mode hs
  sp=$(find_pid supervisor "$SERVICE_PID" 2>/dev/null || true)
  pp=$(find_pid server "$SERVER_PID" 2>/dev/null || true)
  tp=$(find_pid tunnel "$TUNNEL_PID" 2>/dev/null || true)
  mode=$(cat "$RUN/tunnel_mode" 2>/dev/null || echo unknown)
  url=$(cat "$URL_FILE" 2>/dev/null || echo none)
  if server_health; then hs=OK; else hs=FAIL; fi
  if [ -n "$sp" ]; then printf 'supervisor: RUNNING pid=%s\n' "$sp"; else printf 'supervisor: STOPPED\n'; fi
  if [ -n "$pp" ]; then printf 'server:     RUNNING pid=%s health=%s\n' "$pp" "$hs"; else printf 'server:     STOPPED health=%s\n' "$hs"; fi
  if [ -n "$tp" ]; then printf 'tunnel:     RUNNING pid=%s mode=%s\n' "$tp" "$mode"; else printf 'tunnel:     STOPPED mode=%s\n' "$mode"; fi
  printf 'url:        %s\n' "$url"
  printf 'logs:       %s %s %s\n' "$SERVICE_LOG" "$SERVER_LOG" "$TUNNEL_LOG"
}

cmd_config_check() {
  local mode token_source host
  if ! load_tunnel_env; then
    printf 'env_file: REJECTED (permissions)\n'
    return 1
  fi
  sync_config_fingerprint
  mode=$(select_tunnel_mode)
  if [ -n "$NAMED_TOKEN" ]; then token_source=env
  elif [ -f "$ROOT/tunnel/token.txt" ]; then token_source=file
  else token_source=none
  fi
  host=${OLYPHANTS_TUNNEL_HOSTNAME:-not-set}
  printf 'env_file:      %s (%s)\n' "$ENV_FILE" "$([ -f "$ENV_FILE" ] && echo present || echo absent)"
  printf 'token_source:  %s\n' "$token_source"
  printf 'hostname:      %s\n' "$host"
  printf 'desired_mode:  %s\n' "$mode"
  printf 'current_mode:  %s\n' "$(cat "$RUN/tunnel_mode" 2>/dev/null || echo unknown)"
  printf 'named_failures:%s\n' "$(named_failures)"
}

case "${1:-status}" in
  start) cmd_start ;;
  stop) cmd_stop ;;
  restart) cmd_stop; sleep 2; cmd_start ;;
  status) cmd_status ;;
  config-check) cmd_config_check ;;
  supervisor) supervisor ;;
  *) printf 'usage: %s {start|stop|restart|status|config-check|supervisor}\n' "$0"; exit 2 ;;
esac
