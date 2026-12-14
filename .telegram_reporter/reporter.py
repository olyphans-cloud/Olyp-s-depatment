#!/usr/bin/env python3
import sys, os, json, getpass, urllib.request, subprocess, time, threading, uuid, re
from datetime import datetime, timedelta, timezone
from pathlib import Path

OPENCODE_BIN = os.environ.get("OLYPHANTS_OPENCODE_BIN", "/home/ubuntu/.opencode/bin/opencode")
BASE = Path(__file__).resolve().parent
PROJECT_ROOT = BASE.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
try:
    import orchestrator as orch
except Exception:
    orch = None
try:
    import server as oly_server
except Exception:
    oly_server = None
try:
    import och_wp
except Exception:
    och_wp = None
try:
    import emergency_control
except Exception:
    emergency_control = None
CONFIG = BASE / "config.json"
STATE = BASE / "state.json"
INBOX = BASE / "inbox.log"
LOG = BASE / "bridge.log"
AUDIT = BASE / "integration_audit.jsonl"
ALLOWED_CHAT_ID = "1553209262"

WIB = timezone(timedelta(hours=7))
READ_ONLY_TELEGRAM_METHODS = frozenset(("getUpdates", "getMe"))
CLEAR_COMMANDS = ("/clear", "/clear_emergency", "clear", "clear_emergency")
HALT_COMMANDS = ("/halt", "/stop", "/emergency", "emergency stop")

_state_lock = threading.RLock()
_worker_thread = None
_stop_event = threading.Event()
_current_proc = None
_bot_token = None
_bot_chat = None


def log(msg):
    try:
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        with LOG.open("a", encoding="utf-8") as f:
            f.write(f"[{ts}] {msg}\n")
    except Exception:
        pass


def api(token, method, data=None, timeout=60):
    if method not in READ_ONLY_TELEGRAM_METHODS:
        raise RuntimeError("OUTBOUND_TELEGRAM_DISABLED: " + str(method))
    url = f"https://api.telegram.org/bot{token}/{method}"
    body = json.dumps(data or {}).encode()
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        result = json.loads(r.read())
    if not result.get("ok"):
        raise RuntimeError(result)
    return result["result"]


def setup():
    token = getpass.getpass("Masukkan Bot Token (tidak akan ditampilkan): ").strip()
    updates = api(token, "getUpdates")
    chats = {}
    for item in updates:
        msg = item.get("message") or item.get("edited_message") or {}
        chat = msg.get("chat")
        if chat:
            chats[str(chat["id"])] = chat.get("first_name", chat.get("title", "Chat"))

    if chats:
        print("\nChat yang ditemukan:")
        for cid, name in chats.items():
            print(f"Chat ID: {cid} | Nama: {name}")
    else:
        print("\nBelum ada pesan masuk.")
        print("Buka Telegram, tekan START pada bot, kirim pesan, lalu ulangi setup.")

    chat_id = input("\nMasukkan Chat ID tujuan (kosong jika belum ada): ").strip()
    config = {"token": token, "chat_id": chat_id}
    CONFIG.write_text(json.dumps(config))
    CONFIG.chmod(0o600)
    print("Konfigurasi disimpan dengan izin privat.")


def load():
    if not CONFIG.exists():
        raise SystemExit("Jalankan setup terlebih dahulu.")
    return json.loads(CONFIG.read_text())


def _default_state():
    return {
        "offset": None,
        "session_id": None,
        "model": None,
        "queue": [],
        "seen_message_ids": [],
        "orchestrator_armed": False,
    }


def load_state():
    if STATE.exists():
        try:
            st = json.loads(STATE.read_text())
            if not isinstance(st, dict):
                st = {}
        except Exception:
            st = {}
    else:
        st = {}
    base = _default_state()
    for k, v in base.items():
        st.setdefault(k, v)
    if not isinstance(st.get("queue"), list):
        st["queue"] = []
    if not isinstance(st.get("seen_message_ids"), list):
        st["seen_message_ids"] = []
    return st


def recover_interrupted(state):
    changed = False
    for item in state.get("queue") or []:
        if item.get("status") == "DIPROSES":
            item["status"] = "MENUNGGU"
            item["note"] = "dipulihkan setelah restart listener"
            changed = True
    return state, changed


