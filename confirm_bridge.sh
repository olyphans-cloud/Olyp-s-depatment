#!/usr/bin/env bash
# Jembatan konfirmasi Owner <-> terminal OlypHANTS (dashboard).
# ask <id> <pertanyaan> <opsi...>  : tulis permintaan pending (tampil di terminal OlypHANTS)
# wait <id> [timeout_detik]        : tunggu jawaban; exit 0 = stdout opsi terpilih, 1 = timeout, 2 = batal/kedaluwarsa
# cancel <id>                      : batalkan permintaan pending
# status                           : tampilkan state terakhir
DIR="${CONFIRM_DIR:-/home/ubuntu/OLYPHANTS/.confirm}"
FILE="$DIR/bridge.json"
CMD="${1:-}"
mkdir -p "$DIR"

case "$CMD" in
ask)
  ID="${2:-}"; Q="${3:-}"; shift 3 || true
  TIMEOUT="${CONFIRM_TIMEOUT:-600}"
  python3 - "$FILE" "$ID" "$Q" "$TIMEOUT" "$@" <<'PY'
import json, os, sys, time
path, cid, question, timeout_s = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
options = sys.argv[5:]
if not cid or not question or not options:
    print("butuh: ask <id> <pertanyaan> <opsi1> [opsi2...]", file=sys.stderr); sys.exit(64)
now = time.time()
state = {
    "id": cid,
    "question": question,
    "options": options,
    "status": "pending",
    "created_epoch": now,
    "expires_epoch": now + timeout_s,
    "choice": None,
    "choice_index": None,
    "answered_by": None,
    "answered_at": None,
}
tmp = path + ".tmp.%d" % os.getpid()
with open(tmp, "w", encoding="utf-8") as f:
    json.dump(state, f, ensure_ascii=False, indent=2)
os.replace(tmp, path)
print("pending:", cid)
PY
  ;;
wait)
  ID="${2:-}"; TIMEOUT="${3:-600}"
  python3 - "$FILE" "$ID" "$TIMEOUT" <<'PY'
import json, sys, time
path, cid, timeout_s = sys.argv[1], sys.argv[2], float(sys.argv[3])
deadline = time.time() + timeout_s
while True:
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
    except Exception:
        state = {}
    if state.get("id") == cid:
        status = state.get("status")
        if status == "answered":
            print(state.get("choice") or "")
            sys.exit(0)
        if status in ("cancelled", "expired"):
            sys.exit(2)
        exp = state.get("expires_epoch") or 0
        if exp and time.time() > float(exp):
            sys.exit(2)
    elif state.get("id"):
        sys.exit(2)
    if time.time() >= deadline:
        sys.exit(1)
    time.sleep(1)
PY
  ;;
cancel)
  ID="${2:-}"
  python3 - "$FILE" "$ID" <<'PY'
import json, os, sys
path, cid = sys.argv[1], sys.argv[2]
try:
    with open(path, encoding="utf-8") as f:
        state = json.load(f)
except Exception:
    print("tidak ada state"); sys.exit(0)
if state.get("id") == cid and state.get("status") == "pending":
    state["status"] = "cancelled"
    tmp = path + ".tmp.%d" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    print("cancelled:", cid)
else:
    print("tidak ada pending dengan id itu")
PY
  ;;
status)
  if [ -f "$FILE" ]; then cat "$FILE"; else echo "none"; fi
  ;;
*)
  echo "pakai: ask|wait|cancel|status" >&2
  exit 64
  ;;
esac
