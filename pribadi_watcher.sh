#!/usr/bin/env bash
BASE="/home/ubuntu/OLYPHANTS"
LOG="$BASE/pribadi_watcher.log"
PIDFILE="$BASE/.run/pribadi_watcher.pid"
SRC="/sdcard"
FOTO="$SRC/pribadi/Foto"
VIDEO="$SRC/pribadi/Video"
INTERVAL=30
MINAGE=20

stamp() { date "+%Y-%m-%d %H:%M:%S"; }
log() { echo "[$(stamp)] $*" >> "$LOG"; }

classify() {
  local ext
  ext="$(echo "${1##*.}" | tr "[:upper:]" "[:lower:]")"
  case "$ext" in
    jpg|jpeg|png|gif|webp|bmp|heic|heif|avif|tiff) echo "$FOTO" ;;
    mp4|mkv|mov|avi|webm|3gp|m4v|ts|mts|m2ts) echo "$VIDEO" ;;
    *) echo "" ;;
  esac
}

collect_one() {
  local f="$1" destdir flat dest rel
  case "$(basename "$f")" in .* ) return 0 ;; esac
  destdir="$(classify "$f")"
  [ -n "$destdir" ] || return 0
  rel="${f#$SRC/}"
  flat="${rel//\//__}"
  dest="$destdir/$flat"
  if [ -e "$dest" ]; then
    local s1 s2
    s1=$(stat -c %s -- "$f" 2>/dev/null)
    s2=$(stat -c %s -- "$dest" 2>/dev/null)
    if [ "$s1" = "$s2" ]; then
      rm -f -- "$f"
      log "DUPLIKAT dibersihkan (sudah ada persis sama di pribadi): $rel"
    else
      log "LEWATI (nama bentrok, ukuran beda): $rel"
    fi
    return 0
  fi
  if mv -- "$f" "$dest" 2>>"$LOG"; then
    log "PINDAH: $rel -> $destdir/$flat"
  else
    log "GAGAL: $rel"
  fi
}

scan_dir() {
  local d="$1" depth="$2" now f mt sz
  [ -d "$d" ] || return 0
  now=$(date +%s)
  while IFS= read -r -d "" f; do
    mt=$(stat -c %Y -- "$f" 2>/dev/null) || continue
    [ $((now - mt)) -ge "$MINAGE" ] || continue
    sz=$(stat -c %s -- "$f" 2>/dev/null) || continue
    [ "$sz" -gt 0 ] || continue
    collect_one "$f"
  done < <(find "$d" -maxdepth "$depth" -type f -print0 2>/dev/null)
}

scan() {
  scan_dir "$SRC/DCIM/Camera" 1
  scan_dir "$SRC/DCIM/Screenshots" 1
  scan_dir "$SRC/DCIM/ScreenRecorder" 1
  scan_dir "$SRC/Pictures" 1
  scan_dir "$SRC/Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Images" 2
  scan_dir "$SRC/Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Video" 2
}

mkdir -p "$FOTO" "$VIDEO" "$(dirname "$PIDFILE")"

if [ "${1:-}" = "once" ]; then
  scan
  log "Pass sekali selesai"
  exit 0
fi

if [ -f "$PIDFILE" ]; then
  old=$(cat "$PIDFILE" 2>/dev/null)
  if [ -n "$old" ] && kill -0 "$old" 2>/dev/null; then
    echo "watcher sudah jalan (PID $old)"
    exit 0
  fi
fi
echo $$ > "$PIDFILE"
log "watcher mulai (PID $$)"
while true; do
  scan
  sleep "$INTERVAL"
done