def save_state(state):
    tmp = STATE.with_suffix(".tmp")
    data = json.dumps(state, ensure_ascii=False)
    tmp.write_text(data)
    try:
        tmp.chmod(0o600)
    except Exception:
        pass
    os.replace(tmp, STATE)


def persist_offset(offset):
    with _state_lock:
        state = load_state()
        state["offset"] = offset
        save_state(state)


def append_inbox(entry):
    try:
        with INBOX.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        try:
            INBOX.chmod(0o600)
        except Exception:
            pass
    except Exception as e:
        log(f"inbox write error: {e}")


def reporter_project_id():
    explicit = str(os.environ.get("OLYPHANTS_REPORTER_PROJECT_ID") or "")
    if oly_server.safe_project_id(explicit):
        return explicit
    if oly_server is None:
        raise RuntimeError("server tidak tersedia untuk memilih Workspace")
    uid = os.environ.get("OLYPHANTS_ORCH_USER_ID", "user_001")
    items = [
        item
        for item in oly_server.read_workspace(uid).get("items", [])
        if isinstance(item, dict) and oly_server.safe_project_id(item.get("id"))
    ]
    if not items:
        raise RuntimeError("Workspace Telegram belum tersedia")
    return str(items[0]["id"])


def _emergency_active():
    if emergency_control is not None:
        try:
            return bool(emergency_control.is_active())
        except Exception:
            pass
    try:
        orch_dir = Path(os.environ.get("OLYPHANTS_ORCH_DIR", str(PROJECT_ROOT / ".orchestrator")))
        return (orch_dir / "EMERGENCY_STOP").exists()
    except Exception:
        return False


def run_opencode(prompt, session_id=None, model=None):
    global _current_proc
    if oly_server is None:
        raise RuntimeError("server tidak tersedia untuk eksekusi sandbox")
    uid = os.environ.get("OLYPHANTS_ORCH_USER_ID", "user_001")
    project_id = reporter_project_id()
    item, _ = oly_server.resolve_project(uid, project_id)
    if not item:
        raise RuntimeError("Workspace Telegram tidak ditemukan: %s" % project_id)
    model = str(model or oly_server.DEFAULT_MODEL)
    session = oly_server.ensure_workspace_session(uid, item, model)
    if _emergency_active():
        raise RuntimeError("EMERGENCY STOP aktif; eksekusi ditahan.")
    argv = oly_server.build_sandbox_argv(
        uid,
        model,
        prompt,
        project_id,
        timeout_seconds=600,
    )
    log(f"run sandbox project={project_id} session={session} previous={session_id} model={model} prompt_len={len(prompt)}")
    proc = subprocess.Popen(
        argv,
        cwd=str(PROJECT_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    with _state_lock:
        _current_proc = proc
    try:
        try:
            stdout, _ = proc.communicate(timeout=610)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                stdout, _ = proc.communicate(timeout=10)
            except Exception:
                stdout = ""
            raise
    finally:
        with _state_lock:
            if _current_proc is proc:
                _current_proc = None

    texts = []
    new_session = session
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("sessionID") and not new_session:
            new_session = ev.get("sessionID")
        if ev.get("type") == "text":
            part = ev.get("part") or {}
            t = part.get("text")
            if t:
                texts.append(t)
        part = ev.get("part") or {}
        if part.get("sessionID") and not new_session:
            new_session = part.get("sessionID")
    out = "".join(texts).strip()
    if not out:
        raw = (stdout or "").strip()
        out = raw[:3500] if raw else "(tidak ada output dari OpenCode)"
    if proc.returncode != 0:
        out = (out + "\n\n[exit=%d]" % proc.returncode).strip()
    return out, new_session


def _short(text, n=120):
    t = (text or "").replace("\n", " ").strip()
    return t if len(t) <= n else t[: n - 1] + "…"


def queue_stats(state):
    q = state.get("queue") or []
    waiting = [i for i in q if i.get("status") == "MENUNGGU"]
    processing = [i for i in q if i.get("status") == "DIPROSES"]
    done = [i for i in q if i.get("status") in ("SELESAI", "GAGAL")]
    return waiting, processing, done


ORCH_NAME = "OLYPHANTS ORCHESTRATOR"
ORCH_COMMANDS = ("TERUSKAN", "LANJUTKAN", "LANGKAH")


def code_route(text):
    for line in str(text or "").splitlines():
        value = " ".join(line.split()).strip().upper()
        if not value:
            continue
        if value == "CODE: OLYPHANTS WP":
            return "WP"
        if value == "CODE: OLYPHANTS OCH":
            return "OCH"
        return None
    return None


def handle_code_command(text, state, token, chat_id):
    route = code_route(text)
    if route != "OCH":
        return None
    if och_wp is None:
        return "⚠️ GAGAL\nJALUR: telegram/OCH\nALASAN: OCH_PARSER_UNAVAILABLE\n\n[Tombol: Mengerti]"
    parsed = och_wp.parse_command(str(text or "").strip())
    if not parsed.get("ok") or parsed.get("route") != och_wp.OCH:
        return "⚠️ GAGAL\nJALUR: telegram/OCH\nALASAN: %s\n\n[Tombol: Mengerti]" % parsed.get("reason", "OCH_INVALID")
    prompt = str(parsed.get("prompt") or "").strip()
    if not prompt:
        return "⚠️ GAGAL\nJALUR: telegram/OCH\nALASAN: EMPTY_PROMPT\n\n[Tombol: Mengerti]"
    try:
        start = datetime.fromisoformat(str(parsed["start"]).replace("Z", "+00:00")).timestamp()
        end = datetime.fromisoformat(str(parsed["end"]).replace("Z", "+00:00")).timestamp()
    except Exception:
        return "⚠️ GAGAL\nJALUR: telegram/OCH\nALASAN: INVALID_TIME\n\n[Tombol: Mengerti]"
    now = time.time()
    if end <= now:
        return "⚠️ GAGAL\nJALUR: telegram/OCH\nALASAN: END_HARUS_MASA_DEPAN\n\n[Tombol: Mengerti]"
    if orch is None:
        return "⚠️ [OLYPHANTS OCH] Orchestrator tidak tersedia."
    task = {
        "kind": "create",
        "name": str(parsed.get("task_id") or "OCH")[:120],
        "prompt": prompt[:12000],
        "start_at": max(start, now),
        "end_at": end,
        "scheduled": start > now + 60,
        "trigger": "telegram_och",
    }
    result = orch.create_task(task, "telegram")
    if not result.get("ok"):
        return "⚠️ [OLYPHANTS OCH] " + result.get("message", "Tugas gagal.")
    state["orchestrator_armed"] = False
    save_state(state)
    return "✅ [OLYPHANTS OCH] " + result.get("message", "Tugas diterima.")


def _parse_wib(text):
    value = str(text or "").strip()
    if not value:
        return None
    for fmt in ("%H.%M %d-%m-%Y", "%d-%m-%Y %H.%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=WIB).timestamp()
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def _parse_orchestrator_fields(raw):
    text = str(raw or "").strip()
    if text.upper().startswith(ORCH_NAME):
        text = text[len(ORCH_NAME):].strip()
    prompt_lines = []
    start_text = None
    end_text = None
    for line in text.splitlines():
        value = line.strip()
        if not value:
            continue
        upper = value.upper()
        if upper.startswith("PROMPT:"):
            prompt_lines.append(value.split(":", 1)[1].strip())
        elif upper.startswith("START:"):
            start_text = value.split(":", 1)[1].strip()
        elif upper.startswith("END:"):
            end_text = value.split(":", 1)[1].strip()
        elif not re.match(r"(?i)^(PROMPT|START|END):", value):
            prompt_lines.append(value)
    return "\n".join(p for p in prompt_lines if p).strip(), start_text, end_text


def _task_spec(prompt, name, start_text=None, end_text=None, trigger="telegram"):
    now = time.time()
    start = _parse_wib(start_text)
    end = _parse_wib(end_text)
    return {
        "kind": "create",
        "name": str(name or "TELEGRAM")[:120],
        "prompt": str(prompt or "")[:12000],
        "start_at": start if start is not None else now,
        "end_at": end,
        "scheduled": bool(start and start > now + 60),
        "trigger": trigger,
    }


def handle_orchestrator_command(text, state, token, chat_id):
    raw = str(text or "").strip()
    if not raw:
        return None
    upper = raw.upper()
    if orch is None and (upper.startswith(ORCH_NAME) or upper.startswith(ORCH_COMMANDS)):
        return "⚠️ [OLYPHANTS ORCHESTRATOR] sementara tidak aktif."
    if orch is None:
        return None
    armed = bool(state.get("orchestrator_armed"))
    if armed and not upper.startswith(ORCH_NAME) and not upper.startswith(ORCH_COMMANDS) and not raw.startswith("/"):
        raw = ORCH_NAME + " " + raw
        state["orchestrator_armed"] = False
        save_state(state)
        upper = raw.upper()
    if upper == ORCH_NAME:
        state["orchestrator_armed"] = True
        save_state(state)
        return (
            "AI OLYPHANTS ORCHESTRATOR aktif.\n"
            "Kirim instruksi berikutnya, atau gunakan format:\n"
            "OLYPHANTS ORCHESTRATOR\nPROMPT: <tugas>\nSTART: HH.MM DD-MM-YYYY\nEND: HH.MM DD-MM-YYYY\n"
            "Lanjutkan: TERUSKAN <task-id>\n"
            "Langkah: LANGKAH <task-id>"
        )
    direct = upper.startswith(ORCH_COMMANDS)
    if not upper.startswith(ORCH_NAME) and not direct:
        return None
    if direct:
        state["orchestrator_armed"] = False
        save_state(state)
        parts = raw.split(None, 1)
        task_id = parts[1].strip() if len(parts) > 1 else ""
        if upper.startswith("LANGKAH"):
            snapshot = orch.state_snapshot()
            task = next(
                (entry for entry in snapshot.get("tasks", []) if entry.get("id") == task_id),
                None,
            )
            if not task:
                return "⚠️ [OLYPHANTS ORCHESTRATOR] Task tidak ditemukan."
            detail = task.get("escalation") or {}
            if isinstance(detail, str):
                try:
                    detail = json.loads(detail)
                except Exception:
                    detail = {}
            lines = [
                "Langkah untuk %s:" % task_id,
                "Kendala: %s" % detail.get("kendala", "-"),
                "Kebutuhan: %s" % detail.get("kebutuhan", "-"),
                "Progres: %s" % detail.get("progres", "-"),
                "Tindakan: %s" % detail.get("tindakan", "-"),
                "Gunakan TERUSKAN %s untuk melanjutkan." % task_id,
            ]
            return "ℹ️ [OLYPHANTS ORCHESTRATOR] " + "\n".join(lines)
        if upper.startswith(("TERUSKAN", "LANJUTKAN")):
            if not task_id:
                return "⚠️ [OLYPHANTS ORCHESTRATOR] Sertakan task-id."
            snapshot = orch.state_snapshot()
            task = next(
                (entry for entry in snapshot.get("tasks", []) if entry.get("id") == task_id),
                None,
            )
            prompt = (task or {}).get("prompt") or ("Lanjutkan tugas " + task_id)
            spec = _task_spec(prompt, "LANJUTAN " + task_id[:80])
            result = orch.create_task(spec, "telegram")
            if not result.get("ok"):
                return "⚠️ [OLYPHANTS ORCHESTRATOR] " + result.get("message", "Tugas gagal.")
            return "🤖 [OLYPHANTS ORCHESTRATOR] " + result.get("message", "Tugas diterima.")
    prompt, start_text, end_text = _parse_orchestrator_fields(raw)
    if not prompt:
        return "⚠️ [OLYPHANTS ORCHESTRATOR] Isi tugas kosong."
    if end_text:
        end = _parse_wib(end_text)
        if end is not None and end <= time.time():
            return "⚠️ [OLYPHANTS ORCHESTRATOR] END harus masa depan."
    spec = _task_spec(prompt, "TELEGRAM", start_text, end_text)
    result = orch.create_task(spec, "telegram")
    if not result.get("ok"):
        return "⚠️ [OLYPHANTS ORCHESTRATOR] " + result.get("message", "Tugas gagal.")
    state["orchestrator_armed"] = False
    save_state(state)
    return "🤖 [OLYPHANTS ORCHESTRATOR] " + result.get("message", "Tugas diterima.")


def emergency_telegram_halt(reason="", owner_id="owner", chat_id="0"):
    import emergency_control as ec

    clean = " ".join(str(reason or "telegram emergency stop").split())[:200]
    context = ec.EmergencyContext(
        actor=str(owner_id or "owner"),
        owner_id=str(owner_id or "owner"),
        session_token="telegram-owner-session",
        csrf_token="telegram-owner-csrf",
        reason=clean,
        source="telegram",
        session_resolver=lambda _token: {
            "user_id": str(owner_id or "owner"),
            "csrf": "telegram-owner-csrf",
            "expires": time.time() + 300,
        },
        metadata={"chat_id": str(chat_id or "0")},
    )
    result = ec.default_controller().halt(context)
    if result.get("ok") and orch is not None:
        try:
            orch.emergency_stop(clean, actor=str(owner_id or "owner"), source="telegram")
        except Exception:
            pass
    return result


def handle_immediate_command(text, state, token, chat_id):
    if code_route(text) == "OCH":
        return True, state, handle_code_command(text, state, token, chat_id)
    low = str(text or "").strip().lower()
    if low in CLEAR_COMMANDS:
        return True, state, "⛔ CLEAR dari Telegram diblokir. Gunakan Dashboard Owner."
    if low in HALT_COMMANDS:
        result = emergency_telegram_halt("telegram emergency stop", chat_id=chat_id)
        if result.get("ok"):
            return True, state, "🛑 EMERGENCY STOP aktif."
        return True, state, "⚠️ EMERGENCY STOP gagal: " + str(result.get("reason") or "unknown")
    orchestrator_reply = handle_orchestrator_command(text, state, token, chat_id)
    if orchestrator_reply is not None:
        return True, state, orchestrator_reply
    if low in ("/start", "/help"):
        return True, state, (
            "🤖 OpenCode Telegram Bridge aktif (hanya menerima perintah).\n"
            "- Kirim pesan teks: diteruskan ke antrean OpenCode.\n"
            "- /status : status bridge, model, session, antrean\n"
            "- /session : session id\n"
            "- /newsession : mulai session OpenCode baru\n"
            "- /model : model aktif bridge\n"
            "- /model provider/model : set model bridge\n"
            "- /cancel : info pembatalan\n"
            "- OLYPHANTS ORCHESTRATOR : aktifkan mode Orchestrator lalu kirim instruksi\n"
            "- Format terjadwal: PROMPT:, START: HH.MM DD-MM-YYYY, END: HH.MM DD-MM-YYYY\n"
            "- TERUSKAN <task-id> : lanjutkan tugas\n"
            "- LANGKAH <task-id> : lihat langkah berikutnya\n"
            "- /halt : Emergency STOP (hanya dari chat Owner)"
        )
    if low == "/session":
        return True, state, f"Session: {state.get('session_id') or '(belum ada)'}"
    if low == "/newsession":
        state["session_id"] = None
        save_state(state)
        return True, state, "Session bridge direset. Pesan/perintah berikutnya akan memakai session OpenCode baru (model bridge tetap)."
    if low == "/models":
        models = []
        err = None
        try:
            proc = subprocess.run(["opencode", "models"], cwd=str(PROJECT_ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=30)
            if proc.returncode == 0:
                models = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
            else:
                err = (proc.stderr or proc.stdout or "gagal mengambil model").strip()[:300]
        except Exception as e:
            err = str(e)[:300]
        if err:
            return True, state, f"Gagal mengambil daftar model OpenCode: {err}"
        if not models:
            return True, state, "Tidak ada model ditemukan (opencode models kosong)."
        cur = state.get('model') or '(default OpenCode)'
        lines = [f"Model aktif bridge: {cur}", "Daftar model (opencode models):"]
        max_show = 80
        for m in models[:max_show]:
            mark = " *" if state.get('model') == m else ""
            lines.append(f"- {m}{mark}")
        if len(models) > max_show:
            lines.append(f"... dan {len(models)-max_show} lainnya")
        lines.append("Set: /model provider/model")
        return True, state, "\n".join(lines)
    if low == "/model":
        cur = state.get('model') or '(default OpenCode)'
        return True, state, f"Model aktif bridge: {cur}\nUbah: /model provider/model\nLihat daftar: /models"
    if text.strip().lower().startswith("/model "):
        new_model = text.strip().split(None, 1)[1].strip()
        if new_model:
            if any(c in new_model for c in ['\n', '\r', '\t', '`', '$', ';', '&', '|', '>', '<']) or ' ' in new_model or '/' not in new_model:
                return True, state, "Format model tidak valid. Gunakan: /model provider/model (tanpa spasi/karakter shell)."
            state["model"] = new_model
            save_state(state)
            return True, state, f"Model bridge diset ke: {new_model}\n(Berlaku untuk eksekusi berikutnya. Gunakan /newsession bila ingin konteks baru.)"
        return True, state, f"Model bridge: {state.get('model') or '(default OpenCode)'}"
    if low == "/status":
        waiting, processing, done = queue_stats(state)
        lines = [
            "Bridge OK (inbound-only).",
            f"Project: {PROJECT_ROOT}",
            f"Session: {state.get('session_id') or '(belum ada)'}",
            f"Model: {state.get('model') or '(default OpenCode)'}",
            f"Antrean: menunggu={len(waiting)} diproses={len(processing)} selesai/gagal={len(done)}",
        ]
        if processing:
            cur = processing[0]
            lines.append(f"Sedang diproses: {cur.get('qid')} {_short(cur.get('text',''),50)}")
        elif waiting:
            lines.append(f"Berikutnya: {waiting[0].get('qid')} {_short(waiting[0].get('text',''),50)}")
        return True, state, "\n".join(lines)
    if low == "/cancel":
        with _state_lock:
            proc = _current_proc
            processing = [i for i in (state.get("queue") or []) if i.get("status") == "DIPROSES"]
        if proc and processing:
            return True, state, "Permintaan /cancel diterima: ada pekerjaan DIPROSES. Pembatalan paksa tidak dilakukan otomatis agar pekerjaan/state tidak rusak."
        if processing and not proc:
            return True, state, "Ada item berstatus DIPROSES (mungkin orphan). Akan dipulihkan ke MENUNGGU saat restart listener bila perlu."
        return True, state, "Tidak ada pekerjaan yang sedang diproses."
    return False, state, None


def enqueue_message(state, token, chat_id, text, from_name, update_id=None, message_id=None):
    msg_key = f"{chat_id}:{message_id}" if message_id is not None else None
    seen = state.get("seen_message_ids") or []
    if msg_key and msg_key in seen:
        log(f"dedup skip {msg_key}")
        return state, None, False
    if update_id is not None:
        for it in (state.get("queue") or []):
            if it.get("update_id") == update_id:
                log(f"dedup skip update {update_id}")
                return state, None, False
    qid = "Q" + uuid.uuid4().hex[:8]
    item = {
        "qid": qid,
        "update_id": update_id,
        "message_id": message_id,
        "chat_id": str(chat_id),
        "from": from_name,
        "text": text,
        "ts": time.time(),
        "status": "MENUNGGU",
    }
    state.setdefault("queue", []).append(item)
    if msg_key:
        seen.append(msg_key)
        if len(seen) > 500:
            seen = seen[-300:]
        state["seen_message_ids"] = seen
    save_state(state)
    append_inbox({"ts": item["ts"], "type": "inbound_message", "from": from_name, "text": text, "qid": qid, "update_id": update_id, "message_id": message_id})
    return state, item, True


def _workspace_ready():
    try:
        reporter_project_id()
        return True
    except Exception:
        return False


def worker_loop():
    log("worker started")
    while not _stop_event.is_set():
        try:
            with _state_lock:
                state = load_state()
                waiting, processing, _ = queue_stats(state)
                if processing or not waiting:
                    item = None
                else:
                    item = waiting[0]
                    for it in state.get("queue") or []:
                        if it.get("qid") == item.get("qid"):
                            it["status"] = "DIPROSES"
                            it["started_at"] = time.time()
                    save_state(state)
            if not item:
                time.sleep(1)
                continue
            if not _workspace_ready():
                with _state_lock:
                    st = load_state()
                    for it in st.get("queue") or []:
                        if it.get("qid") == item.get("qid"):
                            it["status"] = "DITAHAN"
                            it["note"] = "sementara tidak aktif: belum ada workspace"
                    save_state(st)
                append_inbox({"ts": time.time(), "type": "command_result", "qid": item.get("qid"), "text": "sementara tidak aktif: belum ada workspace"})
                log(f"workspace belum tersedia, qid {item.get('qid')} ditahan")
                continue
            try:
                with _state_lock:
                    st = load_state()
                    session_id = st.get("session_id")
                    model = st.get("model")
                reply, new_session = run_opencode(item.get("text", ""), session_id=session_id, model=model)
                with _state_lock:
                    st = load_state()
                    if new_session and new_session != st.get("session_id"):
                        st["session_id"] = new_session
                    for it in st.get("queue") or []:
                        if it.get("qid") == item.get("qid"):
                            it["status"] = "SELESAI"
                            it["finished_at"] = time.time()
                    q = st.get("queue") or []
                    finished = [i for i in q if i.get("status") in ("SELESAI", "GAGAL")]
                    if len(finished) > 50:
                        keep_finished = set(x.get("qid") for x in finished[-20:])
                        st["queue"] = [i for i in q if i.get("status") not in ("SELESAI", "GAGAL") or i.get("qid") in keep_finished]
                    save_state(st)
                append_inbox({"ts": time.time(), "type": "command_result", "qid": item.get("qid"), "text": str(reply or "")[:4000]})
                log(f"worker result {item.get('qid')} chars={len(reply or '')}")
            except subprocess.TimeoutExpired:
                with _state_lock:
                    st = load_state()
                    for it in st.get("queue") or []:
                        if it.get("qid") == item.get("qid"):
                            it["status"] = "GAGAL"
                            it["error"] = "timeout"
                            it["finished_at"] = time.time()
                    save_state(st)
                log(f"opencode timeout {item.get('qid')}")
            except Exception as e:
                with _state_lock:
                    st = load_state()
                    for it in st.get("queue") or []:
                        if it.get("qid") == item.get("qid"):
                            it["status"] = "GAGAL"
                            it["error"] = str(e)[:300]
                            it["finished_at"] = time.time()
                    save_state(st)
                log(f"opencode error {item.get('qid')}: {e}")
        except Exception as e:
            log(f"worker loop error: {e}")
            time.sleep(2)
    log("worker stopped")


def listen(poll_timeout=30):
    global _worker_thread, _bot_token, _bot_chat
    c = load()
    token = c["token"]
    cfg_chat = str(c.get("chat_id") or "").strip()
    allowed_chat = cfg_chat or ALLOWED_CHAT_ID
    if allowed_chat != ALLOWED_CHAT_ID:
        log(f"config chat_id {allowed_chat} overridden to {ALLOWED_CHAT_ID}")
        allowed_chat = ALLOWED_CHAT_ID
    _bot_token = token
    _bot_chat = allowed_chat
    _stop_event.clear()

    state = load_state()
    state, recovered = recover_interrupted(state)
    if recovered:
        save_state(state)
    offset = state.get("offset")

    _worker_thread = threading.Thread(target=worker_loop, daemon=True)
    _worker_thread.start()

    print(f"Bridge listen aktif (inbound-only). Project: {PROJECT_ROOT} Chat: {allowed_chat}")
    log("listener started")

    while not _stop_event.is_set():
        try:
            params = {"timeout": poll_timeout}
            if offset is not None:
                params["offset"] = offset
            updates = api(token, "getUpdates", params, timeout=poll_timeout + 15)
            for upd in updates:
                uid = upd.get("update_id")
                if uid is not None:
                    offset = uid + 1
                msg = upd.get("message") or upd.get("edited_message") or {}
                chat = msg.get("chat") or {}
                chat_id = str(chat.get("id") or "")
                from_obj = msg.get("from") or {}
                from_name = from_obj.get("username") or from_obj.get("first_name") or "user"
                message_id = msg.get("message_id")
                text = msg.get("text") or msg.get("caption") or ""

                if chat_id != allowed_chat:
                    if chat_id:
                        log(f"ignored unauthorized chat_id={chat_id} from={from_name}")
                    persist_offset(offset)
                    continue

                if text:
                    with _state_lock:
                        state = load_state()
                        state["offset"] = offset
                        handled, state, resp = handle_immediate_command(text, state, token, allowed_chat)
                        if handled:
                            msg_key = f"{allowed_chat}:{message_id}" if message_id is not None else None
                            if msg_key:
                                seen = state.get("seen_message_ids") or []
                                if msg_key not in seen:
                                    seen.append(msg_key)
                                    if len(seen) > 500:
                                        seen = seen[-300:]
                                    state["seen_message_ids"] = seen
                            save_state(state)
                    if handled:
                        append_inbox({"ts": time.time(), "type": "inbound_command_response", "text": str(resp or "")[:4000], "update_id": uid, "message_id": message_id})
                        log(f"command response: {_short(resp, 120)}")
                        _write_integration_audit("inbound_command", allowed_chat, message_id, len(text), True)
                        continue
                    with _state_lock:
                        state = load_state()
                        state["offset"] = offset
                        state, item, enq = enqueue_message(state, token, allowed_chat, text, from_name, update_id=uid, message_id=message_id)
                    _write_integration_audit("inbound_text", allowed_chat, message_id, len(text), bool(enq))
                else:
                    append_inbox({"ts": time.time(), "from": from_name, "type": "non-text", "keys": list(msg.keys()), "update_id": uid, "message_id": message_id})
                    persist_offset(offset)
                    _write_integration_audit("inbound_non_text", allowed_chat, message_id, 0, True)
        except KeyboardInterrupt:
            print("\nListener dihentikan.")
            break
        except Exception as e:
            log(f"poll error: {e}")
            time.sleep(3)

    _stop_event.set()
    if _worker_thread:
        _worker_thread.join(timeout=2)


def _safe_error(exc):
    token = ""
    try:
        token = str(load().get("token") or "")
    except Exception:
        pass
    text = str(exc) or exc.__class__.__name__
    if token:
        text = text.replace(token, "[REDACTED]")
    text = text.replace(BASE.as_posix(), "[REPORTER]")
    return text[:500]


def _listener_pid():
    try:
        pid = int((BASE / "run" / "bridge.pid").read_text().strip())
        cmd = Path("/proc/%d/cmdline" % pid).read_bytes().replace(b"\0", b" ").decode(errors="replace")
        root_current = os.readlink("/proc/self/root")
        root_target = os.readlink("/proc/%d/root" % pid)
        if root_current != root_target:
            return None
        if "reporter.py" in cmd and "listen" in cmd:
            return pid
    except Exception:
        pass
    return None


def _write_integration_audit(event, chat_id="", message_id=None, chars=0, success=True, error=None):
    entry = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "direction": "inbound",
        "event": event,
        "chat_id": str(chat_id or ""),
        "message_id": message_id,
        "chars": int(chars or 0),
        "success": bool(success),
        "error": error,
    }
    try:
        with AUDIT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        AUDIT.chmod(0o600)
    except Exception:
        pass


def status_json():
    result = {
        "configured": False,
        "bot_reachable": False,
        "chat_configured": False,
        "listener_pid": None,
        "outbound_disabled": True,
        "error": None,
    }
    try:
        cfg = load()
        token = str(cfg.get("token") or "")
        chat = str(cfg.get("chat_id") or "")
        result["configured"] = bool(token and chat)
        result["chat_configured"] = bool(chat)
        if token:
            try:
                api(token, "getMe", timeout=10)
                result["bot_reachable"] = True
            except Exception as exc:
                result["error"] = _safe_error(exc)
    except Exception as exc:
        result["error"] = _safe_error(exc)
    result["listener_pid"] = _listener_pid()
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        if len(sys.argv) < 2:
            print("Perintah: setup | listen | status-json | inject")
        elif sys.argv[1] == "setup":
            setup()
        elif sys.argv[1] == "listen":
            listen()
        elif sys.argv[1] == "status-json":
            status_json()
        elif sys.argv[1] == "inject" and len(sys.argv) > 2:
            c = load()
            token = c.get("token")
            chat_id = str(c.get("chat_id") or ALLOWED_CHAT_ID)
            text = " ".join(sys.argv[2:])
            st = load_state()
            st, item, enq = enqueue_message(st, token, chat_id, text, from_name="local-inject", update_id=None, message_id=int(time.time()))
            if enq and item:
                print("ENQUEUED", item.get("qid"))
            else:
                print("SKIPPED")
        else:
            print("Penggunaan: setup | listen | status-json | inject")
    except Exception as e:
        print("GAGAL:", str(e))
        sys.exit(1)
