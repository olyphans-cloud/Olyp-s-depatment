import base64
import bisect
import difflib
import hashlib
import hmac
import html
import http.client
import http.server
import json
import os
import queue
import re
import secrets
import select
import shutil
import socket
import sqlite3
import ssl
import struct
import subprocess
import threading
import time
import urllib.parse
import urllib.request
import csrf_policy
import tiktok_oauth
try:
    import emergency_control
except Exception:
    emergency_control = None
try:
    import audit_integrity
except Exception:
    audit_integrity = None
try:
    import external_anchor
except Exception:
    external_anchor = None
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
from pathlib import Path
from xml.etree import ElementTree

HOST = "127.0.0.1"
PORT = 8443
HTTP_PORT = 8766
ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"


def write_config(data):
    temporary = ROOT / ("config.json.%s.tmp" % secrets.token_hex(6))
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    os.replace(temporary, CONFIG_PATH)


CONFIG = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
PIN_HASH = str(CONFIG.get("pin_sha256") or "")
if not PIN_HASH and CONFIG.get("pin"):
    PIN_HASH = hashlib.sha256(str(CONFIG["pin"]).encode("utf-8")).hexdigest()
    migrated = dict(CONFIG)
    migrated.pop("pin", None)
    migrated["pin_sha256"] = PIN_HASH
    write_config(migrated)
    CONFIG = migrated
try:
    os.chmod(CONFIG_PATH, 0o600)
except OSError:
    pass


def verify_pin(value):
    if not PIN_HASH:
        return False
    supplied = hashlib.sha256(str(value or "").encode("utf-8")).hexdigest()
    return secrets.compare_digest(supplied, PIN_HASH)


def apply_owner_pin_change(current, new):
    if not verify_pin(current):
        return False
    value = str(new or "")
    if len(value) < 6:
        return False
    updated = dict(CONFIG)
    updated.pop("pin", None)
    updated["pin_sha256"] = hashlib.sha256(value.encode("utf-8")).hexdigest()
    write_config(updated)
    CONFIG.clear()
    CONFIG.update(updated)
    return True


def redact(text):
    value = str(text or "")
    return re.sub(
        r"(?i)([\"']?[A-Za-z0-9_]*(?:token|key|secret|pin|password|passwd|credential|credentials|authorization|chat_id)[A-Za-z0-9_]*[\"']?\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|\[[^\]]*\]|\{[^}]*\}|[^\s,;]+)",
        r"\1[DISENSOR]",
        value,
    )


def redact_for_user(text):
    return redact(text)


LAPORAN_DIR = Path(os.environ.get("OLYPHANTS_LAPORAN_DIR", str(Path.home() / "olyphants_build" / "laporan"))).resolve()
LAPORAN_STATUS_FILE = Path(os.environ.get("OLYPHANTS_LAPORAN_STATUS_FILE", str(LAPORAN_DIR.parent / "laporan_dibaca.json"))).resolve()
LAPORAN_SUFFIXES = {".md", ".tsv"}
LAPORAN_LOCK = threading.RLock()
LAPORAN_SECRET_RE = re.compile(
    r"(?i)([\"']?[A-Za-z0-9_]*(?:token|key|secret|pin|password|passwd|credential|credentials|authorization|chat_id)[A-Za-z0-9_]*[\"']?\s*[:=]\s*)"
    r"(\"[^\"]*\"|'[^']*'|\[[^\]]*\]|\{[^}]*\}|[^\s,;]+)"
)
LAPORAN_TOKEN_RE = re.compile(
    r"(?i)\b(?:sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|AIza[0-9A-Za-z_-]{8,}|xox[baprs]-[A-Za-z0-9-]{6,}|sess_[A-Za-z0-9_]+|[0-9]{6,}:[A-Za-z0-9_-]{16,}|Bearer\s+[A-Za-z0-9._~+/=-]+)\b"
)
LAPORAN_ASSIGNMENT_RE = re.compile(r"(?im)^\s*[A-Za-z_][A-Za-z0-9_]*\s*=\s*.*$")


def laporan_redact(text):
    value = redact_for_user(str(text or ""))
    value = value.replace("[REDACTED]", "[DISENSOR]")
    value = LAPORAN_SECRET_RE.sub(lambda match: match.group(1) + "[DISENSOR]", value)
    value = LAPORAN_TOKEN_RE.sub("[DISENSOR]", value)
    value = LAPORAN_ASSIGNMENT_RE.sub("[DISENSOR]", value)
    value = re.sub(r"(?i)\.env\b", "[DISENSOR]", value)
    return value


def safe_laporan_name(name):
    raw = str(name or "")
    if not raw or raw != raw.strip() or raw in (".", "..") or raw.startswith("."):
        return None
    name = urllib.parse.unquote(raw)
    if not name or name != name.strip() or name in (".", "..") or name.startswith("."):
        return None
    if ".." in name or "/" in name or "\\" in name or "\x00" in name or "~" in name:
        return None
    if any(ord(char) < 32 for char in name):
        return None
    if Path(name).name != name or Path(name).suffix.lower() not in LAPORAN_SUFFIXES:
        return None
    return name


def laporan_status():
    try:
        data = json.loads(LAPORAN_STATUS_FILE.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        data = {}
    read = data.get("read") if isinstance(data, dict) else {}
    if not isinstance(read, dict):
        read = {}
    clean = {}
    for key, value in read.items():
        safe = safe_laporan_name(key)
        if safe:
            read_at = value.get("read_at") if isinstance(value, dict) else value
            clean[safe] = {"name": safe, "read_at": str(read_at or "")}
    hidden = data.get("hidden") if isinstance(data, dict) else []
    if not isinstance(hidden, list):
        hidden = []
    hidden = sorted({safe for value in hidden if (safe := safe_laporan_name(value))})
    return {"read": clean, "hidden": hidden}


def laporan_items():
    items = []
    status = laporan_status()
    read = status.get("read") or {}
    hidden = set(status.get("hidden") or [])
    try:
        root = LAPORAN_DIR.resolve(strict=True)
        entries = list(root.iterdir())
    except Exception:
        return []
    for path in entries:
        try:
            name = path.name
            if name in hidden or path.is_symlink() or not path.is_file() or safe_laporan_name(name) != name:
                continue
            if path.suffix.lower() not in LAPORAN_SUFFIXES or path.resolve(strict=True).parent != root:
                continue
            stat = path.stat()
            items.append({
                "name": name,
                "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime)),
                "mtime_ts": stat.st_mtime,
                "size": stat.st_size,
                "unread": name not in read,
            })
        except Exception:
            continue
    items.sort(key=lambda item: (-float(item.get("mtime_ts") or 0), item["name"]))
    for item in items:
        item.pop("mtime_ts", None)
    return items


def laporan_unread_count():
    return sum(1 for item in laporan_items() if item.get("unread"))


def laporan_path(name):
    safe = safe_laporan_name(name)
    if not safe:
        return None
    try:
        root = LAPORAN_DIR.resolve(strict=True)
        path = root / safe
        if path.is_symlink() or not path.is_file():
            return None
        resolved = path.resolve(strict=True)
        if resolved.parent != root or resolved.name != safe:
            return None
        return path
    except Exception:
        return None


def mark_laporan_read(names):
    with LAPORAN_LOCK:
        status = laporan_status()
        read = status.get("read") or {}
        now = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        for name in names:
            safe = safe_laporan_name(name)
            if safe and laporan_path(safe) is not None:
                read[safe] = {"name": safe, "read_at": now}
        clean = {
            "read": {
                key: {"name": key, "read_at": str(value.get("read_at") or now)}
                for key, value in read.items()
                if safe_laporan_name(key) and isinstance(value, dict)
            },
            "hidden": status.get("hidden") or [],
        }
        LAPORAN_STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
        temporary = LAPORAN_STATUS_FILE.with_name(LAPORAN_STATUS_FILE.name + "." + secrets.token_hex(6) + ".tmp")
        temporary.write_text(json.dumps(clean, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.chmod(temporary, 0o600)
        os.replace(temporary, LAPORAN_STATUS_FILE)
        try:
            os.chmod(LAPORAN_STATUS_FILE, 0o600)
        except OSError:
            pass
        return clean


def hide_laporan(name):
    safe = safe_laporan_name(name)
    if not safe or laporan_path(safe) is None:
        return False
    with LAPORAN_LOCK:
        status = laporan_status()
        hidden = set(status.get("hidden") or [])
        hidden.add(safe)
        clean = {"read": status.get("read") or {}, "hidden": sorted(hidden)}
        LAPORAN_STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
        temporary = LAPORAN_STATUS_FILE.with_name(LAPORAN_STATUS_FILE.name + "." + secrets.token_hex(6) + ".tmp")
        temporary.write_text(json.dumps(clean, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.chmod(temporary, 0o600)
        os.replace(temporary, LAPORAN_STATUS_FILE)
        try:
            os.chmod(LAPORAN_STATUS_FILE, 0o600)
        except OSError:
            pass
        return True


def require_laporan_owner(handler):
    record = read_session(handler)
    if not record:
        handler.json_reply(401, {"error": "Belum masuk"})
        return None
    uid = str(record.get("user_id") or "")
    if not uid or uid != OWNER_USER_ID:
        handler.json_reply(403, {"error": "Hanya Owner."})
        return None
    return record


SESSION_TTL = 60 * 60 * 24 * 7
MAX_ATTEMPTS = 5
LOCKOUT_SECONDS = 60
sessions = {}
sessions_lock = threading.Lock()
SESSION_FILE = Path(os.environ.get("OLYPHANTS_SESSIONS_FILE", str(ROOT / "sessions.json")))
if SESSION_FILE.exists():
    try:
        saved = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        sessions = {
            k: v for k, v in saved.items() if v.get("expires", 0) > time.time()
        }
        for record in sessions.values():
            if isinstance(record, dict) and not record.get("csrf"):
                record["csrf"] = secrets.token_urlsafe(24)
    except Exception:
        sessions = {}
    try:
        os.chmod(SESSION_FILE, 0o600)
    except OSError:
        pass
attempts = {}
attempts_lock = threading.Lock()


def save_sessions():
    with sessions_lock:
        SESSION_FILE.write_text(json.dumps(sessions), encoding="utf-8")
        try:
            os.chmod(SESSION_FILE, 0o600)
        except OSError:
            pass

HTML_NO_CACHE_CONTROL = "no-store, no-cache, must-revalidate, max-age=0"
HTML_NO_CACHE_HEADERS = (("Pragma", "no-cache"), ("Expires", "0"))
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/maskot": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/logo.svg": ("logo.svg", "image/svg+xml"),
}
OLYPHANTS_CODE_BIN = "/home/ubuntu/.opencode/bin/opencode"
REPORTER_PY = ROOT / ".telegram_reporter" / "reporter.py"
DEFAULT_MODEL = "opencode/big-pickle"
ALLOWED_MODELS = {
    "opencode/beam-free",
    "opencode/big-pickle",
    "opencode/deepseek-v4.1-flash-free",
    "opencode/flint-v1.1-free",
    "opencode/hy4-flash-free",
    "opencode/iceman-free",
    "opencode/longcat-2.5-free",
    "opencode/mimo-v2.6-flash-free",
    "opencode/nemotron-3.5-lightning-free",
    "opencode/nemotron-3.5-super-vl-free",
    "opencode/tidepool-alpha-free",
}
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")

DANA_DIR = ROOT / ".dana_enterprise"
DANA_CONFIG_FILE = DANA_DIR / "config.json"
DANA_KEY_FILE = DANA_DIR / "private_key.pem"
DANA_STATE_FILE = DANA_DIR / "oauth_state.json"
DANA_TOKEN_FILE = DANA_DIR / "token.json"
DANA_SANDBOX_API = "https://api.sandbox.dana.id"
DANA_SANDBOX_OAUTH = "https://m.sandbox.dana.id/v1.0/get-auth-code"
DANA_APPLY_TOKEN_PATH = "/v1.0/access-token/b2b2c.htm"
DANA_SCOPES = "DEFAULT_BASIC_PROFILE,PUBLIC_ID"
DANA_STATE_TTL = 10 * 60
dana_lock = threading.Lock()

DEFAULT_USER_ID = "user_001"
OWNER_USER_ID = os.environ.get("OLYPHANTS_ORCH_USER_ID", DEFAULT_USER_ID)
USERS_DIR = Path(os.environ.get("OLYPHANTS_USERS_DIR", str(ROOT / "users")))
SANDBOX_PROFILE_DIR = Path(os.environ.get("OLYPHANTS_SANDBOX_PROFILE_DIR", str(ROOT / "sandbox_profile")))
WORKSPACE_TITLE = "WORKSPACE"
PROJECTS_FILE = Path(os.environ.get("OLYPHANTS_PROJECTS_FILE", str(ROOT / "projects.json")))
PROJECTS_DIR = Path(os.environ.get("OLYPHANTS_PROJECTS_DIR", str(ROOT / "projects")))
ORCH_DB_PATH = Path(
    os.environ.get("OLYPHANTS_ORCH_DB", str(ROOT / ".orchestrator" / "orchestrator.db"))
).resolve()
projects_lock = threading.Lock()
workspaces_lock = threading.Lock()
PROJECT_IMAGE_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}
PREVIEW_TYPES = dict(PROJECT_IMAGE_TYPES)
PREVIEW_TYPES.update(
    {
        ".html": "text/html; charset=utf-8",
        ".htm": "text/html; charset=utf-8",
        ".pdf": "application/pdf",
        ".xml": "application/xml; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".js": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".txt": "text/plain; charset=utf-8",
        ".md": "text/markdown; charset=utf-8",
        ".csv": "text/csv; charset=utf-8",
        ".py": "text/x-python; charset=utf-8",
        ".ts": "text/x-typescript; charset=utf-8",
        ".tsx": "text/x-typescript; charset=utf-8",
        ".jsx": "text/x-javascript; charset=utf-8",
        ".sh": "text/x-shellscript; charset=utf-8",
        ".c": "text/x-c; charset=utf-8",
        ".cpp": "text/x-c++; charset=utf-8",
        ".go": "text/x-go; charset=utf-8",
        ".rs": "text/x-rust; charset=utf-8",
        ".java": "text/x-java; charset=utf-8",
        ".yml": "text/yaml; charset=utf-8",
        ".yaml": "text/yaml; charset=utf-8",
        ".mjs": "text/javascript; charset=utf-8",
        ".woff": "font/woff",
        ".woff2": "font/woff2",
        ".ttf": "font/ttf",
        ".otf": "font/otf",
        ".eot": "application/vnd.ms-fontobject",
        ".wasm": "application/wasm",
    }
)
PREVIEW_FONT_SUFFIXES = {".woff", ".woff2", ".ttf", ".otf", ".eot"}
ARTIFACT_CODE_SUFFIXES = {
    ".css",
    ".js",
    ".json",
    ".py",
    ".ts",
    ".tsx",
    ".jsx",
    ".sh",
    ".c",
    ".cpp",
    ".go",
    ".rs",
    ".java",
    ".yml",
    ".yaml",
    ".xml",
}
PROTECTED_FILES = (
    "server.py",
    "orchestrator.py",
    "py",
    "app.js",
    "index.html",
    "style.css",
    "config.json",
    "sessions.json",
    "projects.json",
    "cert.pem",
    "key.pem",
    "server.log",
    "login.html",
    "logo.svg",
    ".env.tunnel",
)
PROTECTED_DIRS = (
    ".backups",
    "projects",
    "__pycache__",
    ".dana_enterprise",
    ".telegram_reporter",
    ".orchestrator",
    ".run",
    "tunnel",
)
SANDBOX_TIMEOUT = 180
SANDBOX_CPU_SECONDS = 120
SANDBOX_MEMORY_BYTES = 4 * 1024 * 1024 * 1024
SANDBOX_NPROC = 256
PREVIEW_CDN_HOSTS = (
    "https://cdn.tailwindcss.com https://cdn.jsdelivr.net https://unpkg.com "
    "https://cdnjs.cloudflare.com https://stackpath.bootstrapcdn.com "
    "https://maxcdn.bootstrapcdn.com"
)
PREVIEW_CSP = (
    "default-src 'none'; "
    "sandbox allow-scripts allow-modals allow-pointer-lock; "
    "script-src __PREVIEW_ORIGIN__ 'unsafe-inline' 'unsafe-eval' " + PREVIEW_CDN_HOSTS + "; "
    "style-src __PREVIEW_ORIGIN__ 'unsafe-inline' " + PREVIEW_CDN_HOSTS + " https://fonts.googleapis.com; "
    "img-src __PREVIEW_ORIGIN__ data: blob: " + PREVIEW_CDN_HOSTS + "; "
    "font-src __PREVIEW_ORIGIN__ data: blob: https://fonts.gstatic.com " + PREVIEW_CDN_HOSTS + "; "
    "media-src __PREVIEW_ORIGIN__ data: blob: " + PREVIEW_CDN_HOSTS + "; "
    "connect-src " + PREVIEW_CDN_HOSTS + "; "
    "worker-src 'none'; frame-src 'none'; child-src 'none'; "
    "manifest-src __PREVIEW_ORIGIN__; object-src 'none'; base-uri 'none'; "
    "form-action 'none'; frame-ancestors 'self'"
)


def _preview_origin(handler):
    scheme = "https" if isinstance(handler.connection, ssl.SSLSocket) else "http"
    host = str(handler.headers.get("Host") or "").strip()
    if re.fullmatch(r"[A-Za-z0-9.-]+(:[0-9]{1,5})?|\[[0-9A-Fa-f:]+\](:[0-9]{1,5})?", host):
        return scheme + "://" + host
    return ""


def preview_csp_for(handler):
    return PREVIEW_CSP.replace("__PREVIEW_ORIGIN__", _preview_origin(handler) or "'self'")


def wp_preview_css_rewrite(body, token):
    if not token:
        return body

    def repl(match):
        quote = match.group(1)
        target = match.group(2).strip()
        lowered = target.lower()
        if not target or lowered.startswith(("data:", "blob:", "http://", "https://", "//", "#")):
            return match.group(0)
        path_part = target.split("?", 1)[0].split("#", 1)[0]
        filename = path_part.rsplit("/", 1)[-1]
        suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if suffix not in PREVIEW_FONT_SUFFIXES:
            return match.group(0)
        separator = "&" if "?" in target else "?"
        return "url(%s%s%spt=%s%s)" % (quote, target, separator, token, quote)

    return re.sub(r"url\(\s*(['\"]?)([^'\")]+)\1\s*\)", repl, body)


def _wp_preview_signature(uid, wp_id, exp):
    key = hashlib.sha256(("wp-preview-v1|" + PIN_HASH).encode("utf-8")).digest()
    message = "%s|%s|%s" % (uid, wp_id, exp)
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).hexdigest()


def wp_preview_cookie_value(uid, wp_id):
    if not PIN_HASH or not safe_user_id(uid) or not safe_project_id(wp_id):
        return ""
    exp = int(time.time()) + 12 * 60 * 60
    return "%s.%d.%s" % (uid, exp, _wp_preview_signature(uid, wp_id, exp))


def wp_preview_cookie_uid_from_value(value, wp_id):
    if not PIN_HASH:
        return ""
    parts = str(value or "").split(".")
    if len(parts) != 3:
        return ""
    uid, exp_text, signature = parts
    if not safe_user_id(uid):
        return ""
    try:
        exp = int(exp_text)
    except ValueError:
        return ""
    if exp <= int(time.time()):
        return ""
    expected = _wp_preview_signature(uid, wp_id, exp)
    return uid if hmac.compare_digest(signature, expected) else ""


def _wp_preview_cookie_raw(handler):
    cookie = SimpleCookie()
    try:
        cookie.load(handler.headers.get("Cookie", ""))
    except Exception:
        return ""
    morsel = cookie.get("wp_preview")
    return str(morsel.value or "") if morsel else ""


def wp_preview_cookie_uid(handler, wp_id):
    return wp_preview_cookie_uid_from_value(_wp_preview_cookie_raw(handler), wp_id)


def selected_model(payload):
    value = payload.get("model") if isinstance(payload, dict) else None
    return value if value in ALLOWED_MODELS else DEFAULT_MODEL


def safe_user_id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value)


def safe_project_id(value):
    return (
        isinstance(value, str)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}", value)
        and ".." not in value
    )


def safe_name(value):
    return (
        isinstance(value, str)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}", value)
        and ".." not in value
    )


def safe_relative_path(value):
    if not isinstance(value, str) or not value or "\x00" in value:
        return None
    if value.startswith("/") or "\\" in value:
        return None
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    return "/".join(parts)


def is_within(path, parent):
    try:
        return path.resolve().is_relative_to(parent.resolve())
    except Exception:
        return False


def user_base(uid):
    return USERS_DIR / uid


def user_projects_dir(uid):
    return user_base(uid) / "projects"


def user_workspace_file(uid):
    return user_base(uid) / "workspace.json"


def user_audit_file(uid):
    return user_base(uid) / "audit.log"


def verify_user_audit_chain(uid, *, anchor=None, require_external_anchor=False):
    path = user_audit_file(uid)
    if audit_integrity is None:
        return {"ok": False, "entries": 0, "message": "verifier_unavailable", "anchored": False}
    if require_external_anchor:
        if external_anchor is None:
            return {"ok": False, "entries": 0, "message": "external_anchor_unavailable", "anchored": False}
        return external_anchor.verify_with_adapter(path)
    if not path.exists():
        return {"ok": True, "entries": 0, "message": "not_created", "anchored": False}
    return audit_integrity.verify_jsonl_hash_chain(path, anchor=anchor)


def require_user_audit_chain(uid, *, anchor=None, require_external_anchor=False):
    result = verify_user_audit_chain(uid, anchor=anchor, require_external_anchor=require_external_anchor)
    if not result["ok"]:
        raise RuntimeError("AUDIT_CHAIN_VERIFICATION_FAILED:%s" % result["message"])
    return result


def _external_anchor_policy_required():
    if external_anchor is not None:
        return external_anchor.anchor_policy_required()
    return os.environ.get("OLYPHANTS_AUDIT_ANCHOR_POLICY", "optional").strip().lower() == "required"


def user_profile_dir(uid):
    return SANDBOX_PROFILE_DIR / uid


def user_view_dir(uid):
    return user_profile_dir(uid) / "view"


def safe_project_name(value):
    if not isinstance(value, str):
        return False
    value = value.strip()
    return bool(value) and len(value) <= 120 and all(
        ch.isprintable() and ch not in "/\\\x00" for ch in value
    )


def safe_session_id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{8,120}", value)


def new_session_id(project_id):
    return "sess_%s_%s" % (project_id, secrets.token_hex(12))


def project_wp_code(project_id):
    match = re.search(r"(\d+)$", str(project_id or ""))
    if not match:
        return "OLYP-???"
    return "OLYP-%03d" % int(match.group(1))


def renumber_workspace_items(data):
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return False
    changed = False
    index = 0
    for item in data["items"]:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        index += 1
        code = "OLYP-%03d" % index
        if item.get("wp_code") != code:
            item["wp_code"] = code
            changed = True
    return changed


def workspace_code_map(uid=DEFAULT_USER_ID):
    codes = {}
    index = 0
    for item in read_workspace(uid).get("items", []):
        if not isinstance(item, dict) or not item.get("id"):
            continue
        index += 1
        codes[str(item["id"])] = "OLYP-%03d" % index
    return codes


def workspace_notifications(uid=DEFAULT_USER_ID, limit=40):
    codes = workspace_code_map(uid)
    titles = {}
    for item in read_workspace(uid).get("items", []):
        if isinstance(item, dict) and item.get("id"):
            titles[str(item["id"])] = str(item.get("title") or item["id"])
    rows = []
    if ORCH_DB_PATH.exists():
        conn = None
        try:
            conn = sqlite3.connect("file:%s?mode=ro" % ORCH_DB_PATH, uri=True, timeout=5)
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT id, status, workspace_id, workspace_code, workspace_name, "
                "last_output, evaluation, escalation, end_reason, updated_at, created_at "
                "FROM tasks ORDER BY COALESCE(updated_at, created_at) DESC LIMIT 200"
            )
            for row in cursor.fetchall():
                project_id = str(row["workspace_id"] or "")
                if not project_id or project_id not in codes:
                    continue
                detail = {}
                try:
                    parsed = json.loads(row["escalation"] or "{}")
                    if isinstance(parsed, dict):
                        detail = parsed
                except Exception:
                    detail = {}
                status = str(row["status"] or "-")
                waiting = status == "WAITING_FOR_OWNER" or bool(detail)
                summary = next(
                    (
                        str(value).strip()
                        for value in (
                            detail.get("kendala"),
                            detail.get("kebutuhan"),
                            row["evaluation"],
                            row["end_reason"],
                            row["last_output"],
                            status,
                        )
                        if value
                    ),
                    status,
                )
                rows.append(
                    {
                        "project_id": project_id,
                        "wp_code": codes.get(project_id)
                        or str(row["workspace_code"] or project_wp_code(project_id)),
                        "title": titles.get(project_id)
                        or str(row["workspace_name"] or project_id),
                        "task_id": str(row["id"] or ""),
                        "status": status,
                        "kind": "status",
                        "summary": summary[:240],
                        "updated_at": float(row["updated_at"] or row["created_at"] or 0),
                        "active": project_id in codes,
                        "_priority": 0 if waiting else 1,
                    }
                )
        except Exception:
            rows = []
        finally:
            if conn:
                conn.close()
    rows.sort(key=lambda item: (item["_priority"], -item["updated_at"]))
    result = []
    seen = set()
    for item in rows:
        if item["project_id"] in seen:
            continue
        seen.add(item["project_id"])
        item.pop("_priority", None)
        result.append(item)
        if len(result) >= limit:
            break
    return result[:limit]


def workspace_identity(item, uid=DEFAULT_USER_ID):
    if not isinstance(item, dict):
        return None
    project_id = str(item.get("id") or "")
    code = workspace_code_map(uid).get(project_id)
    if not code:
        code = project_wp_code(project_id)
    return {
        "id": project_id,
        "wp_code": code,
        "name": str(item.get("title") or project_id),
        "allowed": item.get("telegram_enabled") is True,
    }


def fmt_wib_ts(value):
    if not value:
        return None
    try:
        stamp = float(value)
    except (TypeError, ValueError):
        return None
    zone = timezone(timedelta(hours=7))
    return datetime.fromtimestamp(stamp, zone).strftime("%Y-%m-%d %H:%M:%S WIB")


def artifact_category(suffix):
    if suffix in PROJECT_IMAGE_TYPES:
        return "image"
    if suffix == ".pdf":
        return "pdf"
    if suffix in (".html", ".htm"):
        return "html"
    if suffix in (".txt", ".md", ".csv", ".json"):
        return "text"
    if suffix in ARTIFACT_CODE_SUFFIXES:
        return "code"
    return "other"


def artifact_validation(target):
    suffix = target.suffix.lower()
    info = {"status": "OK", "detail": "", "meta": {}}
    try:
        size = target.stat().st_size
        if size <= 0:
            return {"status": "INVALID", "detail": "File kosong", "meta": {"size": 0}}
        info["meta"]["size"] = size
        if suffix in (".svg", ".xml"):
            root = ElementTree.parse(str(target)).getroot()
            elements = sum(1 for _ in root.iter())
            info["meta"]["elements"] = elements
            if suffix == ".svg":
                info["meta"]["width"] = root.get("width") or ""
                info["meta"]["height"] = root.get("height") or ""
                info["meta"]["viewBox"] = root.get("viewBox") or ""
                extra = " • %sx%s" % (info["meta"]["width"], info["meta"]["height"]) if info["meta"]["width"] else ""
            else:
                extra = ""
            info["detail"] = "Valid XML • %d elemen%s" % (elements, extra)
            return info
        if suffix == ".png":
            header = target.read_bytes()[:24]
            if header[:8] != b"\x89PNG\r\n\x1a\n" or len(header) < 24:
                return {"status": "INVALID", "detail": "Header PNG tidak valid", "meta": info["meta"]}
            width, height = struct.unpack(">II", header[16:24])
            info["meta"]["width"] = width
            info["meta"]["height"] = height
            info["detail"] = "PNG valid • %dx%d" % (width, height)
            return info
        if suffix in (".jpg", ".jpeg", ".gif", ".webp"):
            info["detail"] = "Gambar valid"
            return info
        if suffix == ".pdf":
            header = target.read_bytes()[:5]
            if not header.startswith(b"%PDF-"):
                return {"status": "INVALID", "detail": "Header PDF tidak valid", "meta": info["meta"]}
            info["detail"] = "PDF valid"
            return info
        text = target.read_text(encoding="utf-8", errors="replace")
        lines = text.count("\n") + 1
        info["meta"]["lines"] = lines
        info["detail"] = "Teks valid • %d baris" % lines
        return info
    except Exception as exc:
        return {"status": "INVALID", "detail": str(exc)[:300], "meta": info.get("meta", {})}


def orchestrator_artifact_meta(project_id):
    result = {}
    if not ORCH_DB_PATH.exists():
        return result
    conn = None
    try:
        conn = sqlite3.connect("file:%s?mode=ro" % ORCH_DB_PATH, uri=True, timeout=5)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT task_id, path, validation, created_at FROM artifacts WHERE project_id=? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
        for row in rows:
            result.setdefault(
                str(row["path"]),
                {
                    "task_id": str(row["task_id"] or ""),
                    "validation": str(row["validation"] or ""),
                    "validated_at": fmt_wib_ts(row["created_at"]),
                },
            )
    except Exception:
        pass
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    return result


def list_project_artifacts(uid, project_id):
    item, folder = resolve_project(uid, project_id)
    if not item or not folder or not folder.is_dir():
        return []
    starter = str(item.get("entry") or "index.html")
    known = orchestrator_artifact_meta(project_id)
    artifacts = []
    try:
        paths = sorted(folder.rglob("*"))
    except Exception:
        paths = []
    for path in paths:
        try:
            if not path.is_file() or path.is_symlink():
                continue
            parts = path.relative_to(folder).parts
            if not parts or any(part.startswith(".") or part == "__pycache__" for part in parts):
                continue
            suffix = path.suffix.lower()
            if suffix not in PREVIEW_TYPES:
                continue
            relative = "/".join(parts)
            stat = path.stat()
            meta = known.get(relative, {})
            validation = meta.get("validation") or json.dumps(
                artifact_validation(path), ensure_ascii=False
            )
            encoded = "/".join(urllib.parse.quote(part, safe="") for part in parts)
            artifacts.append(
                {
                    "path": relative,
                    "name": parts[-1],
                    "size": stat.st_size,
                    "mtime": fmt_wib_ts(stat.st_mtime),
                    "mtime_ts": stat.st_mtime,
                    "mime": PREVIEW_TYPES[suffix],
                    "category": artifact_category(suffix),
                    "starter": relative == starter,
                    "validation": validation,
                    "validated_at": meta.get("validated_at"),
                    "preview_url": "/api/workspace/preview/%s/%s" % (project_id, encoded),
                    "download_url": "/api/workspace/download/%s/%s" % (project_id, encoded),
                }
            )
        except Exception:
            continue
    artifacts.sort(key=lambda value: (value.get("starter", False), -(value.get("mtime_ts") or 0)))
    return artifacts


def resolve_project_file(uid, project_id, relative):
    item, folder = resolve_project(uid, project_id)
    if not item or not folder or not folder.is_dir():
        return None, ""
    relative = safe_relative_path(relative or str(item.get("entry") or "index.html"))
    if not relative:
        return None, ""
    target = folder / relative
    if target.is_dir():
        relative = safe_relative_path(relative + "/index.html")
        if not relative:
            return None, ""
        target = folder / relative
    if not target.is_file() or not is_within(target, folder):
        return None, ""
    if target.suffix.lower() not in PREVIEW_TYPES:
        return None, ""
    return target, relative


def next_project_id(uid):
    used = set()
    workspace = read_workspace(uid)
    for item in workspace.get("items", []):
        if isinstance(item, dict) and safe_project_id(item.get("id")):
            used.add(item["id"])
    for project_id in workspace.get("removed_projects", []):
        if safe_project_id(project_id):
            used.add(project_id)
    base = user_projects_dir(uid)
    if base.exists():
        for entry in base.iterdir():
            if entry.is_dir() and safe_project_id(entry.name):
                used.add(entry.name)
    number = 1
    while True:
        project_id = "project-%03d" % number
        if project_id not in used:
            return project_id
        number += 1


def find_project_item(uid, project_id):
    if not safe_project_id(project_id):
        return None
    for item in read_workspace(uid).get("items", []):
        if isinstance(item, dict) and item.get("id") == project_id:
            return item
    return None


def resolve_project(uid, project_id):
    item = find_project_item(uid, project_id)
    if not item:
        return None, None
    folder_name = item.get("folder")
    if not safe_project_id(folder_name):
        folder_name = project_id
        item["folder"] = folder_name
    base = user_projects_dir(uid)
    folder = base / folder_name
    if not is_within(folder, base) or not folder.is_dir():
        return None, None
    if not safe_session_id(item.get("session")):
        item["session"] = new_session_id(project_id)
        with workspaces_lock:
            data = read_workspace(uid)
            for entry in data.get("items", []):
                if isinstance(entry, dict) and entry.get("id") == project_id:
                    entry["session"] = item["session"]
                    break
            write_workspace(uid, data)
    return item, folder


ORCH_ACTIVE_STATUSES = ("PREPARING", "SCHEDULED", "RUNNING", "WAITING_FOR_OWNER")


def _orchestrator_pid_running(pid):
    if pid is None:
        return False
    try:
        number = int(pid)
    except (TypeError, ValueError):
        return False
    if number <= 0:
        return False
    try:
        os.kill(number, 0)
    except (OSError, ProcessLookupError):
        return False
    try:
        stat_raw = Path("/proc/%d/stat" % number).read_text()
        state_field = stat_raw.rsplit(")", 1)[-1].split()
        if state_field and state_field[0] == "Z":
            return False
    except Exception:
        return False
    try:
        raw = Path("/proc/%d/cmdline" % number).read_bytes()
    except Exception:
        return False
    cmdline = raw.replace(b"\0", b" ").decode("utf-8", "replace")
    return any(token in cmdline for token in ("opencode", "bwrap", "timeout", "prlimit"))


def orchestrator_workspace_usage(project_id):
    if not safe_project_id(project_id) or not ORCH_DB_PATH.exists():
        return False, ""
    conn = None
    try:
        conn = sqlite3.connect("file:%s?mode=ro" % ORCH_DB_PATH, uri=True, timeout=5)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, status, pid FROM tasks WHERE workspace_id=? AND status IN (%s) AND pid IS NOT NULL"
            % ",".join("?" for _ in ORCH_ACTIVE_STATUSES),
            (project_id,) + ORCH_ACTIVE_STATUSES,
        ).fetchall()
        for row in rows:
            if _orchestrator_pid_running(row["pid"]):
                return True, "proses task %s berstatus %s (PID %s) masih berjalan" % (
                    row["id"],
                    row["status"],
                    row["pid"],
                )
        return False, ""
    except Exception as exc:
        return True, "database Orchestrator tidak dapat dibaca: %s" % exc
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def orchestrator_stop_workspace(project_id):
    return {"ok": False, "message": "sementara tidak aktif"}


def orchestrator_purge_workspace(project_id):
    return {"ok": False, "message": "sementara tidak aktif"}


def append_project_history(uid, project_id, prompt, output, artifacts=None):
    with workspaces_lock:
        data = read_workspace(uid)
        items = data.get("items")
        if not isinstance(items, list):
            return False
        changed = False
        for item in items:
            if not isinstance(item, dict) or item.get("id") != project_id:
                continue
            history = item.get("history")
            if not isinstance(history, list):
                history = []
            summary = []
            if isinstance(artifacts, list):
                for entry in artifacts[:50]:
                    if isinstance(entry, dict) and entry.get("path"):
                        summary.append({"path": str(entry["path"])[:500], "name": str(entry.get("name") or "")[:200]})
            history.append(
                {
                    "at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
                    "prompt": redact_for_user(prompt)[:2000],
                    "output": redact_for_user(output)[-12000:],
                    "artifacts": summary,
                }
            )
            item["history"] = history[-50:]
            item["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
            changed = True
            break
        if changed:
            write_workspace(uid, data)
        return changed


def audit(uid, action, detail=""):
    clean = redact_for_user(str(detail)).replace("\n", " ").replace("\r", " ")[:300]
    rec = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
        "actor": str(uid),
        "action": str(action),
        "detail": clean,
    }
    path = user_audit_file(uid)
    with audit_integrity.locked_jsonl(path):
        # Fail-closed: never append to an invalid/unverifiable existing chain.
        chain = verify_user_audit_chain(uid, require_external_anchor=_external_anchor_policy_required())
        if not chain.get("ok"):
            # Allow only explicit first-entry creation when file does not exist yet.
            if chain.get("message") == "not_created" and not path.exists():
                prev_hash = hashlib.sha256(b"").hexdigest()
            else:
                raise RuntimeError("AUDIT_CHAIN_VERIFICATION_FAILED:%s" % chain.get("message"))
        else:
            if path.exists() and path.stat().st_size > 0:
                try:
                    prev = path.read_bytes().splitlines()[-1].decode("utf-8")
                except Exception as exc:
                    raise RuntimeError("AUDIT_CHAIN_VERIFICATION_FAILED:decode_error") from exc
                prev_hash = hashlib.sha256(prev.encode("utf-8")).hexdigest()
            else:
                prev_hash = hashlib.sha256(b"").hexdigest()
        rec["prev_hash"] = prev_hash
        line = json.dumps(rec, ensure_ascii=False, sort_keys=True)
        rec["entry_hash"] = hashlib.sha256(line.encode("utf-8")).hexdigest()
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
            handle.flush(); os.fsync(handle.fileno())
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass


def ensure_user_workspace(uid):
    if not safe_user_id(uid):
        raise ValueError("user_id tidak valid")
    base = user_base(uid)
    projects = user_projects_dir(uid)
    base.mkdir(parents=True, exist_ok=True)
    projects.mkdir(parents=True, exist_ok=True)
    workspace = user_workspace_file(uid)
    if not workspace.exists():
        workspace.write_text(
            json.dumps(
                {"title": WORKSPACE_TITLE, "items": [], "removed_projects": []},
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return workspace


def read_workspace(uid):
    ensure_user_workspace(uid)
    try:
        data = json.loads(user_workspace_file(uid).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            raise ValueError
        if not isinstance(data.get("removed_projects"), list):
            data["removed_projects"] = []
        return data
    except Exception:
        return {"title": WORKSPACE_TITLE, "items": [], "removed_projects": []}


def write_workspace(uid, data):
    ensure_user_workspace(uid)
    user_workspace_file(uid).write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


wps_lock = threading.Lock()


def user_wps_file(uid):
    override = os.environ.get("OLYPHANTS_WPS_FILE")
    if override:
        return Path(override)
    return user_base(uid) / "wps.json"


_WP_QUEUE_STATUSES = {"waiting", "running", "done", "failed", "cancelled"}


def _wp_queue_clean(raw):
    clean = []
    if not isinstance(raw, list):
        return clean
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        status = str(entry.get("status") or "")
        if status not in _WP_QUEUE_STATUSES:
            status = "failed"
        try:
            ts = float(entry.get("ts") or 0)
        except Exception:
            ts = 0
        try:
            uts = float(entry.get("uts") or ts or 0)
        except Exception:
            uts = ts
        raw_files = entry.get("files") if isinstance(entry.get("files"), list) else []
        clean_files = []
        for item_name in raw_files[:5]:
            item_name = str(item_name or "")
            if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}", item_name):
                clean_files.append(item_name)
        clean.append(
            {
                "qid": str(entry.get("qid") or "")[:64],
                "prompt": str(entry.get("prompt") or "")[:120000],
                "status": status,
                "ts": ts,
                "uts": uts,
                "files": clean_files,
            }
        )
    return clean


def read_wps(uid):
    try:
        data = json.loads(user_wps_file(uid).read_text(encoding="utf-8"))
    except Exception:
        data = {}
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        items = []
    clean = []
    for item in items:
        if not isinstance(item, dict):
            continue
        wp_id = str(item.get("id") or "")
        if not safe_project_id(wp_id):
            continue
        folder = str(item.get("folder") or wp_id)
        if not safe_project_id(folder):
            folder = wp_id
        clean.append(
            {
                "id": wp_id,
                "name": str(item.get("name") or ""),
                "created": str(item.get("created") or ""),
                "updated": str(item.get("updated") or ""),
                "folder": folder,
                "session": str(item.get("session") or ""),
                "last_status": str(item.get("last_status") or ""),
                "last_error": str(item.get("last_error") or ""),
                "model": str(item.get("model") or ""),
                "switch_count": int(item.get("switch_count") or 0),
                "last_switch_reason": str(item.get("last_switch_reason") or ""),
                "prompt_queue": _wp_queue_clean(item.get("prompt_queue")),
                "rule_filter": bool(item.get("rule_filter")),
                "locked": bool(item.get("locked")),
            }
        )
    return {"items": clean}


def _wp_preview_entry(folder, item):
    if folder is None or not folder.is_dir():
        return None
    try:
        candidates = sorted(folder.rglob("*"))
    except OSError:
        return None
    found = []
    for candidate in candidates:
        if len(found) >= 200:
            break
        try:
            if not candidate.is_file() or candidate.is_symlink():
                continue
            relative = candidate.relative_to(folder).as_posix()
            if any(part.startswith(".") or part == "__pycache__" for part in Path(relative).parts):
                continue
            if candidate.suffix.lower() not in (".html", ".htm"):
                continue
            if wp_is_generated_placeholder(candidate, relative, item):
                continue
            found.append((candidate.stat().st_mtime, relative))
        except OSError:
            continue
    if not found:
        return None
    found.sort(reverse=True)
    return found[0][1]


def public_wps(uid):
    filled = []
    for item in read_wps(uid)["items"]:
        _folder = wp_folder(uid, item)
        _has = False
        if _folder is not None:
            try:
                _hist = _folder / ".terminal_history.jsonl"
                if _hist.is_file() and _hist.stat().st_size > 0:
                    _has = True
                else:
                    for _c in _folder.iterdir():
                        if _c.is_file() and _c.name != "index.html":
                            _has = True
                            break
                        if _c.is_dir() and _c.name not in (".lampiran",):
                            _has = True
                            break
            except Exception:
                _has = False
        filled.append(bool(_has))
    return {
        "items": [
            {"id": item["id"], "name": item["name"], "created": item["created"], "filled": filled[i], "rule_filter": bool(item.get("rule_filter")), "locked": bool(item.get("locked"))}
            for i, item in enumerate(read_wps(uid)["items"])
        ]
    }


def write_wps(uid, data):
    path = user_wps_file(uid)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + secrets.token_hex(4) + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def wp_item(uid, wp_id):
    if not safe_project_id(wp_id):
        return None
    for item in read_wps(uid)["items"]:
        if item["id"] == wp_id:
            return item
    return None


def wp_folder(uid, item):
    if not isinstance(item, dict):
        return None
    base = user_projects_dir(uid)
    name = str(item.get("folder") or item.get("id") or "")
    if not safe_project_id(name):
        return None
    folder = base / name
    if not is_within(folder, base):
        return None
    return folder


def wp_is_generated_placeholder(candidate, relative, item):
    if relative != "index.html":
        return False
    try:
        if candidate.stat().st_size > 4096:
            return False
        text = candidate.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    lowered = text.lower()
    if "<script" in lowered or "<style" in lowered:
        return False
    label = html.escape(str((item or {}).get("name") or (item or {}).get("title") or ""))
    if label:
        wp_text = (
            "<!DOCTYPE html>\n<html lang=\"id\">\n<head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>" + label + "</title></head>\n<body><h1>" + label +
            "</h1><p>WP siap digunakan.</p></body>\n</html>\n"
        )
        workspace_text = (
            "<!DOCTYPE html>\n<html lang=\"id\">\n<head><meta charset=\"utf-8\"><title>" + label +
            "</title></head>\n<body><h1>" + label +
            "</h1><p>Workspace siap digunakan.</p></body>\n</html>\n"
        )
        if text in (wp_text, workspace_text):
            return True
    return (
        "<p>WP siap digunakan.</p>" in text
        or "<p>Workspace siap digunakan.</p>" in text
    )


def wp_set_session(uid, wp_id, session_id):
    with wps_lock:
        data = read_wps(uid)
        for item in data["items"]:
            if item["id"] == wp_id:
                item["session"] = str(session_id or "")
                item["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
                write_wps(uid, data)
                return True
    return False


def create_wp(uid, name):
    if not safe_user_id(uid):
        raise ValueError("user_id tidak valid")
    if not safe_project_name(name):
        raise ValueError("Nama WP tidak valid")
    with wps_lock:
        data = read_wps(uid)
        used = {item["id"] for item in data["items"]}
        number = 1
        while ("wp-%03d" % number) in used:
            number += 1
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
        item = {
            "id": "wp-%03d" % number,
            "name": name.strip(),
            "created": stamp,
            "updated": stamp,
            "folder": "wp-%03d" % number,
            "session": "",
            "rule_filter": False,
        }
        data["items"].append(item)
        write_wps(uid, data)
    folder = user_projects_dir(uid) / item["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    return item


def create_project(uid, name, request_id=""):
    if not safe_user_id(uid):
        raise ValueError("user_id tidak valid")
    if not safe_project_name(name):
        raise ValueError("Nama proyek tidak valid")
    request_id = str(request_id or "").strip()[:120]
    ensure_user_workspace(uid)
    with workspaces_lock:
        data = read_workspace(uid)
        items = data.get("items")
        if not isinstance(items, list):
            items = []
            data["items"] = items
        if request_id:
            for item in items:
                if isinstance(item, dict) and item.get("request_id") == request_id:
                    return item
        project_id = next_project_id(uid)
        folder = user_projects_dir(uid) / project_id
        folder.mkdir(parents=True, exist_ok=True)
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
        item = {
            "id": project_id,
            "title": name,
            "folder": project_id,
            "wp_code": project_wp_code(project_id),
            "telegram_enabled": False,
            "session": new_session_id(project_id),
            "entry": "index.html",
            "request_id": request_id,
            "created": timestamp,
            "updated": timestamp,
            "history": [],
        }
        items.insert(0, item)
        renumber_workspace_items(data)
        write_workspace(uid, data)
    audit(uid, "project_create", "%s %s" % (project_id, name))
    return item


def sync_workspace_from_files(uid):
    base = user_projects_dir(uid)
    if not base.exists():
        return
    with workspaces_lock:
        data = read_workspace(uid)
        items = data.get("items")
        if not isinstance(items, list):
            items = []
            data["items"] = items
        known_ids = set()
        known_files = set()
        for project_id in data.get("removed_projects", []):
            if safe_project_id(project_id):
                known_ids.add(project_id)
        for item in items:
            if not isinstance(item, dict):
                continue
            if isinstance(item.get("id"), str):
                known_ids.add(item["id"])
            for key in ("image", "file"):
                if isinstance(item.get(key), str):
                    known_files.add(item[key])
        changed = False
        for entry in sorted(base.iterdir(), key=lambda item: item.name):
            name = entry.name
            if name.startswith(".") or not safe_name(name):
                continue
            if entry.is_dir():
                if name in known_ids or not safe_project_id(name):
                    continue
                html = sorted(entry.glob("*.html"))
                entry_file = "index.html" if (entry / "index.html").is_file() else ""
                if not entry_file and html:
                    entry_file = html[0].name
                if not entry_file:
                    files = [item for item in entry.iterdir() if item.is_file()]
                    if files:
                        entry_file = files[0].name
                project_id = name if safe_project_id(name) else next_project_id(uid)
                items.append(
                    {
                        "id": project_id,
                        "title": name,
                        "folder": project_id,
                        "wp_code": project_wp_code(project_id),
                        "telegram_enabled": False,
                        "session": new_session_id(project_id),
                        "entry": entry_file or "index.html",
                        "created": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
                        "updated": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
                        "history": [],
                    }
                )
                known_ids.add(name)
                changed = True
            elif entry.is_file():
                if name in known_files:
                    continue
                items.append({"image": name, "title": name})
                known_files.add(name)
                changed = True
        if renumber_workspace_items(data):
            changed = True
        if changed:
            write_workspace(uid, data)
            audit(uid, "workspace_sync", "%d item" % len(items))


def migrate_legacy_projects():
    if not PROJECTS_FILE.exists() or user_workspace_file(DEFAULT_USER_ID).exists():
        return
    try:
        legacy = json.loads(PROJECTS_FILE.read_text(encoding="utf-8"))
        items = legacy.get("items") if isinstance(legacy, dict) else []
        if not isinstance(items, list) or not items:
            return
    except Exception:
        return
    ensure_user_workspace(DEFAULT_USER_ID)
    destination = user_projects_dir(DEFAULT_USER_ID)
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("image") or item.get("file")
        if not safe_name(name):
            continue
        source = PROJECTS_DIR / name
        target = destination / name
        if source.is_file() and not target.exists():
            try:
                shutil.copy2(source, target)
            except OSError:
                pass
    migrated = []
    for item in items:
        if not isinstance(item, dict):
            continue
        project_id = next_project_id(DEFAULT_USER_ID)
        target = destination / project_id
        if (destination / str(item.get("image") or item.get("file") or "")).exists():
            target = destination / str(item.get("image") or item.get("file"))
        migrated_item = dict(item)
        migrated_item.update(
            {
                "id": project_id,
                "folder": project_id,
                "wp_code": project_wp_code(project_id),
                "telegram_enabled": False,
                "session": new_session_id(project_id),
                "history": [],
            }
        )
        migrated.append(migrated_item)
    write_workspace(DEFAULT_USER_ID, {"title": WORKSPACE_TITLE, "items": migrated})
    audit(DEFAULT_USER_ID, "legacy_migration", "%d item" % len(migrated))


def remove_project_item(uid, project_id):
    busy, detail = orchestrator_workspace_usage(project_id)
    if busy:
        audit(uid, "project_remove_blocked", "%s %s" % (project_id, detail))
        return 409, {"error": "Workspace masih dipakai Orchestrator: %s" % detail}
    with workspaces_lock:
        data = read_workspace(uid)
        items = data.get("items")
        if not isinstance(items, list):
            return 404, {"error": "Proyek tidak ditemukan"}
        target = None
        for item in items:
            if isinstance(item, dict) and item.get("id") == project_id:
                target = item
                break
        if target is None:
            return 404, {"error": "Proyek tidak ditemukan"}
        items.remove(target)
        removed = data.setdefault("removed_projects", [])
        if not isinstance(removed, list):
            removed = []
            data["removed_projects"] = removed
        if project_id not in removed:
            removed.append(project_id)
        write_workspace(uid, data)
    audit(uid, "project_remove", project_id)
    return 200, {"ok": True}


def delete_project_folder(uid, project_id):
    if not safe_project_id(project_id):
        return 400, {"error": "ID proyek tidak valid"}
    base = user_projects_dir(uid)
    folder = base / project_id
    if not is_within(folder, base):
        return 400, {"error": "Lokasi proyek tidak valid"}
    stopped = orchestrator_stop_workspace(project_id)
    if not stopped.get("ok"):
        message = stopped.get("message") or "Task Workspace tidak dapat dihentikan."
        audit(uid, "project_folder_delete_blocked", "%s %s" % (project_id, message))
        return 409, {"error": message}
    busy, detail = orchestrator_workspace_usage(project_id)
    if busy:
        audit(uid, "project_folder_delete_blocked", "%s %s" % (project_id, detail))
        return 409, {"error": "Workspace masih dipakai Orchestrator: %s" % detail}
    folder_removed = False
    if folder.is_dir():
        try:
            shutil.rmtree(folder)
            folder_removed = True
        except OSError as exc:
            return 500, {"error": str(exc)}
    elif folder.exists():
        return 400, {"error": "Lokasi proyek bukan folder"}
    purged = orchestrator_purge_workspace(project_id)
    if not purged.get("ok"):
        audit(uid, "project_folder_purge_failed", "%s %s" % (project_id, purged.get("message")))
    with workspaces_lock:
        data = read_workspace(uid)
        items = data.get("items")
        if isinstance(items, list):
            data["items"] = [
                item
                for item in items
                if not (isinstance(item, dict) and item.get("id") == project_id)
            ]
        removed = data.setdefault("removed_projects", [])
        if not isinstance(removed, list):
            removed = []
            data["removed_projects"] = removed
        if project_id not in removed:
            removed.append(project_id)
        renumber_workspace_items(data)
        write_workspace(uid, data)
    audit(
        uid,
        "project_folder_delete",
        "%s stopped=%s purged=%s folder=%s"
        % (
            project_id,
            len(stopped.get("stopped") or []),
            purged.get("tasks_removed", 0),
            folder_removed,
        ),
    )
    result = {
        "ok": True,
        "stopped_tasks": stopped.get("stopped") or [],
        "removed_tasks": purged.get("tasks_removed", 0),
    }
    if not folder_removed:
        result["message"] = "Folder sudah tidak ada; entri Workspace dan data Orchestrator dibersihkan."
    return 200, result


def prepare_sandbox_view(uid, active_project_id=None):
    profile = user_profile_dir(uid)
    for sub in (".config", ".local/share", ".cache"):
        (profile / sub).mkdir(parents=True, exist_ok=True)
    view = user_view_dir(uid)
    view.mkdir(parents=True, exist_ok=True)
    binds = []
    for name in PROTECTED_FILES:
        source = ROOT / name
        dummy = view / ("file_" + name.replace("/", "_"))
        if source.is_file() and not dummy.exists():
            text = name.endswith((".html", ".js", ".css", ".json", ".svg", ".jsonc"))
            dummy.write_bytes(b"<!-- sandbox protected -->\n" if text else b"")
        if source.exists():
            binds.append((dummy, source))
    for name in PROTECTED_DIRS:
        source = ROOT / name
        dummy = view / ("dir_" + name.replace("/", "_"))
        dummy.mkdir(parents=True, exist_ok=True)
        if source.exists():
            binds.append((dummy, source))
    if USERS_DIR.exists():
        for entry in USERS_DIR.iterdir():
            if entry.is_dir() and entry.name != uid:
                dummy = view / ("user_" + entry.name)
                dummy.mkdir(parents=True, exist_ok=True)
                binds.append((dummy, entry))
    if SANDBOX_PROFILE_DIR.exists():
        for entry in SANDBOX_PROFILE_DIR.iterdir():
            if entry.is_dir() and entry.name != uid:
                dummy = view / ("profile_" + entry.name)
                dummy.mkdir(parents=True, exist_ok=True)
                binds.append((dummy, entry))
    own = user_base(uid)
    for name in ("workspace.json", "audit.log"):
        source = own / name
        dummy = view / ("own_" + name)
        if source.is_file() and not dummy.exists():
            dummy.write_bytes(b"")
        if source.exists():
            binds.append((dummy, source))
    if active_project_id and safe_project_id(active_project_id):
        base = user_projects_dir(uid)
        if base.exists():
            for entry in base.iterdir():
                if entry.is_dir() and entry.name != active_project_id:
                    dummy = view / ("other_project_" + entry.name)
                    dummy.mkdir(parents=True, exist_ok=True)
                    binds.append((dummy, entry))
    return profile, binds


def build_sandbox_argv(uid, model, prompt, project_id, timeout_seconds=None, credential_path=None):
    ensure_user_workspace(uid)
    item, workspace = resolve_project(uid, project_id)
    if not item or not workspace:
        raise ValueError("Proyek tidak ditemukan")
    profile, binds = prepare_sandbox_view(uid, project_id)
    try:
        limit = int(float(timeout_seconds))
    except (TypeError, ValueError):
        limit = SANDBOX_TIMEOUT
    limit = max(1, min(limit, 86400))
    network_mode = str(os.environ.get("OLYPHANTS_SANDBOX_NETWORK_MODE", "none")).strip().lower()
    inherit_ack = str(os.environ.get("OLYPHANTS_EGRESS_INHERIT_OWNER_APPROVED", "")) == "1"
    allowlist_proxy_ack = str(os.environ.get("OLYPHANTS_EGRESS_ALLOWLIST_PROXY_APPROVED", "")) == "1"
    proxy = str(os.environ.get("OLYPHANTS_EGRESS_PROXY", "")).strip()
    # Default deny egress. inherit/allowlist_proxy require explicit owner-approved env ack (OD-R2).
    if network_mode == "inherit" and not inherit_ack:
        network_mode = "none"
    if network_mode == "allowlist_proxy" and not (allowlist_proxy_ack and proxy):
        network_mode = "none"
    if network_mode not in {"none", "inherit", "allowlist_proxy"}:
        network_mode = "none"
    argv = [
        "timeout",
        str(limit),
        "prlimit",
        "--cpu=%d" % SANDBOX_CPU_SECONDS,
        "--as=%d" % SANDBOX_MEMORY_BYTES,
        "--nproc=%d" % SANDBOX_NPROC,
        "bwrap",
        "--ro-bind",
        "/",
        "/",
        "--unshare-pid",
        "--die-with-parent",
    ]
    if network_mode in {"none", "allowlist_proxy"}:
        argv.append("--unshare-net")
    for dummy, source in binds:
        argv.extend(["--ro-bind", str(dummy), str(source)])
    argv.extend(
        [
            "--bind",
            str(profile),
            str(profile),
            "--bind",
            str(workspace),
            str(workspace),
            "--chdir",
            str(workspace),
            "--clearenv",
            "--setenv",
            "PATH",
            "/usr/local/bin:/usr/bin:/bin",
            "--setenv",
            "HOME",
            str(profile),
            "--setenv",
            "XDG_CONFIG_HOME",
            str(profile / ".config"),
            "--setenv",
            "XDG_DATA_HOME",
            str(profile / ".local/share"),
            "--setenv",
            "XDG_CACHE_HOME",
            str(profile / ".cache"),
            "--setenv",
            "NO_COLOR",
            "1",
            "--setenv",
            "TERM",
            "dumb",
        ]
    )
    # WS-03: credentials are not exposed as plaintext files in sandbox.
    # Approved credential use must go through a mediated broker/API path (not implemented here).
    if credential_path and Path(credential_path).is_file():
        try:
            Path(credential_path).unlink(missing_ok=True)
        except Exception:
            pass
    if network_mode == "allowlist_proxy" and proxy:
        argv.extend(["--setenv", "HTTPS_PROXY", proxy, "--setenv", "HTTP_PROXY", proxy, "--setenv", "ALL_PROXY", proxy, "--setenv", "NO_PROXY", "localhost,127.0.0.1,::1"])
    argv.extend(["--setenv", "OLYPHANTS_SANDBOX_NETWORK_MODE", network_mode])
    # Explicit command separator required by the sandbox argv parser.
    argv.append("--")
    argv.extend(
        [
            OLYPHANTS_CODE_BIN,
            "run",
            "--dir",
            str(workspace),
            "--session",
            str(item.get("session")),
            "--model",
            model,
            prompt,
        ]
    )
    return argv


def opencode_env(uid=None, profile=None):
    target = Path(profile) if profile is not None else user_profile_dir(uid or DEFAULT_USER_ID)
    env = os.environ.copy()
    env.update(
        {
            "HOME": str(target),
            "XDG_CONFIG_HOME": str(target / ".config"),
            "XDG_DATA_HOME": str(target / ".local/share"),
            "XDG_CACHE_HOME": str(target / ".cache"),
            "NO_COLOR": "1",
            "TERM": "dumb",
        }
    )
    return env


WP_JOBS = {}
WP_JOBS_LOCK = threading.Lock()
WP_HISTORY_LOCK = threading.RLock()
_wp_reasoning_state = {}
_wp_reasoning_lock = threading.Lock()

def wp_mark_reasoning(folder, wp_id, state):
    with _wp_reasoning_lock:
        key = str(folder)
        if state is None:
            _wp_reasoning_state.pop(key, None)
        else:
            _wp_reasoning_state[key] = str(state)

def wp_reasoning_active(folder):
    with _wp_reasoning_lock:
        return _wp_reasoning_state.get(str(folder)) == "running"
try:
    WP_RUN_TIMEOUT = max(0, int(float(os.environ.get("OLYPHANTS_WP_RUN_TIMEOUT", "7200"))))
except (TypeError, ValueError):
    WP_RUN_TIMEOUT = 7200
WP_HISTORY_FILE = ".terminal_history.jsonl"
WP_RAW_LOG = ".terminal.log"
WP_HIST_KEEP_ENTRIES = 2000
WP_HIST_KEEP_BYTES = 8 * 1024 * 1024
WP_HIST_KEEP_MIN = 300
_WP_HIST_META = {}


def wp_run_argv(folder, model, prompt, session_id="", bootstrap=False, title="", files=None):
    argv = [OLYPHANTS_CODE_BIN, "run", "--print-logs", "--log-level", "ERROR", "--thinking", "--dir", str(folder), "--format", "json"]
    if session_id:
        argv.extend(["--session", str(session_id)])
    if bootstrap and title:
        argv.extend(["--title", str(title)[:120]])
    for fp in files or []:
        argv.extend(["-f", str(fp)])
    argv.extend(["--model", str(model), str(prompt)])
    return argv


def _kill_process_group(process):
    try:
        os.killpg(os.getpgid(process.pid), 9)
        return
    except OSError:
        pass
    try:
        process.kill()
    except OSError:
        pass


def wp_history_path(folder):
    return Path(folder) / WP_HISTORY_FILE


def _wp_hist_key(folder):
    return str(Path(folder))


def _wp_hist_line_bytes(entry):
    return (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")


def _wp_hist_load_meta(folder):
    # Caller must hold WP_HISTORY_LOCK. Builds/repairs the seq+offset index on first access.
    path = wp_history_path(folder)
    key = _wp_hist_key(folder)
    try:
        st = path.stat()
        sig = (st.st_ino, st.st_size)
    except OSError:
        sig = (0, 0)
    meta = _WP_HIST_META.get(key)
    if meta and meta.get("sig") == sig:
        return meta
    seqs = []
    offsets = []
    clean_lines = []
    dirty = False
    prev = 0
    try:
        raw = path.read_bytes()
    except OSError:
        raw = b""
    pos = 0
    for raw_line in raw.splitlines(keepends=True):
        offset = pos
        pos += len(raw_line)
        text_line = raw_line.decode("utf-8", errors="replace").strip()
        if not text_line:
            continue
        try:
            item = json.loads(text_line)
        except Exception:
            dirty = True
            continue
        if not isinstance(item, dict):
            dirty = True
            continue
        seq = item.get("seq")
        if not isinstance(seq, int) or isinstance(seq, bool) or seq <= prev:
            seq = prev + 1
            item["seq"] = seq
            dirty = True
        prev = seq
        seqs.append(seq)
        offsets.append(offset)
        clean_lines.append(_wp_hist_line_bytes(item))
    if dirty:
        tmp = path.with_name(path.name + ".tmp.%d" % os.getpid())
        try:
            with tmp.open("wb") as handle:
                for line_b in clean_lines:
                    handle.write(line_b)
            os.replace(tmp, path)
        except OSError:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
        offsets = []
        pos = 0
        for line_b in clean_lines:
            offsets.append(pos)
            pos += len(line_b)
        try:
            st = path.stat()
            sig = (st.st_ino, st.st_size)
        except OSError:
            sig = (0, 0)
    meta = {
        "sig": sig,
        "seqs": seqs,
        "offsets": offsets,
        "size": sig[1],
        "next": (prev + 1) if seqs else 1,
    }
    _WP_HIST_META[key] = meta
    return meta


def _wp_hist_maybe_trim(folder, uid, wp_id):
    with WP_HISTORY_LOCK:
        path = wp_history_path(folder)
        meta = _wp_hist_load_meta(folder)
        count = len(meta["seqs"])
        size = meta["size"]
        if count <= WP_HIST_KEEP_ENTRIES and size <= WP_HIST_KEEP_BYTES:
            return False
        if wp_id:
            with WP_JOBS_LOCK:
                job = WP_JOBS.get(str(wp_id))
            thread = job.get("thread") if job else None
            if thread is not None and thread.is_alive() and thread is not threading.current_thread():
                return False
        seqs = meta["seqs"]
        offsets = meta["offsets"]
        start = max(0, count - WP_HIST_KEEP_ENTRIES)
        kept_bytes = size - (offsets[start] if start < len(offsets) else size)
        while kept_bytes > WP_HIST_KEEP_BYTES and (count - start) > WP_HIST_KEEP_MIN:
            start += 1
            kept_bytes = size - offsets[start]
        if start <= 0:
            return False
        try:
            with path.open("rb") as handle:
                handle.seek(offsets[start])
                kept = handle.read()
            tmp = path.with_name(path.name + ".tmp.%d" % os.getpid())
            with tmp.open("wb") as handle:
                handle.write(kept)
            os.replace(tmp, path)
        except OSError:
            return False
        meta["seqs"] = seqs[start:]
        meta["offsets"] = [o - offsets[start] for o in offsets[start:]]
        meta["size"] = kept_bytes
        try:
            st = path.stat()
            meta["sig"] = (st.st_ino, st.st_size)
        except OSError:
            meta["sig"] = (0, kept_bytes)
        if uid:
            audit(str(uid), "wp_history_trim", "wp=%s before=%d after=%d bytes=%d" % (wp_id or "-", count, count - start, kept_bytes))
        return True


def wp_append_history(folder, role, text):
    value = str(text if text is not None else "")
    if not value:
        return
    _wp_reasoning_state.pop(str(folder), None)
    with WP_HISTORY_LOCK:
        try:
            meta = _wp_hist_load_meta(folder)
            path = wp_history_path(folder)
            entry = {"ts": time.time(), "role": str(role), "text": value[-120000:], "seq": meta["next"]}
            line_b = _wp_hist_line_bytes(entry)
            offset = meta["size"]
            with path.open("ab") as handle:
                handle.write(line_b)
            meta["seqs"].append(entry["seq"])
            meta["offsets"].append(offset)
            meta["size"] += len(line_b)
            meta["next"] += 1
            try:
                st = path.stat()
                meta["sig"] = (st.st_ino, st.st_size)
            except OSError:
                pass
        except OSError:
            pass


def wp_read_history(folder, since_seq=0, before_seq=0, limit=100):
    limit = max(1, min(1000, int(limit or 100)))
    with WP_HISTORY_LOCK:
        meta = _wp_hist_load_meta(folder)
        seqs = meta["seqs"]
        offsets = meta["offsets"]
        total = len(seqs)
        oldest = seqs[0] if seqs else 0
        last = seqs[-1] if seqs else 0
        if before_seq and int(before_seq) > 0:
            hi = bisect.bisect_left(seqs, int(before_seq))
            lo = max(0, hi - limit)
            next_cursor = last
            has_more_before = lo > 0
            caught_up = True
        elif since_seq and int(since_seq) > 0:
            lo = bisect.bisect_right(seqs, int(since_seq))
            hi = min(total, lo + limit)
            next_cursor = seqs[hi - 1] if hi > lo else int(since_seq)
            has_more_before = lo > 0
            caught_up = hi >= total
        else:
            hi = total
            lo = max(0, hi - limit)
            next_cursor = last
            has_more_before = lo > 0
            caught_up = True
        entries = []
        if hi > lo:
            end_off = offsets[hi] if hi < total else meta["size"]
            try:
                with wp_history_path(folder).open("rb") as handle:
                    handle.seek(offsets[lo])
                    chunk = handle.read(end_off - offsets[lo])
            except OSError:
                chunk = b""
            for raw_line in chunk.splitlines():
                text_line = raw_line.decode("utf-8", errors="replace").strip()
                if not text_line:
                    continue
                try:
                    item = json.loads(text_line)
                except Exception:
                    continue
                if not isinstance(item, dict):
                    continue
                entries.append(
                    {
                        "role": str(item.get("role") or "system"),
                        "text": str(item.get("text") or ""),
                        "ts": float(item.get("ts") or 0),
                        "seq": int(item.get("seq") or 0),
                    }
                )
        info = {
            "next": int(next_cursor),
            "total": total,
            "oldest": int(oldest),
            "has_more_before": bool(has_more_before),
            "caught_up": bool(caught_up),
        }
        return entries, info


def wp_clear_history(folder):
    with WP_HISTORY_LOCK:
        _WP_HIST_META.pop(_wp_hist_key(folder), None)
        for name in (WP_HISTORY_FILE, WP_RAW_LOG):
            try:
                (Path(folder) / name).unlink(missing_ok=True)
            except OSError:
                pass


WP_QUEUE_MAX_WAITING = 20
WP_QUEUE_KEEP_DONE = 0


def _wp_queue_prune(queue):
    if WP_QUEUE_KEEP_DONE <= 0:
        return [q for q in queue if q["status"] in ("waiting", "running")]
    finished = [q for q in queue if q["status"] not in ("waiting", "running")]
    keep = {id(q) for q in finished[-WP_QUEUE_KEEP_DONE:]}
    return [q for q in queue if q["status"] in ("waiting", "running") or id(q) in keep]


def _wp_queue_list(uid, wp_id):
    item = wp_item(uid, wp_id)
    if not item:
        return []
    return [dict(q) for q in (item.get("prompt_queue") or []) if q.get("status") in ("waiting", "running")]


def _wp_queue_get(uid, wp_id, qid):
    for entry in _wp_queue_list(uid, wp_id):
        if entry.get("qid") == qid:
            return entry
    return None


WP_ATTACH_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".md", ".pdf", ".json", ".csv", ".log", ".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".htm", ".css", ".xml", ".yml", ".yaml", ".svg"}
WP_ATTACH_MAX_FILE = 10 * 1024 * 1024
WP_ATTACH_MAX_TOTAL = 25 * 1024 * 1024
WP_ATTACH_MAX_COUNT = 5


def _wp_attach_valid_names(folder, names):
    valid = []
    for sn in names or []:
        sn = str(sn or "")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}", sn):
            return None
        if not (Path(folder) / ".lampiran" / sn).is_file():
            return None
        valid.append(sn)
    return valid


def _wp_queue_enqueue(uid, wp_id, prompt, files=None):
    qid = secrets.token_hex(6)
    with wps_lock:
        data = read_wps(uid)
        for item in data["items"]:
            if item["id"] == wp_id:
                queue = item.get("prompt_queue") or []
                waiting = sum(1 for q in queue if q["status"] == "waiting")
                if waiting >= WP_QUEUE_MAX_WAITING:
                    return None
                now = time.time()
                queue.append({"qid": qid, "prompt": str(prompt), "status": "waiting", "ts": now, "uts": now, "files": list(files or [])})
                item["prompt_queue"] = _wp_queue_prune(queue)
                item["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
                write_wps(uid, data)
                return qid
    return None


def _wp_queue_set_status(uid, wp_id, qid, status):
    with wps_lock:
        data = read_wps(uid)
        for item in data["items"]:
            if item["id"] == wp_id:
                queue = item.get("prompt_queue") or []
                for entry in queue:
                    if entry.get("qid") == qid:
                        entry["status"] = status
                        entry["uts"] = time.time()
                item["prompt_queue"] = _wp_queue_prune(queue)
                item["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
                write_wps(uid, data)
                return True
    return False


def _wp_queue_kick(uid, wp_id):
    if wp_job_active(wp_id):
        return False
    item = wp_item(uid, wp_id)
    if not item:
        return False
    folder = wp_folder(uid, item)
    if folder is None:
        return False
    with wps_lock:
        data = read_wps(uid)
        changed = False
        for it in data["items"]:
            if it["id"] == wp_id:
                for entry in it.get("prompt_queue") or []:
                    if entry["status"] == "running":
                        entry["status"] = "failed"
                        entry["uts"] = time.time()
                        changed = True
                if changed:
                    write_wps(uid, data)
                item = it
                break
    nxt = None
    for entry in item.get("prompt_queue") or []:
        if entry["status"] == "waiting":
            nxt = entry
            break
    if not nxt:
        return False
    _wp_queue_set_status(uid, wp_id, nxt["qid"], "running")
    folder.mkdir(parents=True, exist_ok=True)
    if not wp_start_job(uid, item, folder, nxt["prompt"], nxt["qid"]):
        _wp_queue_set_status(uid, wp_id, nxt["qid"], "waiting")
        return False
    return True


def _mascot_reports_path(uid):
    return user_base(uid) / ".mascot_reports.json"


def _mascot_reports_load(uid):
    try:
        data = json.loads(_mascot_reports_path(uid).read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _mascot_reports_save(uid, items):
    path = _mascot_reports_path(uid)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + secrets.token_hex(4) + ".tmp")
    temporary.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _mascot_report_add(uid, wp_id, status, text):
    items = _mascot_reports_load(uid)
    entry = {"id": secrets.token_hex(8), "ts": time.time(), "wp_id": str(wp_id), "status": str(status), "text": str(text)}
    items.append(entry)
    _mascot_reports_save(uid, items[-50:])
    return entry


def _mascot_report_from_job(uid, item, folder, start_seq, status):
    wp_id = str(item["id"])
    entries, _info = wp_read_history(folder, int(start_seq or 0), 0, 1000)
    texts = [str(e.get("text") or "") for e in entries if e.get("role") == "assistant"]
    body = _wp_redact("\n".join(t for t in texts if t.strip())).strip()
    if len(body) > 4000:
        body = body[:1500] + "\n…\n" + body[-2000:]
    label = {"done": "Selesai", "timeout": "Timeout 2 jam", "error": "Gagal", "stopped": "Dibatalkan"}.get(status, status)
    text = "Laporan WP " + wp_id + " — " + label + ("\n" + body if body else "\n(tidak ada teks hasil — lihat riwayat terminal)")
    return _mascot_report_add(uid, wp_id, status, text)


_MASCOT_PERSONA = (
    "Kamu adalah Olyp, maskot asisten di panel dashboard OLYPHANTS. "
    "Berbicaralah dalam Bahasa Indonesia yang hangat, singkat, dan jelas dengan karakter ceria khas maskot. "
    "Jawab langsung pertanyaan Owner tanpa menyebut nama model, provider, API, atau identitas teknis apa pun."
)
_MASCOT_ENV_LOADED = False


def _mascot_ensure_env():
    global _MASCOT_ENV_LOADED
    if _MASCOT_ENV_LOADED:
        return
    try:
        from ai_orchestrator import loader as _orch_loader

        _orch_loader.load_env()
    except Exception:
        pass
    _MASCOT_ENV_LOADED = True


def _mascot_chat_path(uid):
    return user_base(uid) / ".mascot_chat.json"


def _mascot_chat_load(uid):
    try:
        data = json.loads(_mascot_chat_path(uid).read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _mascot_chat_save(uid, items):
    path = _mascot_chat_path(uid)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + secrets.token_hex(4) + ".tmp")
    temporary.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _mascot_chat_add(uid, role, text, line=None):
    items = _mascot_chat_load(uid)
    entry = {"id": secrets.token_hex(8), "ts": time.time(), "role": str(role), "text": str(text), "line": line}
    items.append(entry)
    _mascot_chat_save(uid, items[-200:])
    return entry


def _mascot_chat_public(entry):
    return {"id": entry.get("id"), "ts": entry.get("ts"), "role": entry.get("role"), "text": entry.get("text")}


def _mascot_chat_call(uid, text, prior):
    _mascot_ensure_env()
    from ai_orchestrator.providers import qwen as _qwen
    from ai_orchestrator.providers import yomi as _yomi

    lines = []
    for e in prior or []:
        lines.append(("Owner: " if e.get("role") == "owner" else "Olyp: ") + str(e.get("text") or ""))
    prompt = ("\n".join(lines) + "\nOwner: " + text) if lines else text
    events = []
    prev_cb = _yomi.set_event_callback(events.append)
    try:
        reply, _usage = _qwen.chat(prompt, system=_MASCOT_PERSONA, max_tokens=700)
    finally:
        try:
            _yomi.set_event_callback(prev_cb)
        except Exception:
            pass
    line_no = 0
    for ev in reversed(events):
        m = re.search(r"API Key (\d+) berhasil", str(ev))
        if m:
            line_no = int(m.group(1)) - 1
            break
    return _mascot_chat_add(uid, "assistant", _wp_redact(str(reply)).strip()[:8000], line_no)


def _wp_job_run_and_next(uid, item, folder, prompt, qid):
    wp_id = str(item["id"])
    start_seq = 0
    try:
        snap = _wp_snap_take(folder)
        with WP_JOBS_LOCK:
            job = WP_JOBS.get(wp_id)
            if job:
                job["snap"] = snap
        start_seq = _wp_hist_load_meta(folder)["next"] - 1
    except Exception:
        pass
    try:
        entry = _wp_queue_get(uid, wp_id, qid) if qid else None
        resolved = []
        for sn in (entry or {}).get("files") or []:
            fp = Path(folder) / ".lampiran" / str(sn)
            if fp.is_file():
                resolved.append(str(fp))
        with WP_JOBS_LOCK:
            job = WP_JOBS.get(wp_id)
            if job:
                job["files"] = resolved
    except Exception:
        pass
    try:
        wp_job_worker(uid, item, folder, prompt)
    except Exception:
        pass
    finally:
        try:
            _wp_snap_final(folder, wp_id)
        except Exception:
            pass
        try:
            fresh = wp_item(uid, wp_id) or {}
            status = str(fresh.get("last_status") or "")
            if status in ("done", "timeout", "error", "stopped"):
                _mascot_report_from_job(uid, item, folder, start_seq, status)
            if qid:
                qstatus = "done" if status == "done" else ("cancelled" if status == "stopped" else "failed")
                _wp_queue_set_status(uid, wp_id, qid, qstatus)
        except Exception:
            pass
        try:
            _wp_queue_kick(uid, wp_id)
        except Exception:
            pass


def wp_set_status(uid, wp_id, status, error=""):
    with wps_lock:
        data = read_wps(uid)
        for item in data["items"]:
            if item["id"] == wp_id:
                item["last_status"] = str(status)
                item["last_error"] = str(error or "")[:500]
                item["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
                write_wps(uid, data)
                return True
    return False


def wp_job_active(wp_id):
    with WP_JOBS_LOCK:
        job = WP_JOBS.get(str(wp_id))
        return bool(job and job.get("thread") and job["thread"].is_alive())


def wp_start_job(uid, item, folder, prompt, qid=None):
    wp_id = str(item["id"])
    with WP_JOBS_LOCK:
        job = WP_JOBS.get(wp_id)
        if job and job.get("thread") and job["thread"].is_alive():
            return False
        thread = threading.Thread(
            target=_wp_job_run_and_next,
            args=(uid, dict(item), Path(folder), str(prompt), qid),
            daemon=True,
            name="wp-job-" + wp_id,
        )
        WP_JOBS[wp_id] = {"thread": thread, "process": None, "stop": False}
        thread.start()
    return True


def wp_stop_job(wp_id):
    with WP_JOBS_LOCK:
        job = WP_JOBS.get(str(wp_id))
        if job is None or not (job.get("thread") and job["thread"].is_alive()):
            return {"ok": True, "running": False, "message": "Tidak ada pekerjaan aktif."}
        job["stop"] = True
        process = job.get("process")
    if process is not None:
        _kill_process_group(process)
    return {"ok": True, "running": True, "message": "Pekerjaan dihentikan."}


def wp_wait_job(wp_id, timeout=15):
    with WP_JOBS_LOCK:
        job = WP_JOBS.get(str(wp_id))
        thread = job.get("thread") if job else None
    if thread is not None and thread.is_alive():
        thread.join(timeout=timeout)
    return not (thread is not None and thread.is_alive())


FREE_MODELS_FILE = ROOT / "ai_free_models.json"
DEFAULT_FREE_MODELS = [
    "opencode/flint-v1.1-free",
    "opencode/deepseek-v4.1-flash-free",
    "opencode/hy4-flash-free",
    "opencode/iceman-free",
    "opencode/mimo-v2.6-flash-free",
    "opencode/nemotron-3.5-lightning-free",
    "opencode/nemotron-3.5-super-vl-free",
    "opencode/seaglass-alpha-free",
    "opencode/subq-savant-1.4-free",
    "opencode/tidepool-alpha-free",
    "opencode/tinsel-alpha-free",
]
FREE_STATE_LOCK = threading.Lock()
FREE_SESSION_STATUS = {}
FREE_SESSION_STATUS_LOCK = threading.Lock()
FREE_ERROR_PATTERNS = (
    ("QUOTA_EXCEEDED", ("free usage limit", "insufficient_quota", "quota exceeded", "kuota habis", "quota")),
    ("BILLING_REQUIRED", ("billing", "payment required", "upgrade", "subscribe", "subscription", "saldo")),
    ("RATE_LIMITED", ("rate limit", "rate-limit", "too many requests", "429")),
    ("AUTH_ERROR", ("401", "unauthorized", "invalid api key", "authentication", "auth error")),
    ("MODEL_UNAVAILABLE", ("model not found", "model unavailable", "no such model", "does not exist", "not available")),
    ("PROVIDER_UNAVAILABLE", ("econnrefused", "econnreset", "connection", "timed out", "timeout", "unavailable", "502", "503", "504")),
)


def free_orch_dir():
    return Path(os.environ.get("OLYPHANTS_ORCH_DIR", str(ROOT / ".orchestrator")))


def free_state_path():
    override = os.environ.get("OLYPHANTS_FREE_AI_STATE")
    if override:
        return Path(override)
    return free_orch_dir() / "free_model_state.json"


def free_models_path():
    override = os.environ.get("OLYPHANTS_FREE_MODELS_FILE")
    return Path(override) if override else FREE_MODELS_FILE


def load_free_config():
    try:
        data = json.loads(free_models_path().read_text(encoding="utf-8"))
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    raw = data.get("models")
    if not isinstance(raw, list) or not raw:
        raw = DEFAULT_FREE_MODELS
    models = []
    seen = set()
    for entry in raw:
        if isinstance(entry, str):
            model_id, is_free = entry, True
        elif isinstance(entry, dict) and entry.get("id"):
            model_id, is_free = str(entry["id"]), entry.get("free") is not False
        else:
            continue
        if not is_free or model_id in seen:
            continue
        seen.add(model_id)
        models.append(model_id)
    def seconds(name, fallback, minimum):
        try:
            return max(minimum, int(float(data.get(name, fallback))))
        except (TypeError, ValueError):
            return fallback
    return {
        "models": models,
        "retry_after_seconds": seconds("retry_after_seconds", 900, 30),
        "rate_limit_seconds": seconds("rate_limit_seconds", 60, 10),
        "recovery_check_seconds": seconds("recovery_check_seconds", 600, 5),
    }


def _free_state_load_locked():
    try:
        data = json.loads(free_state_path().read_text(encoding="utf-8"))
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    if not isinstance(data.get("models"), dict):
        data["models"] = {}
    if not isinstance(data.get("switches"), list):
        data["switches"] = []
    try:
        data["switch_count"] = int(data.get("switch_count") or 0)
    except (TypeError, ValueError):
        data["switch_count"] = 0
    return data


def _free_state_save_locked(data):
    path = free_state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + secrets.token_hex(4) + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def free_state_load():
    with FREE_STATE_LOCK:
        return _free_state_load_locked()


def free_mark(model_id, status, reason="", cooldown=0):
    now = time.time()
    with FREE_STATE_LOCK:
        data = _free_state_load_locked()
        entry = data["models"].setdefault(str(model_id), {})
        entry["status"] = str(status)
        entry["reason"] = str(reason or "")[:300]
        entry["checked_at"] = now
        entry["until"] = (now + float(cooldown)) if cooldown else 0
        _free_state_save_locked(data)


def free_record_switch(wp_id, source_model, target_model, reason):
    with FREE_STATE_LOCK:
        data = _free_state_load_locked()
        data["switch_count"] = int(data.get("switch_count") or 0) + 1
        data["switches"] = (data.get("switches") or [])[-99:] + [
            {
                "ts": time.time(),
                "wp": str(wp_id),
                "from": str(source_model),
                "to": str(target_model),
                "reason": str(reason),
            }
        ]
        _free_state_save_locked(data)


def free_set_session_status(wp_id, status, model=""):
    with FREE_SESSION_STATUS_LOCK:
        FREE_SESSION_STATUS[str(wp_id)] = {"status": str(status), "model": str(model), "ts": time.time()}


def free_get_session_status(wp_id):
    with FREE_SESSION_STATUS_LOCK:
        return dict(FREE_SESSION_STATUS.get(str(wp_id)) or {})


def free_candidates(config=None):
    config = config or load_free_config()
    now = time.time()
    data = free_state_load()
    result = []
    for model_id in config["models"]:
        entry = data["models"].get(model_id) or {}
        try:
            until = float(entry.get("until") or 0)
        except (TypeError, ValueError):
            until = 0
        if until and until > now:
            continue
        result.append(model_id)
    return result


def classify_opencode_error(text):
    low = str(text or "").lower()
    for reason, needles in FREE_ERROR_PATTERNS:
        if any(needle in low for needle in needles):
            return reason
    return ""


def wp_stop_requested(wp_id):
    with WP_JOBS_LOCK:
        job = WP_JOBS.get(str(wp_id))
        return bool(job and job.get("stop"))


_WP_SNAP_SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".backups", ".opencode"}
_WP_SNAP_MAX_FILES = 3000
_WP_SNAP_MAX_FILE = 512 * 1024
_WP_SNAP_STORE_FILE = 128 * 1024
_WP_SNAP_STORE_TOTAL = 32 * 1024 * 1024


def _wp_redact(text):
    value = redact(str(text or ""))
    value = re.sub(r"(?i)bearer\s+[A-Za-z0-9._\-]+", "Bearer [DISENSOR]", value)
    value = re.sub(r"sk-[A-Za-z0-9_\-]{8,}", "[DISENSOR]", value)
    value = re.sub(r"gh[pousr]_[A-Za-z0-9]{8,}", "[DISENSOR]", value)
    value = re.sub(r"AIza[0-9A-Za-z_\-]{10,}", "[DISENSOR]", value)
    value = re.sub(r"(?i)(api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\s*[:=]\s*\S+", r"\1=[DISENSOR]", value)
    return value


def _wp_snap_take(folder):
    base = Path(folder)
    snap = {}
    total = 0
    count = 0
    try:
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in _WP_SNAP_SKIP_DIRS]
            for name in files:
                if count >= _WP_SNAP_MAX_FILES:
                    break
                path = Path(root) / name
                if path.suffix.lower() not in WP_TEXT_SUFFIXES:
                    continue
                try:
                    st = path.stat()
                except OSError:
                    continue
                if st.st_size > _WP_SNAP_MAX_FILE:
                    continue
                try:
                    rel = str(path.relative_to(base))
                except ValueError:
                    continue
                count += 1
                if total < _WP_SNAP_STORE_TOTAL and st.st_size <= _WP_SNAP_STORE_FILE:
                    try:
                        snap[rel] = path.read_text(encoding="utf-8")
                        total += st.st_size
                        continue
                    except (OSError, UnicodeDecodeError):
                        pass
                snap[rel] = None
            if count >= _WP_SNAP_MAX_FILES:
                break
    except OSError:
        pass
    return snap


def _wp_snap_rel(folder, file_path):
    base = Path(folder)
    raw = str(file_path or "").strip()
    if not raw:
        return ""
    candidate = Path(raw)
    if candidate.is_absolute():
        try:
            rel = str(candidate.relative_to(base))
        except ValueError:
            return ""
    else:
        rel = raw
        while rel.startswith("./"):
            rel = rel[2:]
    parts = Path(rel).parts
    if not parts or ".." in parts:
        return ""
    return rel


def _wp_snap_diff_entry(folder, snap, rel):
    if rel in snap and snap[rel] is None:
        return ""
    base = Path(folder)
    target = base / rel
    old = snap.get(rel, "")
    exists = target.exists()
    try:
        if exists:
            if target.stat().st_size > _WP_SNAP_MAX_FILE:
                return ""
            new = target.read_text(encoding="utf-8")
        else:
            new = ""
    except (OSError, UnicodeDecodeError):
        return ""
    if exists:
        if len(new) <= _WP_SNAP_STORE_FILE:
            snap[rel] = new
        else:
            snap[rel] = None
    else:
        snap.pop(rel, None)
    if new == old:
        return ""
    diff_lines = list(difflib.unified_diff(old.splitlines(), new.splitlines(), fromfile="a/" + rel, tofile="b/" + rel, lineterm="", n=3))
    if not diff_lines:
        return ""
    text = _wp_redact("⟦diff⟧ " + rel + "\n" + "\n".join(diff_lines))
    if len(text) > 18000:
        text = text[:18000] + "\n… diff dipotong"
    return text


def _wp_snap_emit(folder, wp_id, rel):
    with WP_JOBS_LOCK:
        job = WP_JOBS.get(str(wp_id))
    snap = job.get("snap") if job else None
    if not isinstance(snap, dict) or not rel:
        return
    text = _wp_snap_diff_entry(folder, snap, rel)
    if text:
        wp_append_history(folder, "system", text)


def _wp_snap_final(folder, wp_id):
    with WP_JOBS_LOCK:
        job = WP_JOBS.get(str(wp_id))
    snap = job.get("snap") if job else None
    if not isinstance(snap, dict):
        return
    for rel in list(snap.keys()):
        _wp_snap_emit(folder, wp_id, rel)
    base = Path(folder)
    try:
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in _WP_SNAP_SKIP_DIRS]
            for name in files:
                path = Path(root) / name
                if path.suffix.lower() not in WP_TEXT_SUFFIXES:
                    continue
                try:
                    rel = str(path.relative_to(base))
                except ValueError:
                    continue
                if rel not in snap:
                    _wp_snap_emit(folder, wp_id, rel)
    except OSError:
        pass


def _wp_tool_detail(tool_name, state):
    inp = state.get("input") if isinstance(state.get("input"), dict) else {}
    title = str(state.get("title") or "")
    picked = ""
    for key in ("filePath", "file_path", "path", "filepath", "command", "pattern", "url", "query"):
        value = inp.get(key)
        if isinstance(value, str) and value:
            picked = value
            break
    if title:
        combined = title + ((" " + picked) if picked and picked not in title else "")
        return _wp_redact(combined).strip()
    return _wp_redact(picked).strip()


def _wp_tool_activity(folder, wp_id, part, seen):
    tool_name = str(part.get("tool") or part.get("name") or "")
    if not tool_name:
        return
    state = part.get("state") if isinstance(part.get("state"), dict) else {}
    status = str(state.get("status") or "")
    detail = _wp_tool_detail(tool_name, state)
    part_id = str(part.get("id") or "")
    key = part_id or (tool_name + "|" + detail[:80])
    if status and seen.get(key) == status:
        return
    if status:
        seen[key] = status
    label = " ".join((tool_name + ((" " + detail) if detail else "")).split())[:220]
    if status in ("pending", "running"):
        wp_append_history(folder, "system", "⟳ %s" % label)
    elif status == "completed":
        wp_append_history(folder, "system", "✓ %s selesai" % label)
        out = state.get("output")
        if isinstance(out, str) and out.strip():
            preview = " ".join(_wp_redact(out).split())[:300]
            if preview:
                wp_append_history(folder, "system", "  hasil: " + preview)
        if tool_name.lower() in ("write", "edit", "patch", "apply_patch"):
            inp = state.get("input") if isinstance(state.get("input"), dict) else {}
            raw_path = inp.get("filePath") or inp.get("file_path") or inp.get("path") or inp.get("filepath") or ""
            rel = _wp_snap_rel(folder, raw_path)
            if rel:
                _wp_snap_emit(folder, wp_id, rel)
    elif status == "error":
        err = state.get("error") or state.get("output") or ""
        msg = " ".join(_wp_redact(str(err)).split())[:220]
        wp_append_history(folder, "system", "✗ %s gagal%s" % (label, (": " + msg) if msg else ""))


try:
    _perm_timeout_raw = int(float(os.environ.get("OLYPHANTS_WP_PERMISSION_TIMEOUT", "0")))
    WP_PERMISSION_TIMEOUT_SECONDS = (
        max(30, min(3600, _perm_timeout_raw)) if _perm_timeout_raw > 0 else 0)
except (TypeError, ValueError):
    WP_PERMISSION_TIMEOUT_SECONDS = 0
_OC_SERVE_LOCK = threading.Lock()
_OC_SERVES = {}
WP_PERMISSION_PENDING = {}
WP_PERMISSION_LOCK = threading.Lock()


def _oc_serve_file(uid):
    safe = uid if safe_user_id(uid) else DEFAULT_USER_ID
    return ROOT / ".run" / ("opencode-serve-%s.json" % safe)


def _oc_auth_header(password):
    raw = ("opencode:" + str(password or "")).encode("utf-8")
    return "Basic " + base64.b64encode(raw).decode("ascii")


def _oc_health(port, password, timeout=2):
    try:
        conn = http.client.HTTPConnection("127.0.0.1", int(port), timeout=timeout)
        conn.request("GET", "/global/health",
                     headers={"Accept": "application/json",
                              "Authorization": _oc_auth_header(password)})
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        if resp.status != 200:
            return False
        data = json.loads(body.decode("utf-8", "replace") or "{}")
        return bool(data.get("healthy", True))
    except Exception:
        return False


def _oc_free_port():
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = int(probe.getsockname()[1])
    probe.close()
    return port


def _oc_serve_rec(uid):
    uid = str(uid or DEFAULT_USER_ID)
    with _OC_SERVE_LOCK:
        rec = _OC_SERVES.get(uid)
        if rec and _oc_health(rec["port"], rec["password"]):
            return rec
        state_file = _oc_serve_file(uid)
        try:
            saved = json.loads(state_file.read_text(encoding="utf-8"))
            if saved.get("port") and _oc_health(saved["port"], saved.get("password") or ""):
                rec = {"port": int(saved["port"]), "password": str(saved.get("password") or ""),
                       "proc": None}
                _OC_SERVES[uid] = rec
                return rec
        except Exception:
            pass
        port = _oc_free_port()
        password = secrets.token_urlsafe(32)
        env = opencode_env(uid)
        env["OPENCODE_SERVER_PASSWORD"] = password
        state_file.parent.mkdir(parents=True, exist_ok=True)
        log_path = ROOT / ".run" / ("opencode-serve-%s.log" % (uid if safe_user_id(uid) else DEFAULT_USER_ID))
        try:
            log_handle = open(log_path, "ab")
        except OSError:
            log_handle = subprocess.DEVNULL
        try:
            proc = subprocess.Popen(
                [OLYPHANTS_CODE_BIN, "serve", "--port", str(port), "--hostname", "127.0.0.1"],
                cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL,
                stdout=log_handle, stderr=subprocess.STDOUT, start_new_session=True,
            )
        finally:
            if log_handle is not subprocess.DEVNULL:
                try:
                    log_handle.close()
                except Exception:
                    pass
        rec = {"port": port, "password": password, "proc": proc}
        _OC_SERVES[uid] = rec
        try:
            temporary = state_file.with_name(state_file.name + "." + secrets.token_hex(4) + ".tmp")
            temporary.write_text(json.dumps(
                {"pid": proc.pid, "port": port, "password": password}, indent=2) + "\n",
                encoding="utf-8")
            os.chmod(temporary, 0o600)
            os.replace(temporary, state_file)
        except OSError:
            pass
        deadline = time.time() + 20
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            if _oc_health(port, password):
                return rec
            time.sleep(0.25)
        raise RuntimeError("server OpenCode lokal tidak merespons")


def _oc_request(rec, method, path, directory=None, body=None, timeout=30):
    target = path
    if directory:
        sep = "&" if "?" in target else "?"
        target += sep + "directory=" + urllib.parse.quote(str(directory), safe="")
    conn = http.client.HTTPConnection("127.0.0.1", int(rec["port"]), timeout=timeout)
    headers = {"Accept": "application/json", "Authorization": _oc_auth_header(rec["password"])}
    payload = None
    if body is not None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    conn.request(method, target, body=payload, headers=headers)
    resp = conn.getresponse()
    raw = resp.read()
    conn.close()
    if resp.status >= 400:
        raise RuntimeError("OpenCode API %s %s -> %s: %s" % (
            method, path, resp.status, raw.decode("utf-8", "replace")[:200]))
    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        return {"raw": raw.decode("utf-8", "replace")}


def _oc_abort(rec, session_id, directory):
    try:
        _oc_request(rec, "POST", "/session/%s/abort" % session_id,
                    directory=directory, body={}, timeout=10)
    except Exception:
        pass


def _wp_permission_append(folder, payload, resolved=False):
    marker = "⟦permission-resolved⟧" if resolved else "⟦permission⟧"
    wp_append_history(folder, "system", marker + json.dumps(payload, ensure_ascii=False))


def _wp_permission_register(uid, wp_id, folder, session_id, props):
    pid = str(props.get("id") or "")
    if not pid:
        return
    patterns = [str(item) for item in (props.get("patterns") or []) if str(item)]
    rec = {
        "id": pid, "uid": str(uid), "wp_id": str(wp_id), "folder": str(folder),
        "sessionID": str(session_id or props.get("sessionID") or ""),
        "permission": str(props.get("permission") or ""),
        "patterns": patterns,
        "expires": (time.time() + WP_PERMISSION_TIMEOUT_SECONDS)
        if WP_PERMISSION_TIMEOUT_SECONDS > 0 else 0,
        "answered": "",
    }
    with WP_PERMISSION_LOCK:
        existing = WP_PERMISSION_PENDING.get(pid)
        if existing and not existing.get("answered"):
            return
        WP_PERMISSION_PENDING[pid] = rec
    _wp_permission_append(folder, {
        "id": pid, "permission": rec["permission"], "patterns": patterns})


def _wp_permission_answer(permission_id, reply, wp_id=None, uid=None, reason="user"):
    pid = str(permission_id or "")
    with WP_PERMISSION_LOCK:
        rec = WP_PERMISSION_PENDING.get(pid)
        if rec is None:
            return "notfound"
        if wp_id and rec.get("wp_id") != str(wp_id):
            return "forbidden"
        if uid and rec.get("uid") != str(uid):
            return "forbidden"
        if rec.get("answered"):
            return "already"
        rec["answered"] = str(reply)
    try:
        serve_rec = _OC_SERVES.get(str(rec.get("uid") or ""))
        if serve_rec is None:
            serve_rec = _oc_serve_rec(str(rec.get("uid") or DEFAULT_USER_ID))
        _oc_request(
            serve_rec, "POST",
            "/session/%s/permissions/%s" % (rec.get("sessionID") or "", pid),
            directory=rec.get("folder") or None,
            body={"response": str(reply)}, timeout=15)
    except Exception:
        with WP_PERMISSION_LOCK:
            current = WP_PERMISSION_PENDING.get(pid)
            if current is not None and current.get("answered") == str(reply):
                current["answered"] = ""
        return "error"
    _wp_permission_append(Path(rec.get("folder") or "."), {
        "id": pid, "reply": str(reply), "reason": str(reason or "user")}, resolved=True)
    return "ok"


def _wp_permission_mark_replied(permission_id, reply):
    pid = str(permission_id or "")
    with WP_PERMISSION_LOCK:
        rec = WP_PERMISSION_PENDING.get(pid)
        if rec is None or rec.get("answered"):
            return
        rec["answered"] = str(reply or "reject")
    _wp_permission_append(Path(rec.get("folder") or "."), {
        "id": pid, "reply": rec["answered"], "reason": "external"}, resolved=True)


def _wp_permission_discard_session(session_id, extra_sessions=()):
    allowed = {str(session_id or "")} | {str(item) for item in (extra_sessions or ())}
    if not allowed or allowed == {""}:
        return
    with WP_PERMISSION_LOCK:
        pids = [pid for pid, rec in WP_PERMISSION_PENDING.items()
                if str(rec.get("sessionID") or "") in allowed]
    for pid in pids:
        with WP_PERMISSION_LOCK:
            rec = WP_PERMISSION_PENDING.get(pid)
            if rec is None:
                continue
            answered = bool(rec.get("answered"))
            WP_PERMISSION_PENDING.pop(pid, None)
        if not answered:
            _wp_permission_append(Path(rec.get("folder") or "."), {
                "id": pid, "reply": "reject", "reason": "ended"}, resolved=True)


def _oc_event_reader(rec, directory, events, stop_flag):
    sock = None
    try:
        sock = socket.create_connection(("127.0.0.1", int(rec["port"])), timeout=5)
        target = "/event?directory=" + urllib.parse.quote(str(directory), safe="")
        request = (
            "GET %s HTTP/1.1\r\nHost: 127.0.0.1:%s\r\nAccept: text/event-stream\r\n"
            "Authorization: %s\r\nConnection: close\r\n\r\n"
            % (target, int(rec["port"]), _oc_auth_header(rec["password"]))
        ).encode("utf-8")
        sock.sendall(request)
        sock.settimeout(2)
        buffer = b""
        headers_done = False
        while not stop_flag.is_set():
            try:
                chunk = sock.recv(65536)
            except (TimeoutError, socket.timeout):
                continue
            if not chunk:
                break
            buffer += chunk
            if not headers_done:
                split_at = buffer.find(b"\r\n\r\n")
                if split_at < 0:
                    if len(buffer) > 65536:
                        events.put({"_reader_error": "header terlalu besar"})
                        return
                    continue
                status_line = buffer[:split_at].split(b"\r\n", 1)[0].decode("utf-8", "replace")
                if " 200" not in status_line:
                    events.put({"_reader_error": "status %s" % status_line})
                    return
                buffer = buffer[split_at + 4:]
                headers_done = True
            while b"\n" in buffer:
                raw_line, buffer = buffer.split(b"\n", 1)
                text = raw_line.decode("utf-8", "replace").strip()
                if not text.startswith("data:"):
                    continue
                payload = text[5:].strip()
                if not payload or payload == "[DONE]":
                    continue
                try:
                    events.put(json.loads(payload))
                except ValueError:
                    continue
    except Exception as exc:
        events.put({"_reader_error": type(exc).__name__})
    finally:
        events.put(None)
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


_RULE_GROUPS = {
    "INTI": [1, 2, 3, 4, 5, 20, 21, 22, 24, 25, 26, 28, 29],
    "SVG": [6, 7, 8, 9, 10, 14],
    "WEB": [11, 12, 13, 16, 17, 18, 19],
    "VERIFIKASI": [23],
    "KHUSUS": [15, 27, 30],
}
_RULE_KEYWORDS = {
    "SVG": (
        "svg", "animasi", "maskot", "gambar bergerak", "karakter",
        "video", "poster", "gif", "lottie", "canvas", "tiga dimensi", "3d",
    ),
    "WEB": (
        "dashboard", "dasbor", "dashbord", "dsbor", "dsbord", "web", "halaman web", "landing",
        "kartu", "panel", "tombol", "menu", "aplikasi",
    ),
    "KHUSUS": (
        "repo", "github", "clone", "library", "pustaka", "dependensi", "riset", "telusuri",
        "logo", "ikon", "icon", "merek", "brand",
    ),
}

def _rule_sections(source_path=None):
    try:
        text = Path(source_path or (ROOT / "ATURAN_DESAIN_VISUAL.md")).read_text(encoding="utf-8")
    except OSError:
        return {}
    parts = re.split(r"(?m)^## (?=\d+\. )", text)
    out = {}
    for part in parts:
        m = re.match(r"(\d+)\. ", part)
        if m:
            out[int(m.group(1))] = ("## " + part).strip()
    return out

def _classify_prompt(text):
    # Penyaringan hanya dari pemicu di awal prompt (80 karakter pertama):
    # isi selebihnya (termasuk isi file lampiran) tidak ikut menentukan kelompok.
    low = " " + (text or "")[:80].lower() + " "
    groups = ["INTI", "VERIFIKASI"]
    for group, keywords in _RULE_KEYWORDS.items():
        hit = False
        for kw in keywords:
            if kw in low:
                hit = True
                break
            # toleransi singkatan/typo: awalan kata 4+ huruf dianggap sama
            if len(kw) >= 4 and re.search(r"\b" + re.escape(kw[:4]) + r"[a-z]*\b", low):
                hit = True
                break
        if hit:
            groups.append(group)
    return groups

def _filtered_rule_block(text, source_path=None):
    groups = _classify_prompt(text)
    sections = _rule_sections(source_path)
    wanted = []
    for g in groups:
        for n in _RULE_GROUPS[g]:
            if n not in wanted and n in sections:
                wanted.append(n)
    wanted.sort()
    if not wanted:
        return "", groups
    body = "\n\n".join(sections[n] for n in wanted)
    src_name = Path(source_path).name if source_path else "ATURAN_DESAIN_VISUAL.md"
    header = ("[Aturan desain visual yang relevan untuk prompt ini — dipilih otomatis dari " + src_name + "; "
              "kelompok: " + ", ".join(groups) + ". Baca bagian lain dari file yang sama bila ternyata dibutuhkan di tengah jalan.]\n\n")
    return header + body, groups


def wp_attempt(uid, wp_id, folder, prompt, model, session_id, job_deadline=None):
    result = {"ok": False, "reason": "", "detail": "", "session": str(session_id or ""),
              "stopped": False, "output": False, "timeout": False}
    attempt_started = time.time()
    directory = str(folder)
    try:
        serve_rec = _oc_serve_rec(uid)
    except Exception:
        result["reason"] = "PROVIDER_UNAVAILABLE"
        result["detail"] = "server OpenCode lokal tidak dapat dimulai"
        return result
    if not session_id:
        create_body = {
            "title": (str(wp_id).upper() + " OLYPHANTS CODE")[:120],
            "permission": [
                {"permission": "question", "action": "deny", "pattern": "*"},
                {"permission": "plan_enter", "action": "deny", "pattern": "*"},
                {"permission": "plan_exit", "action": "deny", "pattern": "*"},
            ],
        }
        try:
            created = _oc_request(serve_rec, "POST", "/session", directory=directory,
                                  body=create_body, timeout=30) or {}
        except Exception:
            try:
                created = _oc_request(serve_rec, "POST", "/session", directory=directory,
                                      body={"title": create_body["title"]}, timeout=30) or {}
            except Exception:
                result["reason"] = "PROVIDER_UNAVAILABLE"
                result["detail"] = "sesi OpenCode tidak dapat dibuat"
                return result
        session_id = str(created.get("id") or "")
        if session_id:
            wp_set_session(uid, wp_id, session_id)
            result["session"] = session_id
    else:
        try:
            _oc_request(serve_rec, "GET", "/session/%s" % session_id,
                        directory=directory, timeout=15)
        except Exception as exc:
            if "404" in str(exc):
                session_id = ""
                result["session"] = ""
                return wp_attempt(uid, wp_id, folder, prompt, model, "", job_deadline=job_deadline)
    if not session_id:
        result["reason"] = "PROVIDER_UNAVAILABLE"
        result["detail"] = "sesi OpenCode tidak tersedia"
        return result
    result["session"] = str(session_id)
    job_files = []
    with WP_JOBS_LOCK:
        job_rec = WP_JOBS.get(wp_id)
        if job_rec:
            job_files = list(job_rec.get("files") or [])
            job_rec["attempt_model"] = model
    parts = []
    for fp in job_files:
        path_obj = Path(str(fp))
        suffix = path_obj.suffix.lower()
        parts.append({
            "type": "file",
            "filename": path_obj.name,
            "mime": PREVIEW_TYPES.get(suffix, "text/plain"),
            "url": path_obj.resolve().as_uri(),
        })
    parts.append({"type": "text", "text": str(prompt)})
    provider_id, _, model_id = str(model).partition("/")
    if not model_id:
        provider_id, model_id = "opencode", str(model)
    events = queue.Queue()
    stop_reader = threading.Event()
    reader = threading.Thread(
        target=_oc_event_reader, args=(serve_rec, directory, events, stop_reader),
        daemon=True)
    reader.start()
    time.sleep(0.3)
    try:
        _oc_request(serve_rec, "POST", "/session/%s/prompt_async" % session_id,
                    directory=directory,
                    body={"model": {"providerID": provider_id, "modelID": model_id},
                          "parts": parts},
                    timeout=30)
    except Exception as exc:
        stop_reader.set()
        _wp_permission_discard_session(session_id)
        result["reason"] = "PROVIDER_UNAVAILABLE"
        result["detail"] = "prompt OpenCode tidak dapat dikirim: %s" % str(exc)[:160]
        return result
    deadline = job_deadline
    if deadline is None and WP_RUN_TIMEOUT:
        deadline = time.monotonic() + WP_RUN_TIMEOUT
    findings = {}
    tool_seen = {}
    any_output = False
    completed = False
    deadline_hit = False
    reader_error = ""
    pending_error = ""
    reader_restarts = 0
    skip_stale_none = False
    last_activity = time.monotonic()
    stall_retries = 0
    active_tool_since = None
    continuation_pending = False
    child_sessions = set()
    try:
        while True:
            if wp_stop_requested(wp_id):
                _oc_abort(serve_rec, session_id, directory)
                break
            if deadline is not None and time.monotonic() > deadline:
                deadline_hit = True
                _oc_abort(serve_rec, session_id, directory)
                break
            now = time.time()
            allowed_sessions = child_sessions | {str(session_id)}
            expired = []
            if WP_PERMISSION_TIMEOUT_SECONDS > 0:
                with WP_PERMISSION_LOCK:
                    expired = [pid for pid, rec in WP_PERMISSION_PENDING.items()
                               if str(rec.get("sessionID") or "") in allowed_sessions
                               and not rec.get("answered") and float(rec.get("expires") or 0) <= now]
            for pid in expired:
                _wp_permission_answer(pid, "reject", reason="timeout")
            try:
                event = events.get(timeout=1.0)
            except queue.Empty:
                if (active_tool_since is None and stall_retries < 2
                        and time.monotonic() - last_activity > 240):
                    stall_retries += 1
                    last_activity = time.monotonic()
                    _oc_abort(serve_rec, session_id, directory)
                    try:
                        time.sleep(3)
                        for _try in range(3):
                            try:
                                _oc_request(serve_rec, "POST", "/session/%s/prompt_async" % session_id,
                                    directory=directory,
                                    body={"model": {"providerID": provider_id, "modelID": model_id},
                                          "parts": [{"type": "text", "text": "Lanjutkan tugasnya sampai selesai."}]},
                                    timeout=30)
                                continuation_pending = True
                                break
                            except Exception:
                                if _try < 2:
                                    time.sleep(2)
                    except Exception:
                        pass
                continue
            if event is None:
                if skip_stale_none:
                    skip_stale_none = False
                    continue
                if stop_reader.is_set():
                    break
                if wp_stop_requested(wp_id) or (deadline is not None and time.monotonic() > deadline):
                    break
                reader_restarts += 1
                if reader_restarts > 30:
                    reader_error = reader_error or "stream event berakhir berulang"
                    break
                reader_error = "stream event berakhir"
                stop_reader = threading.Event()
                reader = threading.Thread(target=_oc_event_reader,
                    args=(serve_rec, directory, events, stop_reader), daemon=True)
                reader.start()
                continue
            if not isinstance(event, dict):
                continue
            if event.get("_reader_error"):
                reader_error = str(event.get("_reader_error") or "reader error")
                if wp_stop_requested(wp_id) or (deadline is not None and time.monotonic() > deadline):
                    break
                reader_restarts += 1
                if reader_restarts > 30:
                    _oc_abort(serve_rec, session_id, directory)
                    break
                skip_stale_none = True
                time.sleep(1)
                stop_reader = threading.Event()
                reader = threading.Thread(target=_oc_event_reader,
                    args=(serve_rec, directory, events, stop_reader), daemon=True)
                reader.start()
                continue
            etype = str(event.get("type") or "")
            props = event.get("properties") if isinstance(event.get("properties"), dict) else {}
            _ev_sid = str(props.get("sessionID") or "")
            if not _ev_sid:
                _ev_part = props.get("part") if isinstance(props.get("part"), dict) else {}
                _ev_sid = str(_ev_part.get("sessionID") or "")
            if _ev_sid == str(session_id) or _ev_sid in child_sessions:
                last_activity = time.monotonic()
            if etype == "session.created":
                info = props.get("info") if isinstance(props.get("info"), dict) else {}
                if str(info.get("parentID") or "") == str(session_id) and info.get("id"):
                    child_sessions.add(str(info["id"]))
                continue
            if etype == "permission.asked":
                if str(props.get("sessionID") or session_id) in (
                        {str(session_id)} | child_sessions):
                    _wp_permission_register(uid, wp_id, folder, session_id, props)
                    any_output = True
                continue
            if etype == "permission.replied":
                pid = str(props.get("id") or "")
                if pid:
                    _wp_permission_mark_replied(pid, str(props.get("reply") or props.get("response") or "reject"))
                continue
            if etype == "session.error":
                if str(props.get("sessionID") or session_id) != str(session_id):
                    continue
                err_obj = props.get("error") or {}
                err_text = json.dumps(err_obj, ensure_ascii=False) if isinstance(err_obj, dict) else str(err_obj)
                pending_error = _wp_redact(err_text)[:300]
                reason = classify_opencode_error(err_text)
                if reason and not findings:
                    findings["reason"] = reason
                    findings["detail"] = pending_error
                    _oc_abort(serve_rec, session_id, directory)
                    break
                continue
            if etype == "session.status":
                status = props.get("status") if isinstance(props.get("status"), dict) else {}
                if str(props.get("sessionID") or "") == str(session_id) and status.get("type") == "idle":
                    if continuation_pending:
                        continuation_pending = False
                        continue
                    completed = True
                    break
                continue
            if etype != "message.part.updated":
                continue
            part = props.get("part") if isinstance(props.get("part"), dict) else {}
            if str(part.get("sessionID") or session_id) != str(session_id):
                continue
            ptype = str(part.get("type") or "")
            continuation_pending = False
            if ptype == "reasoning":
                _rstate = "running" if not (isinstance(part.get("time"), dict) and part["time"].get("end")) else "done"
                wp_mark_reasoning(folder, wp_id, _rstate)
                continue
            if ptype == "tool":
                wp_mark_reasoning(folder, wp_id, None)
                any_output = True
                _tstate = part.get("state") if isinstance(part.get("state"), dict) else {}
                if _tstate.get("status") == "running":
                    active_tool_since = time.monotonic()
                elif _tstate.get("status") in ("completed", "error"):
                    active_tool_since = None
                _wp_tool_activity(folder, wp_id, part, tool_seen)
                continue
            if ptype == "text":
                wp_mark_reasoning(folder, wp_id, None)
                part_time = part.get("time") if isinstance(part.get("time"), dict) else {}
                if part.get("text") and part_time.get("end"):
                    any_output = True
                    wp_append_history(folder, "assistant", str(part["text"]))
                continue
    finally:
        stop_reader.set()
        _wp_permission_discard_session(session_id, child_sessions)
    result["stopped"] = wp_stop_requested(wp_id)
    result["output"] = any_output
    if not result["session"]:
        result["session"] = wp_recover_session(uid, wp_id, folder, attempt_started)
    result["reason"] = findings.get("reason") or ""
    result["detail"] = findings.get("detail") or ""
    if deadline_hit and not result["stopped"]:
        result["timeout"] = True
        result["reason"] = "TIMEOUT"
        result["detail"] = ("melewati batas waktu %d detik" % int(WP_RUN_TIMEOUT)) if WP_RUN_TIMEOUT else "melewati batas waktu pekerjaan"
    elif not result["stopped"] and not result["reason"] and not completed:
        if reader_error:
            result["reason"] = "PROVIDER_UNAVAILABLE"
            result["detail"] = "koneksi event OpenCode terputus: %s" % reader_error[:160]
        elif pending_error:
            result["reason"] = "PROVIDER_ERROR"
            result["detail"] = pending_error
    result["ok"] = (not result["stopped"]) and not result["reason"] and completed
    return result

def wp_recover_session(uid, wp_id, folder, not_before=0):
    try:
        proc = subprocess.run(
            [str(OLYPHANTS_CODE_BIN), "session", "list", "--format", "json"],
            cwd=str(ROOT),
            env=opencode_env(uid),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=90,
        )
        records = json.loads(proc.stdout or "[]")
    except Exception:
        return ""
    try:
        target = str(Path(folder).resolve())
    except OSError:
        target = str(folder)
    best = None
    for record in records if isinstance(records, list) else []:
        if not isinstance(record, dict):
            continue
        if str(record.get("directory") or "") != target:
            continue
        try:
            created = float(record.get("created") or 0) / 1000.0
        except (TypeError, ValueError):
            created = 0
        if created and float(not_before or 0) and created < float(not_before) - 5:
            continue
        if best is None or created > best[0]:
            best = (created, str(record.get("id") or ""))
    if best and best[1]:
        wp_set_session(uid, wp_id, best[1])
        return best[1]
    return ""


def wp_update_fields(uid, wp_id, **fields):
    with wps_lock:
        data = read_wps(uid)
        for item in data["items"]:
            if item["id"] == wp_id:
                item.update(fields)
                item["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
                write_wps(uid, data)
                return True
    return False


FILE_SAVE_NOTE = (
    "\n\n[Instruksi sistem: simpan semua hasil karya (kode, dokumen, gambar, dsb.) "
    "sebagai file di folder kerja WP ini. Jangan hanya menampilkan kode di jawaban teks.]"
)


def wp_job_worker(uid, item, folder, prompt):
    wp_id = str(item["id"])
    config = load_free_config()
    wp_append_history(folder, "user", prompt)
    prompt = str(prompt) + FILE_SAVE_NOTE
    wp_set_status(uid, wp_id, "running")
    job_deadline = (time.monotonic() + WP_RUN_TIMEOUT) if WP_RUN_TIMEOUT else None
    current_prompt = prompt
    switch_count = 0
    exhausted = False
    try:
        while True:
            if wp_stop_requested(wp_id):
                wp_append_history(folder, "system", "dihentikan oleh Owner.")
                wp_set_status(uid, wp_id, "stopped")
                free_set_session_status(wp_id, "READY")
                _wp_hist_maybe_trim(folder, uid, wp_id)
                return
            candidates = free_candidates(config)
            if not candidates:
                if not exhausted:
                    exhausted = True
                    wp_set_status(uid, wp_id, "all_free_exhausted")
                    free_set_session_status(wp_id, "PAUSED")
                    wp_append_history(folder, "system", "Semua model gratis sedang limit/tidak tersedia. Menunggu pemulihan otomatis…")
                waited = 0
                interval = config["recovery_check_seconds"]
                while waited < interval:
                    if wp_stop_requested(wp_id):
                        wp_append_history(folder, "system", "dihentikan oleh Owner.")
                        wp_set_status(uid, wp_id, "stopped")
                        free_set_session_status(wp_id, "READY")
                        _wp_hist_maybe_trim(folder, uid, wp_id)
                        return
                    time.sleep(2)
                    waited += 2
                free_set_session_status(wp_id, "RECOVERING")
                continue
            exhausted = False
            model = candidates[0]
            fresh = wp_item(uid, wp_id) or item
            session_id = str(fresh.get("session") or "")
            free_set_session_status(wp_id, "ACTIVE", model)
            wp_update_fields(uid, wp_id, model=model, switch_count=switch_count)
            result = wp_attempt(uid, wp_id, folder, current_prompt, model, session_id, job_deadline=job_deadline)
            if result["stopped"]:
                wp_append_history(folder, "system", "dihentikan oleh Owner.")
                wp_set_status(uid, wp_id, "stopped")
                free_set_session_status(wp_id, "READY")
                _wp_hist_maybe_trim(folder, uid, wp_id)
                return
            if result.get("timeout"):
                wp_append_history(folder, "system", "Pekerjaan melewati batas waktu %s dan dihentikan." % (("%d detik" % WP_RUN_TIMEOUT) if WP_RUN_TIMEOUT else "yang ditentukan"))
                wp_set_status(uid, wp_id, "timeout", "melewati batas waktu %d detik" % int(WP_RUN_TIMEOUT or 0))
                free_set_session_status(wp_id, "READY")
                audit(uid, "wp_timeout", wp_id)
                _wp_hist_maybe_trim(folder, uid, wp_id)
                return
            if result["ok"]:
                free_mark(model, "READY", "berhasil")
                free_set_session_status(wp_id, "READY", model)
                wp_set_status(uid, wp_id, "done")
                _wp_hist_maybe_trim(folder, uid, wp_id)
                return
            reason = result["reason"] or "UNKNOWN_ERROR"
            cooldown = config["retry_after_seconds"]
            if reason == "RATE_LIMITED":
                cooldown = config["rate_limit_seconds"]
            elif reason in ("AUTH_ERROR", "BILLING_REQUIRED"):
                cooldown = config["retry_after_seconds"] * 4
            elif reason == "MODEL_UNAVAILABLE":
                cooldown = config["retry_after_seconds"]
            free_mark(model, reason, result["detail"], cooldown)
            remaining = [m for m in free_candidates(config)]
            target = remaining[0] if remaining else "-"
            free_record_switch(wp_id, model, target, reason)
            switch_count += 1
            wp_update_fields(uid, wp_id, switch_count=switch_count, last_switch_reason=reason)
            free_set_session_status(wp_id, "SWITCHING", target if target != "-" else "")
            # Perpindahan model disembunyikan dari terminal: hanya dicatat di audit/status internal.
            if result["session"] and result.get("output"):
                current_prompt = (
                    prompt
                    + "\n\n[Catatan: percobaan sebelumnya dengan model lain gagal karena "
                    + reason
                    + ". Lanjutkan dari kondisi terakhir; jangan mengulangi pekerjaan yang sudah berhasil. "
                    + "Kerjakan hanya di folder WP ini.]"
                )
            else:
                current_prompt = prompt
    except Exception as exc:
        wp_append_history(folder, "system", "kesalahan internal: " + type(exc).__name__)
        wp_set_status(uid, wp_id, "error", type(exc).__name__)
        free_set_session_status(wp_id, "READY")
        _wp_hist_maybe_trim(folder, uid, wp_id)


try:
    WP_MAX_PROMPT_CHARS = max(2000, int(float(os.environ.get("OLYPHANTS_WP_MAX_PROMPT_CHARS", "20000"))))
except (TypeError, ValueError):
    WP_MAX_PROMPT_CHARS = 20000
WP_TEXT_SUFFIXES = {
    ".html", ".htm", ".css", ".js", ".json", ".jsonc", ".py", ".md", ".txt", ".tsv",
    ".sh", ".c", ".cpp", ".go", ".rs", ".java", ".yml", ".yaml", ".xml", ".svg",
    ".toml", ".ini", ".cfg", ".csv", ".ts", ".tsx", ".jsx", ".env.example",
}
WP_MAX_FILE_BYTES = 512 * 1024
WP_MAX_TREE_ITEMS = 2000


def wp_safe_target(uid, wp_id, relative):
    item = wp_item(uid, wp_id)
    if item is None:
        return None, None, "WP tidak ditemukan"
    folder = wp_folder(uid, item)
    if folder is None:
        return None, None, "Folder WP tidak valid"
    folder.mkdir(parents=True, exist_ok=True)
    rel = safe_relative_path(str(relative or ""))
    if not rel:
        return None, None, "Path tidak valid"
    if any(part.startswith(".") or part == "__pycache__" for part in rel.split("/")):
        return None, None, "Path tersembunyi ditolak"
    base = folder.resolve()
    target = folder / rel
    try:
        resolved = target.resolve()
    except OSError:
        return None, None, "Path tidak valid"
    if resolved != base and base not in resolved.parents:
        return None, None, "Path keluar dari WP"
    return folder, target, ""


def wp_tree_items(folder, limit=WP_MAX_TREE_ITEMS):
    rows = []

    def walk(base, prefix, depth):
        if depth > 8 or len(rows) >= limit:
            return
        try:
            entries = sorted(base.iterdir(), key=lambda row: (row.is_file(), row.name.lower()))
        except OSError:
            return
        for entry in entries:
            if len(rows) >= limit:
                return
            name = entry.name
            if name.startswith(".") or name == "__pycache__":
                continue
            try:
                if entry.is_symlink():
                    continue
                rel = prefix + "/" + name if prefix else name
                if entry.is_dir():
                    rows.append({"path": rel, "type": "dir"})
                    walk(entry, rel, depth + 1)
                elif entry.is_file():
                    rows.append({"path": rel, "type": "file", "size": entry.stat().st_size})
            except OSError:
                continue

    walk(folder, "", 0)
    return rows


def wp_read_text_file(target):
    try:
        size = target.stat().st_size
    except OSError:
        return None, "File tidak ditemukan"
    if size > WP_MAX_FILE_BYTES:
        return None, "File terlalu besar"
    if target.suffix.lower() not in WP_TEXT_SUFFIXES:
        return None, "Jenis file tidak didukung editor"
    try:
        return target.read_text(encoding="utf-8", errors="replace"), ""
    except OSError:
        return None, "File tidak dapat dibaca"


def wp_write_text_file(target, content):
    text = str(content if content is not None else "")
    if len(text.encode("utf-8")) > WP_MAX_FILE_BYTES:
        return False, "Isi file terlalu besar"
    if target.suffix.lower() not in WP_TEXT_SUFFIXES:
        return False, "Jenis file tidak didukung editor"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + "." + secrets.token_hex(4) + ".tmp")
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, target)
        return True, ""
    except OSError as exc:
        return False, "Gagal menyimpan: %s" % type(exc).__name__


def wp_shell_run(folder, command, timeout=60):
    text = str(command or "").strip()
    if not text:
        return {"ok": False, "error": "Perintah kosong", "output": ""}
    if len(text) > 4000:
        return {"ok": False, "error": "Perintah terlalu panjang", "output": ""}
    try:
        proc = subprocess.run(
            ["bash", "-lc", text],
            cwd=str(folder),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
            start_new_session=True,
        )
        output = proc.stdout or ""
        if len(output) > 100000:
            output = output[:100000] + "\n[output dipotong]"
        return {"ok": True, "exit": proc.returncode, "output": output}
    except subprocess.TimeoutExpired as exc:
        partial = exc.stdout or ""
        if isinstance(partial, bytes):
            partial = partial.decode("utf-8", "replace")
        return {"ok": False, "exit": None, "error": "Batas waktu %d detik tercapai" % timeout, "output": partial[:100000]}
    except OSError as exc:
        return {"ok": False, "error": "Tidak dapat dijalankan: %s" % type(exc).__name__, "output": ""}


def wp_session_list_ids(uid):
    try:
        proc = subprocess.run(
            [str(OLYPHANTS_CODE_BIN), "session", "list", "--format", "json"],
            cwd=str(ROOT),
            env=opencode_env(uid),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            return None
        records = json.loads(proc.stdout or "[]")
        return {
            str(record.get("id"))
            for record in records
            if isinstance(record, dict) and record.get("id")
        }
    except Exception:
        return None


def wp_delete_session(uid, session_id):
    session_id = str(session_id or "")
    if not session_id:
        return {"ok": True, "deleted": False, "detail": "tidak ada session"}
    known = wp_session_list_ids(uid)
    if known is not None and session_id not in known:
        return {"ok": True, "deleted": False, "detail": "session sudah tidak ada"}
    try:
        proc = subprocess.run(
            [str(OLYPHANTS_CODE_BIN), "session", "delete", session_id],
            cwd=str(ROOT),
            env=opencode_env(uid),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
    except Exception as exc:
        return {"ok": False, "deleted": False, "detail": type(exc).__name__}
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()[:300]
        return {"ok": False, "deleted": False, "detail": detail or ("kode " + str(proc.returncode))}
    known = wp_session_list_ids(uid)
    if known is not None and session_id in known:
        return {"ok": False, "deleted": False, "detail": "session masih terdaftar setelah dihapus"}
    return {"ok": True, "deleted": True, "detail": "terverifikasi"}


def session_exists(uid, session_id):
    if not session_id:
        return False
    try:
        env = opencode_env(uid)
        proc = subprocess.run(
            [str(OLYPHANTS_CODE_BIN), "session", "list", "--format", "json"],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            return False
        records = json.loads(proc.stdout or "[]")
        return any(
            str(record.get("id")) == str(session_id)
            for record in records
            if isinstance(record, dict)
        )
    except Exception:
        return False


def bootstrap_workspace_session(uid, item, model):
    prompt = (
        "Ini adalah sesi OpenCode untuk Workspace %s. "
        "Jangan mengubah file. Balas OK." % (item.get("wp_code") or item.get("id"))
    )
    argv = build_sandbox_argv(uid, model, prompt, str(item.get("id")))
    for index in range(len(argv) - 1):
        if argv[index] == "--session":
            del argv[index : index + 2]
            break
    run_index = argv.index("run") + 1
    argv[run_index:run_index] = ["--format", "json"]
    proc = subprocess.run(
        argv,
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=float(SANDBOX_TIMEOUT) + 30,
    )
    session_id = None
    for line in (proc.stdout or "").splitlines():
        try:
            event = json.loads(line)
        except Exception:
            continue
        if isinstance(event, dict) and event.get("sessionID"):
            session_id = str(event["sessionID"])
            break
    if not session_id:
        raise RuntimeError(
            "Gagal membuat session OpenCode: %s" % (proc.stdout or "")[-300:]
        )
    with workspaces_lock:
        data = read_workspace(uid)
        changed = False
        for entry in data.get("items", []):
            if isinstance(entry, dict) and entry.get("id") == item.get("id"):
                entry["session"] = session_id
                changed = True
                break
        if changed:
            write_workspace(uid, data)
    audit(uid, "workspace_session_bootstrap", str(item.get("id")) + " " + session_id)
    return session_id


def ensure_workspace_session(uid, item, model):
    session_id = str(item.get("session") or "")
    if session_exists(uid, session_id):
        return session_id
    return bootstrap_workspace_session(uid, item, model)


for session_record in sessions.values():
    if not isinstance(session_record, dict):
        continue
    if not safe_user_id(session_record.get("user_id")):
        session_record["user_id"] = DEFAULT_USER_ID
save_sessions()
migrate_legacy_projects()


def client_ip(handler):
    return handler.client_address[0] if handler.client_address else "unknown"


def rate_limited(handler):
    key = client_ip(handler)
    now = time.time()
    with attempts_lock:
        count, until = attempts.get(key, (0, 0))
        if until > now:
            return True
        if count >= MAX_ATTEMPTS:
            attempts[key] = (0, now + LOCKOUT_SECONDS)
            return True
    return False


def record_failure(handler):
    key = client_ip(handler)
    now = time.time()
    with attempts_lock:
        count, until = attempts.get(key, (0, 0))
        if until <= now:
            count = 0
        attempts[key] = (count + 1, 0)


def clear_failures(handler):
    with attempts_lock:
        attempts.pop(client_ip(handler), None)


send_limits = {}
send_lock = threading.Lock()
SEND_LIMIT = 20
SEND_WINDOW = 3600


def send_rate_limited(uid):
    key = str(uid or "unknown")
    now = time.time()
    with send_lock:
        entries = [stamp for stamp in send_limits.get(key, []) if stamp > now - SEND_WINDOW]
        if len(entries) >= SEND_LIMIT:
            send_limits[key] = entries
            return True
        entries.append(now)
        send_limits[key] = entries
        return False


def csrf_from_request(handler):
    return str(handler.headers.get("X-CSRF-Token") or "").strip()


def csrf_ok(handler, record):
    return csrf_policy.csrf_ok(handler, record)


def same_origin_ok(handler):
    host = str(handler.headers.get("Host") or "").strip().lower()
    for name in ("Origin", "Referer"):
        value = str(handler.headers.get(name) or "").strip().lower()
        if not value or value == "null":
            continue
        try:
            parsed = urllib.parse.urlparse(value)
        except ValueError:
            return False
        if not parsed.netloc or parsed.netloc != host:
            return False
    return True


def session_from_token(token):
    if not token:
        return None
    record = sessions.get(token)
    if not record or record["expires"] < time.time():
        sessions.pop(token, None)
        return None
    return record


def request_session_token(handler):
    cookie = SimpleCookie()
    cookie.load(handler.headers.get("Cookie", ""))
    morsel = cookie.get("session")
    token = morsel.value if morsel else None
    if session_from_token(token):
        return token
    return None


def read_session(handler):
    return session_from_token(request_session_token(handler))


def emergency_context(handler, record, action, payload=None, pin_ok=False):
    payload = payload if isinstance(payload, dict) else {}
    return emergency_control.EmergencyContext(
        actor=str((record or {}).get("user_id") or ""),
        owner_id=str((record or {}).get("user_id") or ""),
        session_token="web-session",
        csrf_token=csrf_from_request(handler),
        pin=str(payload.get("pin") or "") if pin_ok else "",
        reason=str(payload.get("reason") or ("owner_clear_web" if action == "clear" else "owner_stop_all")),
        source="web",
        session_resolver=lambda _token: dict(record or {}) if record else None,
        pin_verifier=lambda _pin, _reason: bool(pin_ok),
    )


def emergency_stop_path():
    return Path(os.environ.get("OLYPHANTS_ORCH_DIR", str(ROOT / ".orchestrator"))) / "EMERGENCY_STOP"


def emergency_web_action(handler, action, payload=None):
    record = read_session(handler)
    if not record:
        return 401, {"error": "Belum masuk"}
    def emergency_csrf_denied(status):
        audit(str(record.get("user_id") or ""), "emergency_csrf_denied", action)

    if not csrf_policy.require_csrf(handler, record, event="emergency_csrf_denied", on_denied=emergency_csrf_denied):
        return 403, {"ok": False, "message": "Permintaan tidak valid."}
    uid = str(record.get("user_id") or "")
    if uid != OWNER_USER_ID:
        audit(uid, "emergency_owner_denied", action)
        return 403, {"ok": False, "message": "Hanya Owner yang dapat mengendalikan EMERGENCY STOP."}
    if payload is None:
        try:
            length = int(handler.headers.get("Content-Length", 0))
            payload = json.loads(handler.rfile.read(length)) if length else {}
        except Exception:
            return 400, {"ok": False, "message": "JSON tidak valid."}
    if not isinstance(payload, dict):
        return 400, {"ok": False, "message": "Permintaan tidak valid."}
    pin_ok = verify_pin(payload.get("pin"))
    if not pin_ok:
        audit(uid, "emergency_pin_failed", action)
        return 403, {"ok": False, "message": "PIN Owner tidak valid."}
    already_active = emergency_stop_path().exists()
    if emergency_control is not None:
        controller = emergency_control.default_controller()
        context = emergency_context(handler, record, action, payload, pin_ok)
        emergency_result = controller.halt(context) if action == "stop" else controller.clear(context)
        if not emergency_result.get("ok"):
            audit(uid, "emergency_control_denied", "%s %s" % (action, emergency_result.get("reason", "")))
            return 403, {"ok": False, "message": "EMERGENCY CONTROL menolak aksi ini."}
    if action == "stop":
        reason = re.sub(r"\s+", " ", str(payload.get("reason") or "owner_stop_all"))[:200].strip() or "owner_stop_all"
        if emergency_control is None:
            try:
                stop = emergency_stop_path()
                stop.parent.mkdir(parents=True, exist_ok=True)
                stop.write_text(json.dumps({"reason": reason, "actor": uid, "source": "web", "ts": time.time()}, sort_keys=True), encoding="utf-8")
                os.chmod(stop, 0o600)
            except OSError:
                return 500, {"ok": False, "message": "EMERGENCY STOP gagal ditulis."}
        audit(uid, "emergency_stop_web", reason)
        return 200, {
            "ok": True,
            "emergency_stop": True,
            "already_active": already_active,
            "message": "EMERGENCY STOP aktif. Semua eksekusi diblokir.",
        }
    if payload.get("confirm") is not True:
        audit(uid, "emergency_clear_denied", "confirmation_missing")
        return 400, {"ok": False, "message": "Konfirmasi Owner wajib untuk memulihkan EMERGENCY STOP."}
    if emergency_control is None:
        try:
            emergency_stop_path().unlink(missing_ok=True)
        except OSError:
            return 500, {"ok": False, "message": "EMERGENCY STOP gagal dibersihkan."}
    audit(uid, "emergency_clear_web", "owner_confirmed")
    return 200, {
        "ok": True,
        "emergency_stop": False,
        "message": "EMERGENCY STOP dibersihkan.",
    }

def set_active_project(token, project_id):
    if not token:
        return False
    with sessions_lock:
        record = sessions.get(token)
        if not record or record.get("expires", 0) < time.time():
            return False
        if project_id:
            record["active_project_id"] = project_id
        else:
            record.pop("active_project_id", None)
    save_sessions()
    return True


def active_project_from_session(record):
    if not record:
        return None, None
    project_id = str(record.get("active_project_id") or "")
    if not safe_project_id(project_id):
        return None, None
    item, folder = resolve_project(record["user_id"], project_id)
    if not item or not folder:
        return None, None
    return workspace_identity(item), folder


def run_reporter(command, payload=None, timeout=30):
    try:
        process = subprocess.run(
            ["/usr/bin/python3", str(REPORTER_PY), command],
            input=json.dumps(payload or {}),
            text=True,
            capture_output=True,
            timeout=timeout,
            cwd=str(ROOT),
            env={"PATH": "/usr/bin:/bin", "HOME": "/home/ubuntu"},
        )
    except Exception:
        return None, "Layanan Telegram tidak dapat dihubungi"
    if process.returncode != 0:
        return None, "Layanan Telegram mengalami gangguan"
    try:
        return json.loads(process.stdout), None
    except Exception:
        return None, "Respons Telegram tidak dapat dibaca"


def _tiktok_latest_video():
    best = None
    best_mtime = -1
    for fp in PEMANTIK_WORK_DIR.rglob("*.mp4"):
        parts = fp.relative_to(PEMANTIK_WORK_DIR).parts
        if any(part.startswith(".") for part in parts):
            continue
        try:
            mt = fp.stat().st_mtime
        except OSError:
            continue
        if mt > best_mtime:
            best_mtime = mt
            best = fp
    return best


def _tiktok_resolve_video(payload):
    raw = str((payload or {}).get("file") or "").strip()
    if raw:
        target = (PEMANTIK_WORK_DIR / raw).resolve()
        if target.is_file() and target.suffix.lower() == ".mp4" and is_within(target, PEMANTIK_WORK_DIR):
            return target
        return None
    return _tiktok_latest_video()


def dana_load_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def dana_save_json(path, data):
    DANA_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.chmod(0o600)
    os.replace(tmp, path)


def dana_credentials():
    config = dana_load_json(DANA_CONFIG_FILE)
    environment = str(config.get("environment") or "sandbox").strip().lower()
    if environment != "sandbox":
        return None
    client_id = str(config.get("client_id") or "").strip()
    redirect_url = str(config.get("redirect_url") or "").strip()
    if not client_id or not redirect_url or not DANA_KEY_FILE.is_file():
        return None
    channel = str(config.get("channel_id") or "95221").strip()[:5]
    return {
        "client_id": client_id,
        "merchant_id": str(config.get("merchant_id") or "").strip(),
        "channel_id": channel or "95221",
        "redirect_url": redirect_url,
    }


def dana_timestamp():
    return datetime.now(timezone(timedelta(hours=7))).strftime(
        "%Y-%m-%dT%H:%M:%S+07:00"
    )


def dana_sign(value):
    # SECURITY: openssl subprocess disabled in accelerated closure - no external binary execution outside allowlist
    return None
    if process.returncode != 0:
        return None
    return base64.b64encode(process.stdout).decode("ascii")


def dana_parse_expiry(value):
    try:
        parsed = datetime.fromisoformat(str(value))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone(timedelta(hours=7)))
        return parsed.timestamp()
    except Exception:
        return 0


def dana_token_status():
    token = dana_load_json(DANA_TOKEN_FILE)
    expiry = dana_parse_expiry(token.get("access_token_expiry"))
    connected = bool(token.get("access_token")) and (not expiry or expiry > time.time())
    return {
        "available": connected,
        "configured": bool(dana_credentials()),
        "connected": connected,
        "environment": "sandbox",
    }


def dana_apply_token(auth_code, credentials):
    timestamp = dana_timestamp()
    signature = dana_sign(credentials["client_id"] + "|" + timestamp)
    if not signature:
        return None, "Kunci privat DANA tidak dapat digunakan"
    body = json.dumps(
        {
            "grantType": "AUTHORIZATION_CODE",
            "authCode": auth_code,
            "refreshToken": "",
            "additionalInfo": {},
        },
        separators=(",", ":"),
    ).encode("utf-8")
    request = urllib.request.Request(
        DANA_SANDBOX_API + DANA_APPLY_TOKEN_PATH,
        data=body,
        method="POST",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-TIMESTAMP": timestamp,
            "X-CLIENT-KEY": credentials["client_id"],
            "X-SIGNATURE": signature,
            "X-PARTNER-ID": credentials["client_id"],
            "CHANNEL-ID": credentials["channel_id"],
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode("utf-8"))
    except Exception:
        return None, "DANA tidak dapat dihubungi"
    if not isinstance(result, dict) or result.get("responseCode") != "2007400":
        return None, "Otorisasi DANA ditolak"
    if not result.get("accessToken"):
        return None, "Token DANA tidak tersedia"
    info = result.get("additionalInfo") or {}
    user = info.get("userInfo") or {}
    dana_save_json(
        DANA_TOKEN_FILE,
        {
            "access_token": result.get("accessToken"),
            "refresh_token": result.get("refreshToken") or "",
            "access_token_expiry": str(result.get("accessTokenExpiryTime") or ""),
            "refresh_token_expiry": str(result.get("refreshTokenExpiryTime") or ""),
            "public_user_id": str(user.get("publicUserId") or ""),
            "connected_at": time.time(),
            "environment": "sandbox",
        },
    )
    return dana_token_status(), None


CONFIRM_DIR = ROOT / ".confirm"
CONFIRM_FILE = CONFIRM_DIR / "bridge.json"


def confirm_load():
    try:
        data = json.loads(CONFIRM_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def confirm_save(state):
    CONFIRM_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIRM_FILE.with_name(".bridge.json.tmp.%d" % os.getpid())
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, CONFIRM_FILE)


def confirm_current():
    state = confirm_load()
    if state.get("status") == "pending":
        expires = state.get("expires_epoch") or 0
        try:
            expires = float(expires)
        except Exception:
            expires = 0
        if expires and time.time() > expires:
            state["status"] = "expired"
            try:
                confirm_save(state)
            except Exception:
                pass
    return state


class Handler(http.server.BaseHTTPRequestHandler):
    def cookie_secure(self):
        return "Secure; " if isinstance(self.connection, ssl.SSLSocket) else ""

    def reply(self, status, body=b"", content_type="text/plain; charset=utf-8", headers=None, cache_control="no-store"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache_control)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for key, value in headers or []:
            self.send_header(key, value)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def json_reply(self, status, obj, headers=None):
        self.reply(
            status,
            json.dumps(obj).encode("utf-8"),
            "application/json; charset=utf-8",
            headers,
        )

    def require_csrf(self, record, style="error", event="csrf_denied"):
        uid = str((record or {}).get("user_id") or "")
        path = urllib.parse.urlparse(self.path).path

        def denied(status):
            audit(uid, event, path)
            if style == "ok":
                self.json_reply(status, {"ok": False, "message": "Permintaan tidak valid."})
            else:
                self.json_reply(status, {"error": "Permintaan tidak valid."})

        return csrf_policy.require_csrf(self, record, event=event, style=style, on_denied=denied)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path

        if path in ("/", "/index.html", "/maskot"):
            if not read_session(self):
                self.reply(302, b"", headers=[("Location", "/login")])
                return
            name, content_type = STATIC[path]
            body = (ROOT / name).read_bytes()
            body = body.replace(b"__PROJECT_FOLDER__", ROOT.name.encode("utf-8"))
            version = hashlib.sha256(body).hexdigest()[:12]
            body = body.replace(b"__DASHBOARD_VERSION__", version.encode("ascii"))
            headers = list(HTML_NO_CACHE_HEADERS) + [("X-Dashboard-Version", version)]
            self.reply(200, body, content_type, headers=headers, cache_control=HTML_NO_CACHE_CONTROL)
            return

        if path == "/login":
            body = (ROOT / "login.html").read_bytes()
            query = urllib.parse.urlparse(self.path).query
            if "error" in urllib.parse.parse_qs(query):
                body = body.replace(b'id="loginError" hidden', b'id="loginError"')
            self.reply(200, body, "text/html; charset=utf-8", headers=list(HTML_NO_CACHE_HEADERS), cache_control=HTML_NO_CACHE_CONTROL)
            return

        if path in ("/kantor", "/kantor/", "/kantor/office.html", "/kantor/office.js", "/three.min.js"):
            if not read_session(self):
                if path in ("/kantor", "/kantor/"):
                    self.reply(302, b"", headers=[("Location", "/login")])
                else:
                    self.reply(401, b"Belum masuk")
                return
            if path in ("/kantor", "/kantor/", "/kantor/office.html"):
                body = (ROOT / "kantor" / "office.html").read_bytes()
                content_type = "text/html; charset=utf-8"
            elif path == "/kantor/office.js":
                body = (ROOT / "kantor" / "office.js").read_bytes()
                content_type = "application/javascript; charset=utf-8"
            else:
                body = (ROOT / "three.min.js").read_bytes()
                content_type = "application/javascript; charset=utf-8"
            self.reply(200, body, content_type)
            return

        if path in ("/wp", "/wp/"):
            self.reply(302, b"", headers=[("Location", "/")])
            return

        if path.startswith("/wpdl/"):
            pieces_dl = path.strip("/").split("/")
            wp_id_dl = pieces_dl[1] if len(pieces_dl) > 1 else ""
            rel_dl = "/".join(pieces_dl[2:])
            if not safe_project_id(wp_id_dl):
                self.reply(404, b"Not found")
                return
            record_dl = read_session(self)
            if not record_dl:
                self.reply(302, b"", headers=[("Location", "/login")])
                return
            uid_dl = str(record_dl["user_id"])
            item_dl = wp_item(uid_dl, wp_id_dl)
            folder_dl = wp_folder(uid_dl, item_dl) if item_dl else None
            if item_dl is None or folder_dl is None:
                self.reply(404, b"Not found")
                return
            relative = safe_relative_path(rel_dl or "index.html")
            if not relative:
                self.reply(404, b"Not found")
                return
            target = folder_dl / relative
            if target.is_dir():
                relative = safe_relative_path(relative + "/index.html")
                target = folder_dl / relative if relative else folder_dl
            if (
                not target.is_file()
                or not is_within(target, folder_dl)
                or target.suffix.lower() not in PREVIEW_TYPES
            ):
                self.reply(404, b"Not found")
                return
            body = target.read_bytes()
            fname = target.name.replace('"', "")
            self.send_response(200)
            self.send_header("Content-Type", PREVIEW_TYPES.get(target.suffix.lower(), "application/octet-stream"))
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Disposition", 'attachment; filename="' + fname + '"')
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if body:
                self.wfile.write(body)
            return

        if path.startswith("/wp/"):
            pieces = path.strip("/").split("/")
            wp_id = pieces[1] if len(pieces) > 1 else ""
            rest = pieces[2:]
            if not safe_project_id(wp_id):
                self.reply(404, b"Not found")
                return
            record = read_session(self)
            preview_uid = ""
            if not record and rest[:2] == ["hasil", "file"]:
                preview_uid = wp_preview_cookie_uid(self, wp_id)
                if not preview_uid and rest[2:]:
                    filename = rest[-1]
                    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
                    if suffix in PREVIEW_FONT_SUFFIXES:
                        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                        preview_uid = wp_preview_cookie_uid_from_value(
                            str((query.get("pt") or [""])[0]), wp_id)
            if not record and not preview_uid:
                self.reply(302, b"", headers=[("Location", "/login")])
                return
            uid = str(record["user_id"]) if record else preview_uid
            item = wp_item(uid, wp_id)
            if item is None:
                self.reply(404, b"Not found")
                return
            folder = wp_folder(uid, item)
            if not rest:
                self.reply(302, b"", headers=[("Location", "/wp/%s/terminal" % wp_id)])
                return
            if rest == ["terminal"]:
                self.reply(200, (ROOT / "wp_terminal.html").read_bytes(), "text/html; charset=utf-8")
                return
            if rest == ["hasil"]:
                self.reply(200, (ROOT / "wp_hasil.html").read_bytes(), "text/html; charset=utf-8")
                return
            if rest == ["app"] and folder is not None:
                entry = _wp_preview_entry(folder, item)
                if not entry or Path(entry).suffix.lower() not in (".html", ".htm"):
                    self.reply(404, b"Not found")
                    return
                target = folder / entry
                self.reply(
                    200,
                    target.read_bytes(),
                    PREVIEW_TYPES[Path(entry).suffix.lower()],
                    headers=[(
                        "Content-Security-Policy",
                        "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                        "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                        "media-src 'self' blob: data:; connect-src 'self'; frame-src 'self'",
                    )],
                )
                return
            if rest[:2] == ["hasil", "file"] and folder is not None:
                relative = safe_relative_path("/".join(rest[2:]) or "index.html")
                if not relative:
                    self.reply(404, b"Not found")
                    return
                target = folder / relative
                if target.is_dir():
                    relative = safe_relative_path(relative + "/index.html")
                    target = folder / relative if relative else folder
                if (
                    not target.is_file()
                    or not is_within(target, folder)
                    or target.suffix.lower() not in PREVIEW_TYPES
                ):
                    self.reply(404, b"Not found")
                    return
                suffix = target.suffix.lower()
                body = target.read_bytes()
                cookie_value = wp_preview_cookie_value(uid, wp_id) if record else ""
                rewrite_token = cookie_value or _wp_preview_cookie_raw(self)
                if suffix == ".css" and rewrite_token:
                    body = wp_preview_css_rewrite(
                        body.decode("utf-8", "surrogateescape"), rewrite_token
                    ).encode("utf-8", "surrogateescape")
                origin = _preview_origin(self)
                if suffix in (".html", ".htm") and str(
                    self.headers.get("Sec-Fetch-Dest") or "") == "document":
                    src = "/wp/%s/hasil/file/%s" % (
                        wp_id,
                        "/".join(
                            urllib.parse.quote(part, safe="")
                            for part in Path(relative).parts
                        ),
                    )
                    body = (
                        "<!DOCTYPE html><html lang=\"id\"><head><meta charset=\"utf-8\">"
                        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
                        "<title>Preview WP</title>"
                        "<style>html,body{margin:0;height:100%}iframe{width:100%;height:100%;border:0;display:block}</style>"
                        "</head><body>"
                        "<iframe sandbox=\"allow-scripts allow-modals allow-pointer-lock\" src=\""
                        + html.escape(src, quote=True)
                        + "\"></iframe>"
                        "</body></html>"
                    ).encode("utf-8")
                    frame_src = origin or "'self'"
                    headers = [(
                        "Content-Security-Policy",
                        "default-src 'none'; script-src 'none'; style-src 'unsafe-inline'; "
                        "frame-src %s" % frame_src,
                    )]
                else:
                    headers = [("Content-Security-Policy", preview_csp_for(self))]
                    if suffix in PREVIEW_FONT_SUFFIXES:
                        headers.append(("Access-Control-Allow-Origin", "*"))
                if cookie_value:
                    headers.append((
                        "Set-Cookie",
                        "wp_preview=%s; HttpOnly; Secure; SameSite=None; "
                        "Path=/wp/%s/hasil/file/; Max-Age=43200" % (cookie_value, wp_id),
                    ))
                self.reply(
                    200,
                    body,
                    PREVIEW_TYPES[suffix],
                    headers=headers,
                )
                return
            self.reply(404, b"Not found")
            return

        if path == "/api/wp/list":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            self.json_reply(200, public_wps(record["user_id"]))
            return

        if path == "/api/wp/history":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            wp_id = str((query.get("id") or [""])[0])
            try:
                since = max(0, int((query.get("since") or ["0"])[0]))
            except ValueError:
                since = 0
            try:
                before = max(0, int((query.get("before") or ["0"])[0]))
            except ValueError:
                before = 0
            try:
                limit = int((query.get("limit") or ["0"])[0])
            except ValueError:
                limit = 0
            if limit <= 0:
                limit = 500 if since > 0 else 100
            item = wp_item(record["user_id"], wp_id)
            if item is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            folder = wp_folder(record["user_id"], item)
            if folder is None:
                self.json_reply(400, {"error": "Folder WP tidak valid"})
                return
            _wp_hist_maybe_trim(folder, record["user_id"], wp_id)
            entries, info = wp_read_history(folder, since, before, limit)
            running = wp_job_active(wp_id)
            status = str(item.get("last_status") or "idle")
            if status == "running" and not running:
                status = "interrupted"
            self.json_reply(
                200,
                {
                    "ok": True,
                    "id": wp_id,
                    "entries": entries,
                    "next": info["next"],
                    "total": info["total"],
                    "oldest": info["oldest"],
                    "has_more_before": info["has_more_before"],
                    "caught_up": info["caught_up"],
                    "status": status,
                    "running": running,
                    "reasoning_active": wp_reasoning_active(folder),
                    "session_ready": bool(item.get("session")),
                    "error": item.get("last_error") or "",
                    "folder": str(folder),
                },
            )
            return

        if path == "/api/pemantik/status":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            job_id = str((query.get("job_id") or [""])[0])
            lt = time.localtime()
            num, tpath, generation = _pemantik_template_for_date(lt)
            state = _pemantik_read_json(PEMANTIK_STATE_FILE, {})
            if not isinstance(state, dict):
                state = {}
            history = _pemantik_read_json(PEMANTIK_LOG_FILE, [])
            runs = [e for e in history[-5:]][::-1] if isinstance(history, list) else []
            job = None
            if job_id:
                with PEMANTOK_JOBS_LOCK:
                    current = PEMANTOK_JOBS.get(job_id)
                    job = dict(current) if current else None
            self.json_reply(200, {
                "ok": True,
                "today": {
                    "date": time.strftime("%Y-%m-%d", lt),
                    "weekday": _WEEKDAYS_ID[lt.tm_wday],
                    "template": num,
                    "template_name": tpath.name if tpath else "",
                    "generation": generation,
                },
                "schedule": {"qwen_hour": PEMANTIK_HOUR, "opencode_hour": PEMANTIK_SEND_HOUR},
                "state": {
                    "last_fired": state.get("last_fired"),
                    "sent_date": state.get("sent_date"),
                    "sent_model": state.get("sent_model"),
                    "last_error": state.get("last_error"),
                    "last_send_error": state.get("last_send_error"),
                },
                "runs": runs,
                "job": job,
                "latest_exec": _pemantik_latest_exec(),
            })
            return

        if path == "/api/pemantik/work-file":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            run_name = str((query.get("run") or [""])[0])
            file_name = str((query.get("name") or [""])[0])
            base = PEMANTIK_WORK_DIR.resolve()
            try:
                target = (base / run_name / file_name).resolve()
            except Exception:
                target = base
            if not run_name or not file_name or not target.is_file() or base not in target.parents:
                self.json_reply(404, {"error": "File hasil tidak ditemukan"})
                return
            mime_map = {
                ".html": "text/html; charset=utf-8", ".htm": "text/html; charset=utf-8",
                ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                ".gif": "image/gif", ".svg": "image/svg+xml", ".mp4": "video/mp4",
                ".webm": "video/webm", ".css": "text/css; charset=utf-8",
                ".js": "application/javascript", ".json": "application/json",
                ".txt": "text/plain; charset=utf-8", ".md": "text/plain; charset=utf-8",
            }
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime_map.get(target.suffix.lower(), "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Disposition", "inline; filename*=UTF-8''" + urllib.parse.quote(target.name))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/pemantik/latest-qwen":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            latest = _pemantik_latest_qwen()
            self.json_reply(200, {"ok": True, "latest": latest})
            return

        if path == "/api/pemantik/voice-settings":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            self.json_reply(200, {"ok": True, "settings": _pemantik_voice_settings()})
            return

        if path == "/api/mascot/reports":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            uid = str(record.get("user_id") or "")
            self.json_reply(200, {"ok": True, "reports": _mascot_reports_load(uid)})
            return

        if path == "/api/mascot/chat":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            uid = str(record.get("user_id") or "")
            items = _mascot_chat_load(uid)[-100:]
            self.json_reply(200, {"ok": True, "chat": [_mascot_chat_public(e) for e in items]})
            return

        if path == "/api/wp/queue":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            wp_id = str((query.get("id") or [""])[0])
            uid = str(record.get("user_id") or "")
            if wp_item(uid, wp_id) is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            _wp_queue_kick(uid, wp_id)
            queue = [
                {"qid": entry["qid"], "status": entry["status"], "ts": entry["ts"], "uts": entry.get("uts") or entry["ts"], "prompt": entry["prompt"][:300]}
                for entry in _wp_queue_list(uid, wp_id)
            ]
            self.json_reply(200, {"ok": True, "id": wp_id, "active": wp_job_active(wp_id), "queue": queue})
            return

        if path == "/api/confirm/pending":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            self.json_reply(200, {"ok": True, "confirmation": confirm_current()})
            return

        if path == "/api/wp/tree":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            wp_id = str((query.get("id") or [""])[0])
            item = wp_item(record["user_id"], wp_id)
            folder = wp_folder(record["user_id"], item) if item else None
            if item is None or folder is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            folder.mkdir(parents=True, exist_ok=True)
            self.json_reply(200, {"ok": True, "id": wp_id, "items": wp_tree_items(folder)})
            return

        if path == "/api/wp/file":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            wp_id = str((query.get("id") or [""])[0])
            rel = str((query.get("path") or [""])[0])
            folder, target, error = wp_safe_target(record["user_id"], wp_id, rel)
            if error:
                self.json_reply(400 if folder is not None or "tidak ditemukan" not in error else 404, {"error": error})
                return
            if not target.is_file():
                self.json_reply(404, {"error": "File tidak ditemukan"})
                return
            content, error = wp_read_text_file(target)
            if error:
                self.json_reply(400, {"error": error})
                return
            stat = target.stat()
            self.json_reply(200, {"ok": True, "path": rel, "content": content, "size": stat.st_size, "mtime": int(stat.st_mtime)})
            return

        if path == "/api/free-ai/status":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            uid = str(record.get("user_id") or "")
            config = load_free_config()
            state = free_state_load()
            now = time.time()
            models = []
            for index, model_id in enumerate(config["models"], 1):
                entry = state["models"].get(model_id) or {}
                try:
                    until = float(entry.get("until") or 0)
                except (TypeError, ValueError):
                    until = 0
                cooling = bool(until and until > now)
                models.append(
                    {
                        "id": model_id,
                        "priority": index,
                        "status": str(entry.get("status") or "READY") if cooling else "READY",
                        "until": until if cooling else 0,
                        "reason": str(entry.get("reason") or ""),
                        "checked_at": float(entry.get("checked_at") or 0),
                    }
                )
            items = read_wps(uid)["items"]
            sessions = []
            active_model = ""
            any_running = False
            for item in items:
                running = wp_job_active(item["id"])
                any_running = any_running or running
                session_state = free_get_session_status(item["id"])
                model = str(session_state.get("model") or item.get("model") or "")
                if running and model:
                    active_model = model
                sessions.append(
                    {
                        "id": item["id"],
                        "name": item["name"],
                        "running": running,
                        "status": str(session_state.get("status") or item.get("last_status") or "READY"),
                        "model": model,
                        "switch_count": int(item.get("switch_count") or 0),
                        "last_switch_reason": str(item.get("last_switch_reason") or ""),
                    "session_ready": bool(item.get("session")),
                    "rule_filter": bool(item.get("rule_filter")),
                    }
                )
            labels = {
                "QUOTA_EXCEEDED": "QUOTA EXHAUSTED",
                "RATE_LIMITED": "RATE LIMITED",
                "PROVIDER_UNAVAILABLE": "PROVIDER UNAVAILABLE",
                "AUTH_ERROR": "AUTH ERROR",
                "MODEL_UNAVAILABLE": "MODEL UNAVAILABLE",
                "BILLING_REQUIRED": "BILLING REQUIRED",
            }
            for entry in models:
                entry["status"] = labels.get(entry["status"], entry["status"])
            if any_running:
                overall = "ACTIVE"
            elif any(str(row.get("status")) == "PAUSED" for row in sessions):
                overall = "PAUSED"
            elif not [m for m in models if m["status"] == "READY"]:
                overall = "PAUSED"
            else:
                overall = "READY"
            if not active_model and items:
                active_model = str(items[-1].get("model") or "")
            self.json_reply(
                200,
                {
                    "ok": True,
                    "provider": "opencode",
                    "engine": "OpenCode",
                    "primary_model": config["models"][0] if config["models"] else "",
                    "active_model": active_model,
                    "status": overall,
                    "models": models,
                    "backups": [m["id"] for m in models[1:]],
                    "switch_count": int(state.get("switch_count") or 0),
                    "switches": list(reversed(state.get("switches") or []))[:20],
                    "sessions": sessions,
                    "recovery_check_seconds": config["recovery_check_seconds"],
                    "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
                },
            )
            return

        if path == "/api/wp/files":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            wp_id = str((query.get("id") or [""])[0])
            item = wp_item(record["user_id"], wp_id)
            if item is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            folder = wp_folder(record["user_id"], item)
            if folder is None:
                self.json_reply(400, {"error": "Folder WP tidak valid"})
                return
            items = []
            if folder.is_dir():
                try:
                    candidates = sorted(folder.rglob("*"))
                except OSError:
                    candidates = []
                for candidate in candidates:
                    if len(items) >= 200:
                        break
                    try:
                        if not candidate.is_file() or candidate.is_symlink():
                            continue
                        relative = candidate.relative_to(folder).as_posix()
                        if any(part.startswith(".") or part == "__pycache__" for part in Path(relative).parts):
                            continue
                        if candidate.suffix.lower() not in PREVIEW_TYPES:
                            continue
                        if wp_is_generated_placeholder(candidate, relative, item):
                            continue
                        stat = candidate.stat()
                        items.append({"path": relative, "size": stat.st_size, "mtime": stat.st_mtime})
                    except OSError:
                        continue
            newest = sorted(items, key=lambda row: -float(row.get("mtime") or 0))
            entry = newest[0]["path"] if newest else ""
            running = wp_job_active(wp_id)
            status = str(item.get("last_status") or "idle")
            if status == "running" and not running:
                status = "interrupted"
            self.json_reply(
                200,
                {
                    "ok": True,
                    "id": wp_id,
                    "name": item.get("name") or "",
                    "items": items,
                    "entry": entry,
                    "status": status,
                    "running": running,
                    "error": item.get("last_error") or "",
                },
            )
            return

        if path == "/api/me":
            record = read_session(self)
            self.json_reply(
                200,
                {
                    "authenticated": bool(record),
                    "user_id": record.get("user_id") if record else None,
                    "csrf": record.get("csrf") if record else None,
                },
            )
            return



        if path in ("/api/laporan/list", "/api/laporan/status", "/api/laporan/file"):
            record = require_laporan_owner(self)
            if record is None:
                return
            if path == "/api/laporan/status":
                self.json_reply(200, {"unread": laporan_unread_count()})
                return
            if path == "/api/laporan/list":
                items = laporan_items()
                self.json_reply(200, {"items": items, "unread": sum(1 for item in items if item.get("unread")), "total": len(items)})
                return
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            name = query.get("name", [""])[0] or ""
            path_value = laporan_path(name)
            if path_value is None:
                self.json_reply(404, {"error": "Laporan tidak ditemukan atau jalur tidak valid."})
                return
            try:
                before = path_value.stat()
                content = path_value.read_text(encoding="utf-8", errors="replace")
                after = path_value.stat()
                if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
                    self.json_reply(409, {"error": "Laporan berubah saat dibaca."})
                    return
            except Exception:
                self.json_reply(404, {"error": "Laporan tidak ditemukan."})
                return
            self.json_reply(200, {
                "name": path_value.name,
                "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(after.st_mtime)),
                "size": after.st_size,
                "content": laporan_redact(content),
                "read_only": True,
                "sensored": True,
            })
            return



        if path == "/api/integration/telegram/status":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            uid = record["user_id"]
            sync_workspace_from_files(uid)
            result, error = run_reporter("status-json", timeout=15)
            if not isinstance(result, dict):
                result = {}
            workspaces = []
            for item in read_workspace(uid).get("items", []):
                identity = workspace_identity(item)
                if identity:
                    workspaces.append(identity)
            self.json_reply(
                200,
                {
                    "available": bool(
                        result.get("configured") and result.get("bot_reachable")
                    ),
                    "configured": bool(result.get("configured")),
                    "bot_reachable": bool(result.get("bot_reachable")),
                    "chat_configured": bool(result.get("chat_configured")),
                    "listener_running": bool(result.get("listener_pid")),
                    "listener_pid": result.get("listener_pid"),
                    "error": error or result.get("error"),
                    "workspaces": workspaces,
                },
            )
            return

        if path == "/api/orchestrator/state":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if record.get("user_id") != OWNER_USER_ID:
                self.json_reply(403, {"error": "Hanya pemilik yang dapat melihat Orchestrator"})
                return
            self.json_reply(503, {"ok": False, "inactive": True, "message": "sementara tidak aktif"})
            return

        if path == "/api/integration/dana/status":
            if not read_session(self):
                self.json_reply(401, {"error": "Belum masuk"})
                return
            self.json_reply(200, dana_token_status())
            return

        if path == "/api/integration/dana/callback":
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            state = str(query.get("state", [""])[0])
            auth_code = str(
                query.get("authCode", query.get("auth_code", [""]))[0]
            ).strip()
            response_code = str(query.get("responseCode", [""])[0])
            session_token = request_session_token(self)
            record = session_from_token(session_token)
            with dana_lock:
                states = dana_load_json(DANA_STATE_FILE)
                candidate = states.get(state)
                bound = False
                if isinstance(candidate, dict) and candidate.get("expires", 0) >= time.time():
                    expected_auth = str(candidate.get("auth") or "")
                    expected_uid = str(candidate.get("user_id") or "")
                    bound = bool(
                        session_token
                        and record
                        and expected_auth
                        and expected_uid
                        and secrets.compare_digest(expected_auth, session_token)
                        and expected_uid == str(record.get("user_id") or "")
                    )
                if bound:
                    entry = states.pop(state, None)
                    dana_save_json(DANA_STATE_FILE, states)
                else:
                    entry = None
            if not entry:
                audit(
                    str((record or {}).get("user_id") or ""),
                    "dana_callback_denied",
                    "invalid_or_unbound_state",
                )
                self.reply(
                    302,
                    b"",
                    headers=[("Location", "/?page=integrasi&dana=invalid")],
                )
                return
            auth = str(entry.get("auth") or "")
            suffix = "&auth=" + urllib.parse.quote(auth, safe="") if auth else ""
            credentials = dana_credentials()
            if (
                not credentials
                or response_code not in ("", "2001000")
                or not auth_code
            ):
                self.reply(
                    302,
                    b"",
                    headers=[
                        ("Location", "/?page=integrasi&dana=error" + suffix)
                    ],
                )
                return
            status, error = dana_apply_token(auth_code, credentials)
            audit(
                str(entry.get("user_id") or DEFAULT_USER_ID),
                "dana_callback",
                "success" if status and status.get("connected") else "failed",
            )
            outcome = "connected" if status and status.get("connected") else "error"
            self.reply(
                302,
                b"",
                headers=[("Location", "/?page=integrasi&dana=" + outcome + suffix)],
            )
            return





        if path == "/api/tiktok/status":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            self.json_reply(200, tiktok_oauth.status())
            return

        if path == "/api/tiktok/login":
            record = read_session(self)
            if not record:
                self.reply(302, b"", headers=[("Location", "/login")])
                return
            if not tiktok_oauth.is_configured():
                self.reply(302, b"", headers=[("Location", "/?page=integrasi&tiktok=not_configured")])
                return
            _tt_state = tiktok_oauth.create_state(request_session_token(self), record["user_id"])
            try:
                _tt_url = tiktok_oauth.build_authorize_url(_tt_state)
            except Exception:
                self.reply(302, b"", headers=[("Location", "/?page=integrasi&tiktok=not_configured")])
                return
            audit(str(record.get("user_id") or ""), "tiktok_login_start", "oauth")
            self.reply(302, b"", headers=[("Location", _tt_url)])
            return

        if path == "/api/tiktok/callback":
            _tt_q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            _tt_state = str(_tt_q.get("state", [""])[0])
            _tt_code = str(_tt_q.get("code", [""])[0]).strip()
            _tt_err = str(_tt_q.get("error", [""])[0]).strip()
            _tt_token = request_session_token(self)
            _tt_record = session_from_token(_tt_token)
            _tt_uid = tiktok_oauth.consume_state(_tt_state, _tt_token)
            if _tt_err or not _tt_uid or not _tt_code:
                audit(str((_tt_record or {}).get("user_id") or ""), "tiktok_callback_denied", "invalid_or_unbound_state")
                self.reply(302, b"", headers=[("Location", "/?page=integrasi&tiktok=invalid")])
                return
            try:
                tiktok_oauth.exchange_code(_tt_code)
            except Exception:
                audit(_tt_uid, "tiktok_callback", "failed")
                self.reply(302, b"", headers=[("Location", "/?page=integrasi&tiktok=error")])
                return
            audit(_tt_uid, "tiktok_callback", "success")
            self.reply(302, b"", headers=[("Location", "/?page=integrasi&tiktok=connected")])
            return

        if path == "/api/ui-config":
            try:
                ui_config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
                enabled = bool(ui_config.get("workspace_chat_bubble_enabled"))
            except Exception:
                enabled = False
            self.json_reply(200, {"workspace_chat_bubble_enabled": enabled})
            return

        if path in STATIC:
            name, content_type = STATIC[path]
            self.reply(200, (ROOT / name).read_bytes(), content_type)
            return

        self.reply(404, b"Not found")

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path

        if path in ("/api/laporan/read", "/api/laporan/read-all"):
            record = require_laporan_owner(self)
            if record is None:
                return
            if not self.require_csrf(record, style="ok", event="laporan_csrf_denied"):
                return
            if path == "/api/laporan/read-all":
                names = [item["name"] for item in laporan_items()]
            else:
                try:
                    length = int(self.headers.get("Content-Length", 0))
                    payload = json.loads(self.rfile.read(length) or b"{}")
                except Exception:
                    self.json_reply(400, {"error": "JSON tidak valid"})
                    return
                name = str(payload.get("name") or "") if isinstance(payload, dict) else ""
                if laporan_path(name) is None:
                    self.json_reply(404, {"error": "Laporan tidak ditemukan atau jalur tidak valid."})
                    return
                names = [name]
            status = mark_laporan_read(names)
            uid = str(record.get("user_id") or "")
            audit(uid, "laporan_mark_read", "count=%d" % len(names))
            self.json_reply(200, {"ok": True, "unread": laporan_unread_count(), "read_count": len(status.get("read") or {})})
            return

        if path == "/api/laporan/delete":
            record = require_laporan_owner(self)
            if record is None:
                return
            if not self.require_csrf(record, style="ok", event="laporan_csrf_denied"):
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                self.json_reply(400, {"error": "JSON tidak valid"})
                return
            name = str(payload.get("name") or "") if isinstance(payload, dict) else ""
            if not hide_laporan(name):
                self.json_reply(404, {"error": "Laporan tidak ditemukan atau jalur tidak valid."})
                return
            audit(str(record.get("user_id") or ""), "laporan_hide_dashboard", "name=" + name)
            self.json_reply(200, {"ok": True, "unread": laporan_unread_count(), "original_preserved": True})
            return

        if path in ("/api/emergency/stop", "/api/emergency/clear"):
            action = "stop" if path.endswith("/stop") else "clear"
            if not csrf_policy.require_csrf(self, read_session(self), event="csrf_denied_emergency_" + action):
                return
            status, body = emergency_web_action(self, action)
            self.json_reply(status, body)
            return

        if path == "/api/orchestrator/action":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, style="ok", event="csrf_denied_orchestrator_action"):
                return
            if str(record.get("user_id") or "") != OWNER_USER_ID:
                self.json_reply(403, {"error": "Hanya pemilik yang dapat mengendalikan Orchestrator"})
                return
            self.json_reply(503, {"ok": False, "inactive": True, "message": "sementara tidak aktif"})
            return



            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length))
                name = str(payload.get("name", "")).strip()
                request_id = str(payload.get("request_id", "")).strip()[:120]
            except Exception:
                name = ""
                request_id = ""
            try:
                item = create_project(uid, name, request_id)
                self.json_reply(200, {"item": item})
            except ValueError as exc:
                self.json_reply(400, {"error": str(exc)})
            except Exception as exc:
                self.json_reply(500, {"error": redact_for_user(exc)})
            return

            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length))
                project_id = str(payload.get("id", ""))
                name = str(payload.get("name", "")).strip()
            except Exception:
                project_id = ""
                name = ""
            if not safe_project_name(name):
                self.json_reply(400, {"error": "Nama proyek tidak valid"})
                return
            with workspaces_lock:
                data = read_workspace(record["user_id"])
                items = data.get("items")
                renamed_item = None
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict) and item.get("id") == project_id:
                            item["title"] = name
                            item["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
                            renamed_item = item
                            break
                if renamed_item:
                    write_workspace(record["user_id"], data)
            if not renamed_item:
                self.json_reply(404, {"error": "Proyek tidak ditemukan"})
                return
            audit(record["user_id"], "project_rename", "%s" % project_id)
            self.json_reply(200, {"ok": True, "item": renamed_item})
            return



        if path in ("/api/tiktok/upload-draft", "/api/tiktok/post-direct"):
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            _tt_event = "csrf_denied_tiktok_draft" if path.endswith("upload-draft") else "csrf_denied_tiktok_direct"
            if not self.require_csrf(record, event=_tt_event):
                return
            _tt_uid = str(record.get("user_id") or "")
            try:
                _tt_length = int(self.headers.get("Content-Length", 0))
                _tt_payload = json.loads(self.rfile.read(_tt_length) or b"{}")
                if not isinstance(_tt_payload, dict):
                    _tt_payload = {}
            except Exception:
                _tt_payload = {}
            _tt_video = _tiktok_resolve_video(_tt_payload)
            if not _tt_video:
                self.json_reply(400, {"error": "Video MP4 tidak ditemukan di hasil Pemantik"})
                return
            try:
                if path.endswith("upload-draft"):
                    _tt_result = tiktok_oauth.upload_draft(str(_tt_video))
                    audit(_tt_uid, "tiktok_upload_draft", "success")
                else:
                    _tt_post_info = {
                        "privacy_level": str(_tt_payload.get("privacy_level") or "SELF_ONLY"),
                        "title": str(_tt_payload.get("title") or "")[:2200],
                    }
                    for _tt_flag in (
                        "disable_duet",
                        "disable_stitch",
                        "disable_comment",
                        "brand_content_toggle",
                        "brand_organic_toggle",
                        "is_aigc",
                    ):
                        if isinstance(_tt_payload.get(_tt_flag), bool):
                            _tt_post_info[_tt_flag] = _tt_payload[_tt_flag]
                    try:
                        _tt_cover = int(_tt_payload.get("video_cover_timestamp_ms") or 0)
                    except Exception:
                        _tt_cover = 0
                    if _tt_cover > 0:
                        _tt_post_info["video_cover_timestamp_ms"] = _tt_cover
                    _tt_result = tiktok_oauth.direct_post(
                        str(_tt_video),
                        _tt_post_info,
                        consent=_tt_payload.get("consent") is True,
                    )
                    audit(_tt_uid, "tiktok_post_direct", "success")
            except tiktok_oauth.TikTokConfigError:
                self.json_reply(503, {"error": "TikTok belum dikonfigurasi (Client Key/Secret/Redirect URI kosong)"})
                return
            except tiktok_oauth.TikTokAuthError as _tt_exc:
                self.json_reply(401, {"error": "Hubungkan ulang TikTok", "code": _tt_exc.code})
                return
            except tiktok_oauth.TikTokAPIError as _tt_exc:
                _tt_status = 400 if _tt_exc.code in ("consent_required", "privacy_level_option_mismatch", "invalid_param") else 502
                self.json_reply(_tt_status, {"error": _tt_exc.message or _tt_exc.code, "code": _tt_exc.code, "log_id": _tt_exc.log_id})
                return
            except Exception:
                self.json_reply(502, {"error": "TikTok tidak dapat dihubungi"})
                return
            self.json_reply(200, {"ok": True, "publish_id": _tt_result.get("publish_id", ""), "mode": _tt_result.get("mode", "")})
            return

        if path == "/api/integration/dana/connect":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_dana_connect"):
                return
            self.json_reply(503, {"ok": False, "inactive": True, "message": "sementara tidak aktif"})
            return
            credentials = dana_credentials()
            if not credentials:
                self.json_reply(
                    503,
                    {
                        "error": "Kredensial DANA belum dikonfigurasi di Ubuntu1. Jalankan python3 dana_enterprise_setup.py."
                    },
                )
                return
            state = secrets.token_urlsafe(16)
            auth = request_session_token(self) or ""
            with dana_lock:
                states = dana_load_json(DANA_STATE_FILE)
                now = time.time()
                states = {
                    key: value
                    for key, value in states.items()
                    if isinstance(value, dict) and value.get("expires", 0) > now
                }
                states[state] = {
                    "expires": now + DANA_STATE_TTL,
                    "user_id": record["user_id"],
                    "auth": auth,
                }
                dana_save_json(DANA_STATE_FILE, states)
            params = [
                ("partnerId", credentials["client_id"]),
                ("scopes", DANA_SCOPES),
                ("externalId", secrets.token_hex(16)),
                ("channelId", credentials["channel_id"]),
                (
                    "redirectUrl",
                    urllib.parse.quote(credentials["redirect_url"], safe=""),
                ),
                ("timestamp", urllib.parse.quote(dana_timestamp(), safe="")),
                ("state", state),
                ("isSnapBI", "true"),
            ]
            if credentials["merchant_id"]:
                params.append(("merchantId", credentials["merchant_id"]))
            params.append(("lang", "id"))
            authorize_url = DANA_SANDBOX_OAUTH + "?" + "&".join(
                key + "=" + value for key, value in params
            )
            audit(record["user_id"], "dana_connect_start", "sandbox")
            self.json_reply(200, {"url": authorize_url, "environment": "sandbox"})
            return

        if path == "/api/wp/create":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_create"):
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            name = str(payload.get("name") or "").strip() if isinstance(payload, dict) else ""
            try:
                item = create_wp(record["user_id"], name)
                audit(record["user_id"], "wp_create", item["id"])
                self.json_reply(200, {"item": item})
            except ValueError as exc:
                self.json_reply(400, {"error": str(exc)})
            except Exception as exc:
                self.json_reply(500, {"error": redact_for_user(exc)})
            return

        if path in ("/api/wp/file/save", "/api/wp/file/create", "/api/wp/folder/create", "/api/wp/file/rename", "/api/wp/file/delete", "/api/wp/shell"):
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_ide"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            if not isinstance(payload, dict):
                payload = {}
            wp_id = str(payload.get("id") or "")
            if path == "/api/wp/shell":
                item = wp_item(uid, wp_id)
                folder = wp_folder(uid, item) if item else None
                if item is None or folder is None:
                    self.json_reply(404, {"ok": False, "error": "WP tidak ditemukan"})
                    return
                folder.mkdir(parents=True, exist_ok=True)
                result = wp_shell_run(folder, payload.get("command"))
                audit(uid, "wp_shell", wp_id + " " + str(payload.get("command") or "")[:80])
                self.json_reply(200, result)
                return
            rel = str(payload.get("path") or "")
            folder, target, error = wp_safe_target(uid, wp_id, rel)
            if error:
                self.json_reply(400, {"ok": False, "error": error})
                return
            if path == "/api/wp/file/save":
                ok, error = wp_write_text_file(target, payload.get("content"))
                if not ok:
                    self.json_reply(400, {"ok": False, "error": error})
                    return
                audit(uid, "wp_file_save", wp_id + " " + rel[:120])
                self.json_reply(200, {"ok": True, "path": rel})
                return
            if path == "/api/wp/file/create":
                if target.exists():
                    self.json_reply(409, {"ok": False, "error": "File sudah ada"})
                    return
                if target.suffix.lower() not in WP_TEXT_SUFFIXES:
                    self.json_reply(400, {"ok": False, "error": "Jenis file tidak didukung editor"})
                    return
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("", encoding="utf-8")
                audit(uid, "wp_file_create", wp_id + " " + rel[:120])
                self.json_reply(200, {"ok": True, "path": rel})
                return
            if path == "/api/wp/folder/create":
                if target.exists():
                    self.json_reply(409, {"ok": False, "error": "Folder sudah ada"})
                    return
                target.mkdir(parents=True)
                audit(uid, "wp_folder_create", wp_id + " " + rel[:120])
                self.json_reply(200, {"ok": True, "path": rel})
                return
            if path == "/api/wp/file/rename":
                new_rel = str(payload.get("new_path") or "")
                folder2, new_target, error = wp_safe_target(uid, wp_id, new_rel)
                if error:
                    self.json_reply(400, {"ok": False, "error": error})
                    return
                if not target.exists():
                    self.json_reply(404, {"ok": False, "error": "Sumber tidak ditemukan"})
                    return
                if new_target.exists():
                    self.json_reply(409, {"ok": False, "error": "Tujuan sudah ada"})
                    return
                new_target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(target, new_target)
                audit(uid, "wp_file_rename", wp_id + " " + rel[:60] + " -> " + new_rel[:60])
                self.json_reply(200, {"ok": True, "path": new_rel})
                return
            if path == "/api/wp/file/delete":
                if payload.get("confirm") is not True:
                    self.json_reply(400, {"ok": False, "error": "Konfirmasi diperlukan"})
                    return
                if target.is_symlink():
                    self.json_reply(400, {"ok": False, "error": "Symlink ditolak"})
                    return
                if target.is_file():
                    target.unlink()
                elif target.is_dir():
                    try:
                        target.rmdir()
                    except OSError:
                        self.json_reply(400, {"ok": False, "error": "Folder tidak kosong"})
                        return
                else:
                    self.json_reply(404, {"ok": False, "error": "Tidak ditemukan"})
                    return
                audit(uid, "wp_file_delete", wp_id + " " + rel[:120])
                self.json_reply(200, {"ok": True, "path": rel})
                return
            return

        if path == "/api/wp/run":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_run"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            wp_id = str(payload.get("id") or "") if isinstance(payload, dict) else ""
            prompt = str(payload.get("prompt") or "").strip() if isinstance(payload, dict) else ""
            if not prompt:
                self.json_reply(400, {"error": "Prompt kosong"})
                return
            if len(prompt) > WP_MAX_PROMPT_CHARS:
                self.json_reply(400, {"error": "Prompt terlalu panjang (maks %d karakter)" % WP_MAX_PROMPT_CHARS})
                return
            item = wp_item(uid, wp_id)
            if item is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            folder = wp_folder(uid, item)
            if folder is None:
                self.json_reply(400, {"error": "Folder WP tidak valid"})
                return
            folder.mkdir(parents=True, exist_ok=True)
            attach_names = payload.get("attachments") if isinstance(payload, dict) else []
            if attach_names is None:
                attach_names = []
            if not isinstance(attach_names, list) or len(attach_names) > WP_ATTACH_MAX_COUNT:
                self.json_reply(400, {"error": "Lampiran tidak valid (maks 5 file)."})
                return
            valid_files = _wp_attach_valid_names(folder, attach_names)
            if valid_files is None:
                self.json_reply(400, {"error": "Lampiran tidak ditemukan atau tidak valid."})
                return
            original_prompt = prompt
            if len(prompt) > 1500:
                try:
                    spec_name = "specprompt-%d.txt" % int(time.time())
                    (folder / spec_name).write_text(prompt, encoding="utf-8")
                    prompt = ("Kerjakan tugas sesuai spesifikasi lengkap di file " + spec_name +
                              " pada folder kerja ini. Baca file itu seperlunya per tahap, tulis file hasil sejak awal, "
                              "lalu poles per tahap terverifikasi. Jangan merencanakan semuanya sebelum menulis file hasil.")
                except Exception:
                    pass
            effective_prompt = prompt
            if item.get("rule_filter"):
                try:
                    classify_text = original_prompt
                    _extra = []
                    for _fn in valid_files:
                        _candidates = [folder / str(_fn), folder / ".lampiran" / str(_fn)]
                        _p = next((c for c in _candidates if c.is_file()), None)
                        if _p is not None and _p.suffix.lower() in (".txt", ".md"):
                            _extra.append(_p.read_text(encoding="utf-8", errors="ignore")[:2000])
                    if _extra:
                        classify_text = classify_text + "\n" + "\n".join(_extra)
                    rule_block, _rule_groups = _filtered_rule_block(classify_text)
                except Exception:
                    rule_block = ""
                if rule_block:
                    effective_prompt = rule_block + "\n\n---\n\n" + prompt
            qid = _wp_queue_enqueue(uid, wp_id, effective_prompt, valid_files)
            if not qid:
                self.json_reply(400, {"error": "Antrean WP penuh (maks 20 menunggu)."})
                return
            audit(uid, "wp_terminal_run", wp_id)
            _wp_queue_kick(uid, wp_id)
            current = _wp_queue_get(uid, wp_id, qid) or {}
            self.json_reply(200, {"ok": True, "queued": True, "queue_id": qid, "id": wp_id, "status": current.get("status") or "waiting"})
            return

        if path == "/api/wp/stop":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_stop"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            wp_id = str(payload.get("id") or "") if isinstance(payload, dict) else ""
            if wp_item(uid, wp_id) is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            result = wp_stop_job(wp_id)
            audit(uid, "wp_terminal_stop", wp_id)
            self.json_reply(200, result)
            return

        if path == "/api/wp/rule-filter":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_rule_filter"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            wp_id = str(payload.get("id") or "") if isinstance(payload, dict) else ""
            if wp_item(uid, wp_id) is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            enabled = isinstance(payload, dict) and payload.get("enabled") is True
            if not wp_update_fields(uid, wp_id, rule_filter=enabled):
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            audit(uid, "wp_rule_filter_set", wp_id)
            self.json_reply(200, {"ok": True, "rule_filter": enabled})
            return

        if path == "/api/pemantik/otomatis-run":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_pemantik_run"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            prompt = str(payload.get("prompt") or "").strip() if isinstance(payload, dict) else ""
            if not prompt:
                self.json_reply(400, {"error": "Prompt kosong"})
                return
            if len(prompt) > WP_MAX_PROMPT_CHARS:
                self.json_reply(400, {"error": "Prompt terlalu panjang (maks %d karakter)" % WP_MAX_PROMPT_CHARS})
                return
            job_id = time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
            with PEMANTOK_JOBS_LOCK:
                PEMANTOK_JOBS[job_id] = {"status": "running", "stage": "opencode",
                                          "message": "Sedang diproses…"}
            threading.Thread(target=_pemantik_manual_thread, args=(job_id, prompt), daemon=True).start()
            audit(uid, "pemantik_manual_run", job_id)
            self.json_reply(200, {"ok": True, "job_id": job_id})
            return

        if path == "/api/pemantik/manual-template":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_pemantik_template"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            generation = str(payload.get("generation") or "") if isinstance(payload, dict) else ""
            try:
                num = int(payload.get("num") or 0) if isinstance(payload, dict) else 0
            except Exception:
                num = 0
            if generation not in ("lama", "baru") or not (1 <= num <= 7):
                self.json_reply(400, {"error": "Pilihan templat manual tidak valid"})
                return
            job_id = time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
            with PEMANTOK_JOBS_LOCK:
                PEMANTOK_JOBS[job_id] = {"status": "running", "stage": "qwen",
                                          "message": "Prompt dibuat…"}
            threading.Thread(target=_pemantik_manual_template_thread, args=(job_id, generation, num), daemon=True).start()
            audit(uid, "pemantik_manual_template", "%s %02d" % (generation, num))
            self.json_reply(200, {"ok": True, "job_id": job_id})
            return

        if path == "/api/pemantik/qwen-edit":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_pemantik_qwen_edit"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            file_name = str(payload.get("file") or "") if isinstance(payload, dict) else ""
            body = str(payload.get("body") or "") if isinstance(payload, dict) else ""
            if not body.strip():
                self.json_reply(400, {"error": "Isi prompt kosong"})
                return
            try:
                saved = _pemantik_save_qwen_edit(file_name, body)
            except FileNotFoundError:
                self.json_reply(404, {"error": "File prompt Qwen tidak ditemukan"})
                return
            except ValueError as exc:
                self.json_reply(400, {"error": str(exc)})
                return
            audit(uid, "pemantik_qwen_edit", saved)
            self.json_reply(200, {"ok": True, "file": saved})
            return

        if path == "/api/pemantik/voice-preview":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_pemantik_voice"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            settings = _pemantik_clamp_voice(payload)
            try:
                PEMANTIK_VOICE_FILE.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
            except Exception:
                pass
            try:
                audio_path = _pemantik_voice_preview(settings)
                data = audio_path.read_bytes()
            except Exception:
                self.json_reply(502, {"error": "Suara contoh gagal dibuat. Coba lagi sebentar."})
                return
            audit(uid, "pemantik_voice_preview", settings["voice"])
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav" if audio_path.suffix.lower() == ".wav" else "audio/mpeg")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/pemantik/work-delete":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_pemantik_work_delete"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            run_name = str(payload.get("run") or "") if isinstance(payload, dict) else ""
            try:
                result = _pemantik_delete_run(run_name)
            except ValueError as exc:
                self.json_reply(400, {"error": str(exc)})
                return
            audit(uid, "pemantik_run_deleted", run_name)
            self.json_reply(200, {"ok": True, **result})
            return

        if path == "/api/wp/permission/answer":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_permission"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            payload = payload if isinstance(payload, dict) else {}
            wp_id = str(payload.get("id") or "")
            permission_id = str(payload.get("permission_id") or "")
            reply = str(payload.get("reply") or "")
            if reply not in ("once", "reject") or not permission_id:
                self.json_reply(400, {"error": "Jawaban izin tidak valid."})
                return
            if wp_item(uid, wp_id) is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            status = _wp_permission_answer(permission_id, reply, wp_id=wp_id, uid=uid)
            if status == "notfound":
                self.json_reply(404, {"error": "Permintaan izin tidak ditemukan."})
                return
            if status == "forbidden":
                self.json_reply(403, {"error": "Permintaan izin bukan untuk WP ini."})
                return
            if status == "already":
                self.json_reply(409, {"error": "Permintaan izin sudah dijawab."})
                return
            if status != "ok":
                self.json_reply(502, {"error": "Jawaban izin gagal diteruskan ke OpenCode."})
                return
            audit(uid, "wp_permission_answer", "%s#%s" % (wp_id, reply))
            self.json_reply(200, {"ok": True, "reply": reply})
            return

        if path == "/api/confirm/answer":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_confirm_answer"):
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                self.json_reply(400, {"error": "JSON tidak valid"})
                return
            payload = payload if isinstance(payload, dict) else {}
            cid = str(payload.get("id") or "")
            try:
                choice_index = int(payload.get("choice_index"))
            except Exception:
                choice_index = -1
            state = confirm_current()
            options = state.get("options") or []
            if state.get("status") != "pending" or state.get("id") != cid:
                self.json_reply(409, {"error": "Konfirmasi tidak aktif atau sudah berakhir."})
                return
            if choice_index < 0 or choice_index >= len(options):
                self.json_reply(400, {"error": "Pilihan tidak valid."})
                return
            state["status"] = "answered"
            state["choice"] = options[choice_index]
            state["choice_index"] = choice_index
            state["answered_by"] = str(record.get("user_id") or "")
            state["answered_at"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())
            confirm_save(state)
            audit(str(record.get("user_id") or ""), "confirm_answer", "%s#%d" % (cid, choice_index))
            self.json_reply(200, {"ok": True, "status": "answered", "choice": state["choice"]})
            return

        if path == "/api/wp/queue/cancel":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_queue_cancel"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            wp_id = str(payload.get("id") or "") if isinstance(payload, dict) else ""
            qid = str(payload.get("queue_id") or "") if isinstance(payload, dict) else ""
            if wp_item(uid, wp_id) is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            entry = _wp_queue_get(uid, wp_id, qid)
            if entry is None:
                self.json_reply(404, {"error": "Prompt antrean tidak ditemukan."})
                return
            if entry["status"] == "running":
                self.json_reply(409, {"error": "Prompt sedang berjalan; gunakan Stop untuk menghentikan."})
                return
            if entry["status"] != "waiting":
                self.json_reply(409, {"error": "Prompt sudah tidak menunggu."})
                return
            _wp_queue_set_status(uid, wp_id, qid, "cancelled")
            audit(uid, "wp_queue_cancel", "%s#%s" % (wp_id, qid))
            self.json_reply(200, {"ok": True, "id": wp_id, "queue_id": qid, "status": "cancelled"})
            return

        if path == "/api/wp/attach":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_attach"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
            except Exception:
                length = 0
            if length > 40000000:
                self.json_reply(413, {"error": "Ukuran kiriman terlalu besar."})
                return
            try:
                payload = json.loads(self.rfile.read(length) or b"{}") if length else {}
            except Exception:
                self.json_reply(400, {"error": "JSON tidak valid"})
                return
            payload = payload if isinstance(payload, dict) else {}
            wp_id = str(payload.get("id") or "")
            item = wp_item(uid, wp_id)
            if item is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            folder = wp_folder(uid, item)
            if folder is None:
                self.json_reply(400, {"error": "Folder WP tidak valid"})
                return
            files_in = payload.get("files")
            if not isinstance(files_in, list) or not files_in:
                self.json_reply(400, {"error": "Tidak ada file."})
                return
            if len(files_in) > WP_ATTACH_MAX_COUNT:
                self.json_reply(400, {"error": "Maksimal 5 file per pengiriman."})
                return
            prepared = []
            total = 0
            for entry in files_in:
                if not isinstance(entry, dict):
                    self.json_reply(400, {"error": "Data lampiran tidak valid."})
                    return
                raw_name = str(entry.get("name") or "file").replace("\\", "/").rsplit("/", 1)[-1]
                ext = Path(raw_name).suffix.lower()
                if ext not in WP_ATTACH_EXTS:
                    self.json_reply(400, {"error": "Format file tidak didukung: " + raw_name})
                    return
                try:
                    data = base64.b64decode(str(entry.get("data_b64") or ""), validate=True)
                except Exception:
                    self.json_reply(400, {"error": "Data file tidak valid: " + raw_name})
                    return
                if not data:
                    self.json_reply(400, {"error": "File kosong: " + raw_name})
                    return
                if len(data) > WP_ATTACH_MAX_FILE:
                    self.json_reply(400, {"error": "File terlalu besar (maks 10 MB): " + raw_name})
                    return
                total += len(data)
                if total > WP_ATTACH_MAX_TOTAL:
                    self.json_reply(400, {"error": "Total lampiran melebihi 25 MB."})
                    return
                safe = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name).lstrip(".") or "file"
                if len(safe) > 80:
                    stem = Path(safe).stem[:72]
                    safe = stem + ext
                prepared.append((safe, raw_name, data))
            attach_dir = Path(folder) / ".lampiran"
            attach_dir.mkdir(parents=True, exist_ok=True)
            saved = []
            for safe, raw_name, data in prepared:
                store_name = secrets.token_hex(4) + "-" + safe
                (attach_dir / store_name).write_bytes(data)
                saved.append({"store_name": store_name, "name": raw_name, "size": len(data)})
            audit(uid, "wp_attach", "%s#%d#%d" % (wp_id, len(saved), total))
            self.json_reply(200, {"ok": True, "files": saved})
            return

        if path == "/api/mascot/reports/delete":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_mascot_reports_delete"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}") if length else {}
            except Exception:
                self.json_reply(400, {"error": "JSON tidak valid"})
                return
            rid = str(payload.get("id") or "") if isinstance(payload, dict) else ""
            items = _mascot_reports_load(uid)
            kept = [r for r in items if str(r.get("id") or "") != rid]
            deleted = len(kept) != len(items)
            if deleted:
                _mascot_reports_save(uid, kept)
                audit(uid, "mascot_report_delete", rid)
            self.json_reply(200, {"ok": True, "deleted": deleted})
            return

        if path == "/api/mascot/chat":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_mascot_chat"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
            except Exception:
                length = 0
            if length > 100000:
                self.json_reply(413, {"error": "Pesan terlalu besar."})
                return
            try:
                payload = json.loads(self.rfile.read(length) or b"{}") if length else {}
            except Exception:
                self.json_reply(400, {"error": "JSON tidak valid"})
                return
            text = str(payload.get("text") or "").strip() if isinstance(payload, dict) else ""
            if not text:
                self.json_reply(400, {"error": "Pesan kosong."})
                return
            if len(text) > 4000:
                self.json_reply(400, {"error": "Pesan terlalu panjang (maks 4000 karakter)."})
                return
            prior = _mascot_chat_load(uid)[-12:]
            owner = _mascot_chat_add(uid, "owner", text, None)
            try:
                assistant = _mascot_chat_call(uid, text, prior)
            except Exception as exc:
                audit(uid, "mascot_chat_error", type(exc).__name__)
                self.json_reply(502, {"ok": False, "error": "Koneksi ke layanan AI bermasalah. Coba lagi sebentar lagi.", "owner": _mascot_chat_public(owner)})
                return
            self.json_reply(200, {"ok": True, "owner": _mascot_chat_public(owner), "assistant": _mascot_chat_public(assistant)})
            return

        if path == "/api/mascot/chat/delete":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_mascot_chat_delete"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}") if length else {}
            except Exception:
                payload = {}
            cid = str(payload.get("id") or "") if isinstance(payload, dict) else ""
            items = _mascot_chat_load(uid)
            kept = [e for e in items if str(e.get("id") or "") != cid]
            deleted = len(kept) != len(items)
            if deleted:
                _mascot_chat_save(uid, kept)
                audit(uid, "mascot_chat_delete", cid)
            self.json_reply(200, {"ok": True, "deleted": deleted})
            return

        if path == "/api/mascot/chat/clear":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_mascot_chat_clear"):
                return
            uid = str(record.get("user_id") or "")
            items = _mascot_chat_load(uid)
            count = len(items)
            if count:
                _mascot_chat_save(uid, [])
                audit(uid, "mascot_chat_clear", str(count))
            self.json_reply(200, {"ok": True, "cleared": count})
            return

        if path == "/api/wp/session/new":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_session_new"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            wp_id = str(payload.get("id") or "") if isinstance(payload, dict) else ""
            item = wp_item(uid, wp_id)
            if item is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            folder = wp_folder(uid, item)
            if folder is None:
                self.json_reply(400, {"error": "Folder WP tidak valid"})
                return
            folder.mkdir(parents=True, exist_ok=True)
            if wp_job_active(wp_id):
                wp_stop_job(wp_id)
                wp_wait_job(wp_id)
            first_user = ""
            last_asst = ""
            try:
                hist_entries, _hinfo = wp_read_history(folder, 0, 0, 200)
                for _e in hist_entries:
                    _r = str(_e.get("role") or "")
                    _t = str(_e.get("text") or "").strip()
                    if _r == "user" and _t and not first_user:
                        first_user = _t
                    if _r == "assistant" and _t:
                        last_asst = _t
            except Exception:
                pass
            files_now = []
            try:
                for _p in sorted(folder.rglob("*")):
                    if _p.is_file() and _p.name != ".terminal_history.jsonl" and ".lampiran" not in str(_p):
                        files_now.append(str(_p.relative_to(folder)))
                        if len(files_now) >= 40:
                            break
            except Exception:
                pass
            stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            lines = ["# Serah terima sesi WP " + wp_id, "",
                     "Dibuat otomatis saat tombol Sesi baru ditekan pada " + stamp + ".", ""]
            if first_user:
                lines += ["## Prompt pertama pemilik", "", first_user[:4000], ""]
            lines += ["## File yang sudah ada di folder ini", ""]
            lines += [("- " + f) for f in files_now] or ["(belum ada file hasil)"]
            lines += [""]
            if last_asst:
                lines += ["## Status terakhir agen (sebelum sesi diganti)", "", last_asst[:2000], ""]
            lines += ["## Instruksi sesi baru", "",
                      "Baca catatan ini dan file-file di atas, lalu lanjutkan pekerjaan dari titik terakhir tanpa mengulang yang sudah selesai. Jika prompt pertama di atas sudah selesai seluruhnya, katakan singkat bahwa sudah selesai dan tawarkan langkah berikutnya."]
            catatan = folder / "CATATAN.md"
            try:
                catatan.write_text("\n".join(lines) + "\n", encoding="utf-8")
            except Exception:
                pass
            old_session = item.get("session") or ""
            if old_session:
                try:
                    wp_delete_session(uid, old_session)
                except Exception:
                    pass
            wp_clear_history(folder)
            wp_set_session(uid, wp_id, "")
            wp_set_status(uid, wp_id, "idle")
            audit(uid, "wp_session_new", wp_id)
            self.json_reply(200, {"ok": True, "catatan": "CATATAN.md", "files": files_now})
            return

        if path == "/api/wp/session/delete":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_session_delete"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            wp_id = str(payload.get("id") or "") if isinstance(payload, dict) else ""
            confirmed = payload.get("confirm") is True if isinstance(payload, dict) else False
            item = wp_item(uid, wp_id)
            if item is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            if not confirmed:
                self.json_reply(400, {"error": "Konfirmasi diperlukan"})
                return
            folder = wp_folder(uid, item)
            if wp_job_active(wp_id):
                wp_stop_job(wp_id)
                wp_wait_job(wp_id)
            result = wp_delete_session(uid, item.get("session") or "")
            if not result.get("ok"):
                audit(uid, "wp_session_delete_failed", wp_id)
                self.json_reply(502, {"ok": False, "error": "Session tidak dapat dihapus.", "detail": result.get("detail", "")})
                return
            if folder is not None:
                wp_clear_history(folder)
            wp_set_session(uid, wp_id, "")
            wp_set_status(uid, wp_id, "idle")
            audit(uid, "wp_session_deleted", wp_id)
            self.json_reply(200, {"ok": True, "session_deleted": bool(result.get("deleted")), "detail": result.get("detail", "")})
            return

        if path == "/api/wp/delete":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_wp_delete"):
                return
            uid = str(record.get("user_id") or "")
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            wp_id = str(payload.get("id") or "") if isinstance(payload, dict) else ""
            confirmed = payload.get("confirm") is True if isinstance(payload, dict) else False
            item = wp_item(uid, wp_id)
            if item is None:
                self.json_reply(404, {"error": "WP tidak ditemukan"})
                return
            if not confirmed:
                self.json_reply(400, {"error": "Konfirmasi diperlukan"})
                return
            folder = wp_folder(uid, item)
            if wp_job_active(wp_id):
                wp_stop_job(wp_id)
                wp_wait_job(wp_id)
            session_result = wp_delete_session(uid, item.get("session") or "")
            if not session_result.get("ok"):
                audit(uid, "wp_delete_blocked", wp_id)
                self.json_reply(502, {"ok": False, "error": "Session WP tidak dapat dihapus; WP tidak dihapus.", "detail": session_result.get("detail", "")})
                return
            folder_removed = False
            if folder is not None and folder.exists():
                base = user_projects_dir(uid).resolve()
                try:
                    resolved = folder.resolve()
                except OSError:
                    resolved = folder
                if folder.is_symlink() or resolved.parent != base:
                    self.json_reply(400, {"error": "Lokasi folder WP tidak valid"})
                    return
                try:
                    shutil.rmtree(folder)
                    folder_removed = True
                except OSError as exc:
                    self.json_reply(500, {"ok": False, "error": "Folder WP gagal dihapus: %s" % type(exc).__name__})
                    return
            with wps_lock:
                data = read_wps(uid)
                data["items"] = [entry for entry in data["items"] if entry["id"] != wp_id]
                write_wps(uid, data)
            with WP_JOBS_LOCK:
                WP_JOBS.pop(wp_id, None)
            leftover = (folder is not None and folder.exists()) or wp_item(uid, wp_id) is not None
            audit(uid, "wp_deleted", "%s folder=%s session=%s" % (wp_id, folder_removed, bool(session_result.get("deleted"))))
            if leftover:
                self.json_reply(500, {"ok": False, "error": "Penghapusan belum tuntas."})
                return
            self.json_reply(200, {"ok": True, "folder_removed": folder_removed, "session_deleted": bool(session_result.get("deleted"))})
            return


        if path == "/api/integration/telegram/permissions":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_telegram_permissions"):
                return
            self.json_reply(503, {"ok": False, "inactive": True, "message": "sementara tidak aktif"})
            return
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length))
                project_id = str(payload.get("id", "")).strip()
                allowed = payload.get("allowed") is True
            except Exception:
                project_id = ""
                allowed = False
            updated = None
            with workspaces_lock:
                data = read_workspace(record["user_id"])
                for item in data.get("items", []):
                    if isinstance(item, dict) and item.get("id") == project_id:
                        item["telegram_enabled"] = allowed
                        updated = item
                        break
                if updated:
                    write_workspace(record["user_id"], data)
            if not updated:
                self.json_reply(404, {"error": "Proyek tidak ditemukan"})
                return
            audit(
                record["user_id"],
                "telegram_permission",
                "%s allowed=%s" % (project_id, str(allowed).lower()),
            )
            self.json_reply(200, {"ok": True, "workspace": workspace_identity(updated)})
            return

        if path == "/api/integration/telegram/send":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, event="csrf_denied_telegram_send"):
                return
            self.json_reply(503, {"ok": False, "inactive": True, "message": "sementara tidak aktif"})
            return
            if send_rate_limited(record.get("user_id")):
                self.json_reply(429, {"error": "Terlalu banyak pengiriman Telegram."})
                return
            identity, _ = active_project_from_session(record)
            if not identity:
                self.json_reply(
                    400,
                    {
                        "error": "Buka Workspace terlebih dahulu",
                        "needs_workspace_open": True,
                    },
                )
                return
            if not identity["allowed"]:
                self.json_reply(
                    403,
                    {
                        "error": "Integrasi Telegram belum diizinkan untuk Workspace ini",
                        "needs_integration": True,
                        "workspace": identity,
                    },
                )
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length))
                message = str(payload.get("message", "")).strip()
                status = str(payload.get("status", "Selesai")).strip()
            except Exception:
                message = ""
                status = "Selesai"
            if not message or len(message) > 3500:
                self.json_reply(400, {"error": "Laporan tidak valid"})
                return
            if not status:
                status = "Selesai"
            if len(status) > 80:
                status = status[:79]
            result, error = run_reporter(
                "send-report",
                {
                    "workspace_code": identity["wp_code"],
                    "workspace_name": identity["name"],
                    "project_id": identity["id"],
                    "status": status,
                    "text": redact_for_user(message),
                },
                timeout=30,
            )
            if error or not result or not result.get("ok"):
                detail = (result or {}).get("error") or error or "Gagal mengirim laporan"
                self.json_reply(502, {"error": detail, "workspace": identity})
                return
            audit(record["user_id"], "telegram_send", identity["id"])
            self.json_reply(200, result)
            return

            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length))
                project_id = str(payload.get("id", "")).strip()
                index = int(payload.get("index", -1))
            except Exception:
                project_id = ""
                index = -1
            if not safe_project_id(project_id) and not 0 <= index < len(
                read_workspace(record["user_id"]).get("items", [])
            ):
                self.json_reply(400, {"error": "Data tidak valid"})
                return
            if not safe_project_id(project_id):
                items = read_workspace(record["user_id"]).get("items", [])
                candidate = items[index] if 0 <= index < len(items) else None
                project_id = (
                    str(candidate.get("id", "")) if isinstance(candidate, dict) else ""
                )
            status, result = remove_project_item(record["user_id"], project_id)
            self.json_reply(status, result)
            return

            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length))
                project_id = str(payload.get("id", "")).strip()
                confirmed = payload.get("confirm") is True
            except Exception:
                project_id = ""
                confirmed = False
            if not safe_project_id(project_id) or not confirmed:
                self.json_reply(400, {"error": "Konfirmasi diperlukan"})
                return
            status, result = delete_project_folder(record["user_id"], project_id)
            self.json_reply(status, result)
            return

        if path == "/api/auth/pin":
            if rate_limited(self):
                self.json_reply(429, {"error": "Terlalu banyak percobaan"})
                return
            if not same_origin_ok(self):
                audit("", "csrf_denied_pin_login", "cross_origin")
                self.json_reply(403, {"error": "Permintaan tidak valid."})
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length))
                supplied = str(payload["pin"])
            except Exception:
                supplied = ""
            if not verify_pin(supplied):
                record_failure(self)
                self.json_reply(401, {"error": "PIN salah"})
                return
            clear_failures(self)
            token = secrets.token_urlsafe(32)
            csrf = secrets.token_urlsafe(24)
            sessions[token] = {
                "expires": time.time() + SESSION_TTL,
                "user_id": DEFAULT_USER_ID,
                "csrf": csrf,
            }
            save_sessions()
            self.json_reply(
                200,
                {"ok": True, "csrf": csrf},
                [
                    (
                        "Set-Cookie",
                        f"session={token}; HttpOnly; {self.cookie_secure()}SameSite=Lax; "
                        f"Path=/; Max-Age={SESSION_TTL}",
                    ),
                    (
                        "Set-Cookie",
                        f"csrf={csrf}; {self.cookie_secure()}SameSite=Lax; "
                        f"Path=/; Max-Age={SESSION_TTL}",
                    ),
                ],
            )
            return

        if path == "/api/auth/pin-form":
            if rate_limited(self):
                self.reply(302, b"", headers=[("Location", "/login?error=1")])
                return
            if not same_origin_ok(self):
                audit("", "csrf_denied_pin_form_login", "cross_origin")
                self.reply(302, b"", headers=[("Location", "/login?error=1")])
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
                form = urllib.parse.parse_qs(
                    self.rfile.read(length).decode("utf-8")
                )
                supplied = form.get("pin", [""])[0]
            except Exception:
                supplied = ""
            if not verify_pin(supplied):
                record_failure(self)
                self.reply(302, b"", headers=[("Location", "/login?error=1")])
                return
            clear_failures(self)
            token = secrets.token_urlsafe(32)
            csrf = secrets.token_urlsafe(24)
            sessions[token] = {
                "expires": time.time() + SESSION_TTL,
                "user_id": DEFAULT_USER_ID,
                "csrf": csrf,
            }
            save_sessions()
            self.reply(
                302,
                b"",
                headers=[
                    (
                        "Set-Cookie",
                        f"session={token}; HttpOnly; {self.cookie_secure()}SameSite=Lax; "
                        f"Path=/; Max-Age={SESSION_TTL}",
                    ),
                    (
                        "Set-Cookie",
                        f"csrf={csrf}; {self.cookie_secure()}SameSite=Lax; "
                        f"Path=/; Max-Age={SESSION_TTL}",
                    ),
                    ("Location", "/"),
                ],
            )
            return

        if path == "/api/auth/pin/change":
            record = read_session(self)
            if not record:
                self.json_reply(401, {"error": "Belum masuk"})
                return
            if not self.require_csrf(record, style="ok", event="csrf_denied_pin_change"):
                return
            uid = str(record.get("user_id") or "")
            if uid != os.environ.get("OLYPHANTS_ORCH_USER_ID", DEFAULT_USER_ID):
                self.json_reply(403, {"ok": False, "message": "Hanya Owner."})
                return
            try:
                length = int(self.headers.get("Content-Length", 0) or 0)
                payload = json.loads(self.rfile.read(length) or b"{}") if length else {}
            except Exception:
                payload = {}
            if not isinstance(payload, dict) or not apply_owner_pin_change(payload.get("current_pin"), payload.get("new_pin")):
                audit(uid, "pin_change_denied", "invalid_pin_or_csrf")
                self.json_reply(403, {"ok": False, "message": "Perubahan PIN ditolak."})
                return
            sessions.pop(request_session_token(self) or "", None)
            save_sessions()
            audit(uid, "pin_changed", "owner")
            self.json_reply(200, {"ok": True})
            return

        if path == "/api/logout":
            record = read_session(self)
            if record and not self.require_csrf(record, event="csrf_denied_logout"):
                return
            cookie = SimpleCookie()
            cookie.load(self.headers.get("Cookie", ""))
            morsel = cookie.get("session")
            if morsel:
                sessions.pop(morsel.value, None)
                save_sessions()
            self.json_reply(
                200,
                {"ok": True},
                [
                    (
                        "Set-Cookie",
                        f"session=; HttpOnly; {self.cookie_secure()}SameSite=Lax; Path=/; Max-Age=0",
                    ),
                    (
                        "Set-Cookie",
                        f"csrf=; {self.cookie_secure()}SameSite=Lax; Path=/; Max-Age=0",
                    ),
                ],
            )
            return

        self.reply(404, b"Not found")

    def log_message(self, fmt, *args):
        message = fmt % args
        message = re.sub(r"(authCode|auth_code)=[^&\s]+", r"\1=[REDACTED]", message)
        message = re.sub(r"([?&])auth=[^&\s]+", r"\1auth=[REDACTED]", message)
        message = re.sub(r"([?&])state=[^&\s]+", r"\1state=[REDACTED]", message)
        message = re.sub(r"(?i)(authorization:\s*).+", r"\1[REDACTED]", message)
        print(message, flush=True)


PEMANTIK_DIR = ROOT / "pemantik"
PEMANTIK_TEMPLAT_DIR = PEMANTIK_DIR / "templet"
PEMANTIK_TEMPLAT_BARU_DIR = PEMANTIK_DIR / "templet-baru"
PEMANTIK_ATURAN_LAMA_FILE = ROOT / "ATURAN_DESAIN_VISUAL.md"
PEMANTIK_ATURAN_BARU_FILE = ROOT / "ATURAN_DESAIN_VISUAL_BARU.md"
PEMANTIK_RUNS_DIR = PEMANTIK_DIR / "runs"
PEMANTIK_STATE_FILE = PEMANTIK_DIR / "state.json"
PEMANTIK_LOG_FILE = PEMANTIK_DIR / "prompt-log.json"
PEMANTIK_MASCOT_FILE = PEMANTIK_TEMPLAT_DIR / "maskot-canonical.svg"
PEMANTIK_VOICE_FILE = PEMANTIK_DIR / "voice-settings.json"
PEMANTIK_CARTESIA_KEY_FILE = Path("/data/data/com.termux/files/home/.config/cartesia/api_key")
PEMANTIK_CARTESIA_TTS_URL = "https://api.cartesia.ai/tts/bytes"
PEMANTIK_FFMPEG_BIN = shutil.which("ffmpeg") or "/usr/bin/ffmpeg"
PEMANTIK_VOICE_MAP = {
    "siti": "b441c4fd-4910-4c55-ae56-f0291057e2cc",
    "intan": "f3b7c445-d015-40f7-a665-9595e0bc0c90",
    "anisa": "8f703c45-8cb6-4e0c-8015-5e8a9e260a8a",
    "safira": "9076f14a-5602-48a7-bfd1-67ef9b40dd6d",
    "ratna": "e78f5fbd-2445-42a2-bddc-2dee624330eb",
    "risa": "6a3fe952-63f8-4c99-865a-44887175ea26",
    "citra": "74546efd-3ac5-4c41-ba59-4756227f429a",
    "galang": "04b567df-2923-4b0c-896b-4b7df0a07e1a",
}
PEMANTIK_VOICE_NAMES = {"siti": "Siti", "intan": "Intan", "anisa": "Anisa", "safira": "Safira",
                        "ratna": "Ratna", "risa": "Risa", "citra": "Citra", "galang": "Galang"}
PEMANTIK_VOICE_CACHE_DIR = ROOT / ".run" / "pemantik-voice"
PEMANTIK_VOICE_PREVIEW_TEXT = "Halo, saya Oko maskot Olip siap membantu tuan."
PEMANTIK_HOUR = 7
PEMANTIK_SEND_HOUR = 8
PEMANTIK_WORK_DIR = PEMANTIK_DIR / "work"
_PEMANTIK_SENDING = {"active": False}
_WEEKDAYS_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def _pemantik_rulebook_path(generation):
    return PEMANTIK_ATURAN_BARU_FILE if generation == "baru" else PEMANTIK_ATURAN_LAMA_FILE


def _pemantik_generation_of(template_path):
    try:
        return "baru" if template_path.parent.name == "templet-baru" else "lama"
    except Exception:
        return "lama"


def _pemantik_template_for_date(lt):
    anchor_ord = datetime(2026, 1, 5).date().toordinal()
    today_ord = datetime(lt.tm_year, lt.tm_mon, lt.tm_mday).date().toordinal()
    pos = (today_ord - anchor_ord) % 14
    generation = "lama" if pos < 7 else "baru"
    num = pos % 7 + 1
    folder = PEMANTIK_TEMPLAT_BARU_DIR if generation == "baru" else PEMANTIK_TEMPLAT_DIR
    matches = sorted(folder.glob("%02d-*.txt" % num))
    return num, (matches[0] if matches else None), generation


def _pemantik_read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _pemantik_mascot_code():
    try:
        return PEMANTIK_MASCOT_FILE.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _pemantik_clamp_voice(raw):
    raw = raw if isinstance(raw, dict) else {}

    def _num(key, lo, hi):
        try:
            value = int(raw.get(key, 0))
        except Exception:
            value = 0
        return max(lo, min(hi, value))

    voice = str(raw.get("voice") or "galang")
    voice = {"male": "galang", "male1": "galang", "male2": "galang",
             "female": "siti", "female1": "siti", "female2": "intan"}.get(voice, voice)
    if voice not in PEMANTIK_VOICE_MAP:
        voice = "galang"
    return {"voice": voice, "rate": _num("rate", -50, 100),
            "pitch": _num("pitch", -20, 20), "volume": _num("volume", -50, 50)}


def _pemantik_voice_settings():
    return _pemantik_clamp_voice(_pemantik_read_json(PEMANTIK_VOICE_FILE, {}))


def _pemantik_voice_preview(settings):
    voice_id = PEMANTIK_VOICE_MAP[settings["voice"]]
    key_src = "cartesia|%s|%d|%d|%d|%s" % (settings["voice"], settings["rate"], settings["pitch"],
                                  settings["volume"], PEMANTIK_VOICE_PREVIEW_TEXT)
    key = hashlib.sha256(key_src.encode("utf-8")).hexdigest()[:24]
    PEMANTIK_VOICE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    done_pitch = bool(settings["pitch"])
    final = PEMANTIK_VOICE_CACHE_DIR / (key + (".wav" if done_pitch else ".mp3"))
    if final.is_file() and final.stat().st_size > 0:
        return final
    api_key = PEMANTIK_CARTESIA_KEY_FILE.read_text(encoding="utf-8").strip()
    speed = max(0.6, min(1.5, 0.85 * (1.0 + settings["rate"] / 100.0)))
    volume = max(0.5, min(2.0, 1.0 + settings["volume"] / 100.0))
    tmp = PEMANTIK_VOICE_CACHE_DIR / (key + "." + secrets.token_hex(3) + ".tmp.mp3")
    payload = {"model_id": "sonic-3.6", "transcript": PEMANTIK_VOICE_PREVIEW_TEXT,
               "voice": voice_id, "language": "id",
               "output_format": {"container": "mp3", "sample_rate": 44100, "bit_rate": 128000},
               "generation_config": {"speed": round(speed, 2), "volume": round(volume, 2)}}
    req = urllib.request.Request(
        PEMANTIK_CARTESIA_TTS_URL, data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key, "Cartesia-Version": "2026-08-14",
                 "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            audio = resp.read()
    except Exception:
        raise RuntimeError("Cartesia API gagal membuat audio contoh")
    if not audio:
        raise RuntimeError("Cartesia API mengembalikan audio kosong")
    tmp.write_bytes(audio)
    if done_pitch:
        base_hz = 120.0 if settings["voice"] == "galang" else 200.0
        ratio = (base_hz + settings["pitch"]) / base_hz
        filtered = PEMANTIK_VOICE_CACHE_DIR / (key + "." + secrets.token_hex(3) + ".tmp2.wav")
        fcmd = [PEMANTIK_FFMPEG_BIN, "-y", "-v", "error", "-i", str(tmp),
                "-af", "rubberband=pitch=%.4f" % ratio, str(filtered)]
        try:
            fproc = subprocess.run(fcmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        except Exception:
            fproc = None
        if fproc is None or fproc.returncode != 0 or not filtered.is_file() or filtered.stat().st_size == 0:
            try:
                filtered.unlink()
            except Exception:
                pass
            try:
                tmp.unlink()
            except Exception:
                pass
            raise RuntimeError("ffmpeg gagal menyesuaikan nada/volume audio contoh")
        try:
            tmp.unlink()
        except Exception:
            pass
        tmp = filtered
    os.replace(str(tmp), str(final))
    return final


def _pemantik_mascot_voice_parts(generation, voice_settings=None, mascot_code=None):
    parts = []
    if mascot_code is None:
        mascot_code = _pemantik_mascot_code()
    if mascot_code:
        parts += [
            "",
            "MASKOT WAJIB (IDENTITAS) — maskotnya bernama Oko, kotak oranye bermata satu besar. Salin PERSIS kode SVG maskot berikut ke hasil video termasuk <style> animasinya; jangan gambar ulang dan jangan ubah bentuk, warna, atau ukuran internalnya; hanya boleh dibungkus transform (posisi/skala proporsional) dan dianimasikan kelas-kelasnya (tubuh, pupil, kelopak, senyum, bicara, mulut) mengikuti alur. Oko wajib hadir di SETIAP video sebagai penjelas sekaligus karakter yang bermain di dalam cerita, menyatu dengan adegan (ilustrasi, penjelasan, dan penutup mengikuti alur). Sebagai penjelas, Oko WAJIB terlihat terus-menerus dari awal sampai akhir video dan tidak boleh hilang dari layar di adegan mana pun (boleh berpindah posisi/skala mengikuti adegan, tetapi selalu terlihat). Saat Oko menjelaskan, mulut bicaranya (.bicara/.mulut) wajib bergerak mengikuti teks/ucapan yang disampaikan; saat tidak bicara tampil senyum (.senyum). Suara Oko diatur di blok SUARA MASKOT sesudah ini. Anggota badan (tangan/lengan/kaki) TIDAK boleh dianimasikan terpisah dari badan dan tidak boleh terlepas dari tempatnya; bila lengan digerakkan, putar hanya pada pangkal bahunya memakai koordinat SVG yang benar (svgOrigin di titik bahu), bukan transformOrigin piksel — bila ragu, biarkan lengan diam dan gerakkan Oko utuh saja.",
            "```svg\n" + mascot_code + "\n```",
        ]
    _voice = _pemantik_clamp_voice(voice_settings if isinstance(voice_settings, dict) else _pemantik_voice_settings())
    _vname = PEMANTIK_VOICE_NAMES.get(_voice["voice"], _voice["voice"])
    parts += [
        "",
        "SUARA MASKOT (WAJIB, Cartesia API) — Oko bersuara dengan suara terpilih Owner «%s» (panel: %s). Di prompt eksekusi final, wajibkan pelaksana untuk: (1) menulis naskah ucapan Oko per kalimat yang jelas; (2) membuat audio per kalimat dengan helper lokal `python3 /home/ubuntu/OLYPHANTS/pemantik/cartesia_tts.py \"<kalimat>\" %s <file.mp3>` (key dibaca helper dari file lokal; jangan tampilkan key di log atau laporan); (3) menyinkronkan mulut .bicara/.mulut mengikuti durasi audio tiap kalimat (ukur dengan ffprobe) — mulut bicara hanya saat kalimat itu berbunyi, .senyum saat diam; (4) menyelesaikan hasil akhir: hasil akhir WAJIB berupa file MP4 720x1280 bersuara Oko di folder kerja ini (di samping index.html) — jangan berhenti hanya di HTML; pada HTML jangan tampilkan tombol/progress/penanda durasi apa pun di dalam video; sematkan audio tersinkron timeline (menyentuh video = berjalan/berhenti bersama suaranya), pada MP4 gabungkan mp3 narasi dengan ffmpeg (-c:a aac). Verifikasi MP4 ada dan punya jalur audio (ffprobe) sebelum selesai. Tanpa musik, efek suara, atau suara selain Oko." % (_vname, _voice["voice"], _voice["voice"]),
    ]
    parts += [
        "",
        "JALUR HYPERFRAMES (WAJIB, engine terpasang) — Di prompt eksekusi final, wajibkan pelaksana untuk: (1) membangun video sebagai komposisi HyperFrames di folder kerja: index.html 720x1280 (data-width=\"720\" data-height=\"1280\"), semua adegan clip bertiming deterministik, Oko tampil terus dari awal sampai akhir, audio kalimat Cartesia menjadi track <audio> tersinkron durasinya; muat skill hyperframes, hyperframes-cli, dan oko-expression bila tersedia; (2) render HANYA lewat wrapper `bash /home/ubuntu/OLYPHANTS/pemantik/hyperframes-render.sh render --quality draft -o <nama>.mp4` saat iterasi dan `--quality delivery` untuk final — jangan pakai npx hyperframes langsung dan jangan unduh engine/browser baru (wrapper sudah mengatur browsernya); (3) langkah gabung audio ffmpeg di blok SUARA MASKOT di atas diganti: audio kalimat dimasukkan ke komposisi dan HyperFrames menggabungkannya saat render; verifikasi MP4 final dengan ffprobe (720x1280, ada jalur audio, durasi sesuai) sebelum selesai; (4) bila render HyperFrames gagal setelah SATU kali perbaikan kesalahan, JANGAN berhenti tanpa hasil — selesaikan lewat jalur lama (HTML direkam + audio digabung ffmpeg) agar satu MP4 720x1280 bersuara Oko tetap jadi di folder kerja. (5) FOKUS INTI SAJA: tanpa aksesoris dekoratif — dilarang bingkai pojok/HUD, titik/info kecil yang tidak jelas, dan teks label hiasan yang berulang di layar (mis. nama kategori/lab/episode/skematik sebagai dekorasi); di layar hanya isi penjelasan, teks inti, label komponen yang menjelaskan, dan Oko.",
    ]
    return parts


def _pemantik_build_prompt(today_str, weekday_name, template_path, classify_text="", mascot_code="", voice_settings=None, rule_char_cap=None):
    template_text = template_path.read_text(encoding="utf-8").strip()
    general_path = template_path.parent / "00-ketentuan-umum.txt"
    general_text = general_path.read_text(encoding="utf-8").strip() if general_path.is_file() else ""
    try:
        rule_block, _rule_groups = _filtered_rule_block(classify_text or template_text, _pemantik_rulebook_path(_pemantik_generation_of(template_path)))
    except Exception:
        rule_block = ""
    if rule_char_cap and rule_block and len(rule_block) > rule_char_cap:
        rule_block = rule_block[:rule_char_cap] + "\n[...saringan aturan dipotong untuk batas API...]"
    history = _pemantik_read_json(PEMANTIK_LOG_FILE, [])
    if not isinstance(history, list):
        history = []
    hist_lines = []
    for e in history[-30:]:
        if isinstance(e, dict):
            hist_lines.append("- %s templet %s: %s" % (e.get("date") or "?", e.get("template") or "?", str(e.get("title") or "")[:160]))
    hist_text = "\n".join(hist_lines) if hist_lines else "(belum ada riwayat)"
    parts = [
        "Hari ini: %s, %s." % (weekday_name, today_str),
        "",
        "TEMPLATE KATEGORI HARI INI:",
        template_text,
    ]
    if general_text:
        parts += ["", "KETENTUAN UMUM:", general_text]
    parts += _pemantik_mascot_voice_parts(_pemantik_generation_of(template_path), voice_settings, mascot_code)
    if rule_block:
        parts += ["", "ATURAN 30 YANG RELEVAN (sudah disaring server):", rule_block]
    parts += [
        "",
        "RIWAYAT PROMPT SEBELUMNYA (JANGAN ulangi topik/prompt yang sama):",
        hist_text,
        "",
        "Tugas Anda: susun SATU prompt eksekusi final yang lengkap dan spesifik untuk OpenCode berdasarkan template kategori di atas, dengan satu topik baru yang belum dipakai pada riwayat. Variasikan palet warna dan konsep visualnya dari video-video sebelumnya (sebutkan di brief); jangan mengulang resep visual yang sama. Keluarkan HANYA prompt eksekusi final itu, tanpa penjelasan tambahan dan tanpa menjalankan produksi apa pun.",
    ]
    return "\n".join(parts)


def _pemantik_fire_once():
    lt = time.localtime()
    today_str = time.strftime("%Y-%m-%d", lt)
    weekday_name = _WEEKDAYS_ID[lt.tm_wday]
    num, template_path, generation = _pemantik_template_for_date(lt)
    if template_path is None:
        raise FileNotFoundError("templet hari ini tidak ditemukan: %s %02d" % (generation, num))
    _mascot_ensure_env()
    from ai_orchestrator.providers import qwen as _qwen
    prompt_text = _pemantik_build_prompt(today_str, weekday_name, template_path, mascot_code=_pemantik_mascot_code())
    reply, _usage = _qwen.chat(
        prompt_text,
        system="Anda adalah perakit prompt produksi OLYP'S. Anda hanya menyusun prompt eksekusi final untuk OpenCode; Anda tidak menjalankan produksi.",
        max_tokens=2000,
    )
    reply = str(reply or "").strip()
    if not reply:
        raise RuntimeError("Qwen mengembalikan jawaban kosong")
    PEMANTIK_RUNS_DIR.mkdir(parents=True, exist_ok=True)
    PEMANTIK_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PEMANTIK_RUNS_DIR / ("%s-templet-%02d.md" % (today_str, num))
    out_path.write_text(
        "# Prompt Eksekusi %s (%s) — Templet %02d\n\nTanggal: %s\nHari: %s\nTemplat: %s\n\n---\n\n%s\n"
        % (today_str, weekday_name, num, today_str, weekday_name, template_path.name, reply),
        encoding="utf-8",
    )
    title_excerpt = ""
    for line in reply.splitlines():
        clean = line.strip().lstrip("# ").strip()
        if clean:
            title_excerpt = clean[:120]
            break
    history = _pemantik_read_json(PEMANTIK_LOG_FILE, [])
    if not isinstance(history, list):
        history = []
    history.append({"date": today_str, "template": num, "weekday": weekday_name, "generation": generation,
                    "file": out_path.name, "title": title_excerpt})
    PEMANTIK_LOG_FILE.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    state = _pemantik_read_json(PEMANTIK_STATE_FILE, {})
    if not isinstance(state, dict):
        state = {}
    state["last_fired"] = today_str
    state["last_error"] = ""
    PEMANTIK_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"date": today_str, "template": num, "file": out_path.name, "title": title_excerpt}


def _pemantik_run_prompt(today_str, num):
    run_path = PEMANTIK_RUNS_DIR / ("%s-templet-%02d.md" % (today_str, num))
    if not run_path.is_file():
        return None
    text = run_path.read_text(encoding="utf-8", errors="ignore")
    parts = text.split("\n---\n\n", 1)
    body = (parts[1] if len(parts) == 2 else text).strip()
    return body or None


def _pemantik_cleanup_screenshots(work_dir):
    try:
        target = Path(work_dir) / "screenshots"
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
        for aux in Path(work_dir).glob("verify.*"):
            if aux.is_file():
                aux.unlink(missing_ok=True)
    except Exception:
        pass


def _pemantik_opencode_run(prompt_text, work_dir, model):
    argv = wp_run_argv(work_dir, model, prompt_text)
    env = opencode_env(DEFAULT_USER_ID)
    proc = subprocess.Popen(
        argv, cwd=str(work_dir), env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True,
    )
    try:
        out, _ = proc.communicate(timeout=1800)
    except subprocess.TimeoutExpired:
        _kill_process_group(proc)
        try:
            out, _ = proc.communicate(timeout=10)
        except Exception:
            out = ""
        raise RuntimeError("OpenCode timeout 1800 detik (model %s). %s" % (model, str(out or "")[-400:]))
    return proc.returncode, out


def _pemantik_work_snapshot(work_dir):
    snap = {}
    base = Path(work_dir)
    if not base.is_dir():
        return snap
    for fp in base.rglob("*"):
        if not fp.is_file():
            continue
        try:
            rel = fp.relative_to(base)
        except ValueError:
            continue
        parts = rel.parts
        if any(part.startswith(".") for part in parts):
            continue
        if parts and parts[0] == "screenshots":
            continue
        if len(parts) == 1 and rel.name.startswith("verify."):
            continue
        try:
            st = fp.stat()
        except OSError:
            continue
        snap[rel.as_posix()] = (st.st_size, st.st_mtime_ns)
    return snap


def _pemantik_run_tail(out, limit=900):
    snippets = []
    tools = []
    for ln in str(out or "").splitlines():
        try:
            obj = json.loads(ln)
        except Exception:
            continue
        part = obj.get("part") or {}
        if obj.get("type") in ("text", "reasoning") and part.get("text"):
            snippets.append(str(part["text"]).strip())
        if obj.get("type") == "tool_use" and part.get("tool"):
            tools.append(str(part["tool"]))
    tail = snippets[-1][-limit:] if snippets else ""
    if tools:
        tail += "\nAlat terakhir: " + ", ".join(tools[-5:])
    return tail.strip()


_PEMANTOK_RUN_LOCK = threading.Lock()
_PEMANTOK_EXEC_DIRECTIVE = (
    "EKSEKUSI LANGSUNG (WAJIB):\n"
    "- Tugas ini sudah disetujui Owner melalui Pemantik. DILARANG mengajukan brief, klarifikasi, atau persetujuan, dan dilarang berhenti untuk menunggu jawaban.\n"
    "- Tindakan pertama: TULIS file hasil di folder kerja ini. Maksimal 2 perintah pengecekan cepat sebelum menulis.\n"
    "- Hanya tulis di dalam folder kerja ini; jangan menulis ke folder lain atau folder pekerjaan lain.\n"
    "- PETUGAS QC (WAJIB sebelum selesai): setelah MP4 dirender, periksa hasil seperti petugas pemeriksa — ambil snapshot/contact-sheet semua adegan dan lihat gambarnya, lalu cek: (1) mulut Oko diam di posisi yang sama terhadap mata/badan di semua frame (hanya buka-tutup/senyum di tempat, TIDAK pindah-pindah; samakan pusat mulut bicara dan senyum); (2) tangan/lengan/kaki menempel pada badan; (3) Oko terlihat terus dari awal sampai akhir; (4) tidak ada aksesoris dekoratif (bingkai pojok/HUD, label hiasan berulang, titik info tidak jelas); (5) ffprobe MP4: 720x1280, ada jalur audio, durasi sesuai. Bila ada cacat, perbaiki komposisinya, render ulang, dan periksa lagi — maksimal 2 putaran perbaikan. Selesai hanya jika MP4 final lolos cek ini; DILARANG berhenti hanya setelah snapshot/cek/preview.\n"
    "- Render video lewat JALUR HYPERFRAMES (blok JALUR HYPERFRAMES di prompt): render hanya via wrapper /home/ubuntu/OLYPHANTS/pemantik/hyperframes-render.sh; bila gagal setelah satu perbaikan, fallback jalur lama agar satu MP4 720x1280 bersuara tetap jadi.\n\n"
)


def _pemantik_continue_prompt(original_prompt, prev_model, attempt_no, tail, files):
    file_list = ", ".join(files[:30]) if files else "(folder kerja masih kosong)"
    return (
        "PROMPT LANJUTAN ROTASI MODEL (percobaan ke-%d; model sebelumnya %s berhenti sebelum selesai)\n\n"
        "TUGAS ASLI — kerjakan persis ini, jangan ganti topik dan jangan membuat tugas/proyek baru:\n%s\n\n"
        "Kondisi folder kerja saat ini: %s\n"
        "Ringkasan akhir model sebelumnya: %s\n\n"
        "Perintah lanjutan:\n"
        "- Brief tugas ini sudah disetujui Owner melalui Pemantik; jangan minta persetujuan dan jangan menunggu jawaban.\n"
        "- Lanjutkan dari kondisi di atas; abaikan rencana model sebelumnya yang menyimpang dari tugas asli.\n"
        "- Jangan mengulang eksplorasi lingkungan dan jangan membuat rencana baru dari nol.\n"
        "- Langsung tulis dan selesaikan file hasil di folder kerja ini.\n"
        "- Tetap hanya di folder kerja ini; semua batasan pada tugas asli tetap berlaku."
        % (attempt_no, prev_model, original_prompt, file_list, tail or "(tidak ada ringkasan)")
    )


def _pemantik_output_wrote(out, work_dir):
    base = str(Path(work_dir).resolve()).rstrip("/")
    for ln in str(out or "").splitlines():
        try:
            obj = json.loads(ln)
        except Exception:
            continue
        part = obj.get("part") or {}
        if obj.get("type") != "tool_use" or part.get("tool") not in ("write", "edit"):
            continue
        state = part.get("state") or {}
        if state.get("status") != "completed":
            continue
        fp = str((state.get("input") or {}).get("filePath") or "")
        if fp and (fp == base or fp.startswith(base + "/")):
            return True
    return False


def _pemantik_run_rotating(prompt_text, work_dir, log_path):
    with _PEMANTOK_RUN_LOCK:
        candidates = free_candidates()
        if not candidates:
            raise RuntimeError("tidak ada model gratis tersedia")
        errors = []
        current_prompt = _PEMANTOK_EXEC_DIRECTIVE + prompt_text
        for idx, model in enumerate(candidates):
            if not Path(work_dir).is_dir():
                raise RuntimeError("folder kerja sudah dihapus")
            attempt = idx + 1
            before = _pemantik_work_snapshot(work_dir)
            code = -1
            out = ""
            try:
                code, out = _pemantik_opencode_run(current_prompt, work_dir, model)
            except Exception as exc:
                out = str(exc)
                errors.append("%s: %s" % (model, str(exc)[:200]))
            with log_path.open("a", encoding="utf-8") as handle:
                handle.write("\n===== percobaan %d model %s exit %s %s =====\n" % (attempt, model, code, time.strftime("%Y-%m-%d %H:%M:%S")))
                handle.write(str(out or "")[-200000:])
            wrote = _pemantik_output_wrote(out, work_dir)
            if not Path(work_dir).is_dir():
                if code == 0 and wrote:
                    return model
                raise RuntimeError("folder kerja sudah dihapus")
            after = _pemantik_work_snapshot(work_dir)
            if code == 0 and (before != after or wrote):
                return model
            if code == 0:
                errors.append("%s: berhenti tanpa menulis file hasil" % model)
            current_prompt = _pemantik_continue_prompt(
                prompt_text, model, attempt + 1, _pemantik_run_tail(out), sorted(after.keys())
            )
        raise RuntimeError("; ".join(errors)[:300] if errors else "tidak ada model gratis tersedia")


def _pemantik_deliver_once():
    lt = time.localtime()
    today_str = time.strftime("%Y-%m-%d", lt)
    num, _template_path, _generation = _pemantik_template_for_date(lt)
    prompt_text = _pemantik_run_prompt(today_str, num)
    if not prompt_text:
        raise FileNotFoundError("prompt Qwen hari ini belum ada: %s-templet-%02d.md" % (today_str, num))
    work_dir = PEMANTIK_WORK_DIR / ("%s-templet-%02d" % (today_str, num))
    work_dir.mkdir(parents=True, exist_ok=True)
    PEMANTIK_RUNS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = PEMANTIK_RUNS_DIR / ("%s-templet-%02d-exec.log" % (today_str, num))
    model = _pemantik_run_rotating(prompt_text, work_dir, log_path)
    _pemantik_cleanup_screenshots(work_dir)
    state = _pemantik_read_json(PEMANTIK_STATE_FILE, {})
    if not isinstance(state, dict):
        state = {}
    state["sent_date"] = today_str
    state["sent_model"] = model
    state["last_send_error"] = ""
    PEMANTIK_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"date": today_str, "template": num, "model": model, "work_dir": str(work_dir), "log": log_path.name}


PEMANTOK_JOBS = {}
PEMANTOK_JOBS_LOCK = threading.Lock()


def _pemantik_manual_template_thread(job_id, generation, num):
    def upd(**kw):
        with PEMANTOK_JOBS_LOCK:
            job = PEMANTOK_JOBS.get(job_id)
            if job is not None:
                job.update(kw)

    try:
        lt = time.localtime()
        today_str = time.strftime("%Y-%m-%d", lt)
        weekday_name = _WEEKDAYS_ID[lt.tm_wday]
        folder = PEMANTIK_TEMPLAT_BARU_DIR if generation == "baru" else PEMANTIK_TEMPLAT_DIR
        matches = sorted(folder.glob("%02d-*.txt" % num))
        template_path = matches[0] if matches else None
        if template_path is None:
            raise FileNotFoundError("templet manual tidak ditemukan: %s %02d" % (generation, num))
        _mascot_ensure_env()
        from ai_orchestrator.providers import qwen as _qwen
        prompt_text = _pemantik_build_prompt(today_str, weekday_name, template_path, mascot_code=_pemantik_mascot_code(), rule_char_cap=8000)
        reply = ""
        _prompt_try = prompt_text
        for _attempt in range(3):
            try:
                cand, _usage = _qwen.chat(
                    _prompt_try,
                    system="Anda adalah perakit prompt produksi OLYP'S. Anda hanya menyusun prompt eksekusi final untuk OpenCode; Anda tidak menjalankan produksi.",
                    max_tokens=2000,
                )
            except Exception as exc:
                if "413" in str(exc) and _attempt == 0:
                    _prompt_try = _pemantik_build_prompt(today_str, weekday_name, template_path, mascot_code=_pemantik_mascot_code(), rule_char_cap=3000)
                    continue
                raise
            cand = str(cand or "").strip()
            if len(cand) >= 500:
                reply = cand
                break
        if not reply:
            raise RuntimeError("Qwen mengembalikan jawaban kosong/terlalu pendek setelah 3x coba")
        run_id = today_str + "-" + time.strftime("%H%M%S") + "-" + secrets.token_hex(2)
        run_name = "%s-templet-%02d" % (run_id, num)
        PEMANTIK_RUNS_DIR.mkdir(parents=True, exist_ok=True)
        PEMANTIK_DIR.mkdir(parents=True, exist_ok=True)
        qwen_path = PEMANTIK_RUNS_DIR / (run_name + "-qwen.md")
        qwen_path.write_text(
            "# Prompt Qwen %s (%s) — Templet %02d %s (manual)\n\n---\n\n%s\n"
            % (today_str, weekday_name, num, generation, reply),
            encoding="utf-8",
        )
        title_excerpt = ""
        for line in reply.splitlines():
            clean = line.strip().lstrip("# ").strip()
            if clean:
                title_excerpt = clean[:120]
                break
        history = _pemantik_read_json(PEMANTIK_LOG_FILE, [])
        if not isinstance(history, list):
            history = []
        history.append({"date": today_str, "template": num, "weekday": weekday_name, "generation": generation,
                        "file": qwen_path.name, "title": title_excerpt, "source": "manual-template", "run": run_name})
        PEMANTIK_LOG_FILE.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        upd(stage="opencode", message="OpenCode sesi baru mengeksekusi prompt…",
            run=run_name, qwen_prompt=reply[:20000], qwen_file=qwen_path.name)
        work_dir = PEMANTIK_WORK_DIR / run_name
        work_dir.mkdir(parents=True, exist_ok=True)
        exec_prompt = reply + (
            "\n\nCatatan eksekusi: kerjakan prompt di atas di dalam folder kerja ini "
            "dan simpan hasil akhirnya sebagai file di folder ini (HTML bila berupa templat halaman), "
            "lalu selesai dengan ringkasan singkat."
        )
        exec_log = PEMANTIK_RUNS_DIR / (run_name + "-exec.log")
        try:
            used_model = _pemantik_run_rotating(exec_prompt, work_dir, exec_log)
        except Exception as exc:
            raise RuntimeError(str(exc)[:300] if str(exc) else "OpenCode gagal tanpa model tersedia")
        _pemantik_cleanup_screenshots(work_dir)
        outputs = []
        for fp in sorted(work_dir.rglob("*")):
            if not fp.is_file():
                continue
            rel = fp.relative_to(work_dir)
            if any(part.startswith(".") for part in rel.parts):
                continue
            rel_name = rel.as_posix()
            outputs.append({
                "name": rel_name,
                "size": fp.stat().st_size,
                "url": "/api/pemantik/work-file?run=" + urllib.parse.quote(run_name, safe="")
                       + "&name=" + urllib.parse.quote(rel_name, safe="/"),
            })
            if len(outputs) >= 50:
                break
        preview = next((o for o in outputs if o["name"].lower().endswith(".html")), None)
        upd(status="done", stage="done", message="Selesai.", run=run_name, model=used_model,
            outputs=outputs,
            preview_url=(preview or {}).get("url"),
            preview_name=(preview or {}).get("name"))
    except Exception as exc:
        upd(status="error", stage="error", message=str(exc)[:300])


def _pemantik_manual_thread(job_id, user_prompt):
    def upd(**kw):
        with PEMANTOK_JOBS_LOCK:
            job = PEMANTOK_JOBS.get(job_id)
            if job is not None:
                job.update(kw)

    try:
        lt = time.localtime()
        today_str = time.strftime("%Y-%m-%d", lt)
        weekday_name = _WEEKDAYS_ID[lt.tm_wday]
        num, template_path, generation = _pemantik_template_for_date(lt)
        if template_path is None:
            raise FileNotFoundError("templet hari ini tidak ditemukan: %s %02d" % (generation, num))
        # Manual Otomatis: langsung OpenCode tanpa Qwen; prompt pengguna tetap
        # membawa saringan Kitab 30 aturan. Jalur terjadwal 07.00 tidak berubah.
        try:
            rule_block, _rule_groups = _filtered_rule_block(user_prompt, _pemantik_rulebook_path(generation))
        except Exception:
            rule_block = ""
        reply_parts = [user_prompt]
        if rule_block:
            reply_parts += ["", "ATURAN 30 YANG RELEVAN (sudah disaring server):", rule_block]
        reply_parts += _pemantik_mascot_voice_parts(generation)
        reply = "\n".join(reply_parts).strip()
        run_id = today_str + "-" + time.strftime("%H%M%S")
        run_name = "%s-templet-%02d" % (run_id, num)
        PEMANTIK_RUNS_DIR.mkdir(parents=True, exist_ok=True)
        PEMANTIK_DIR.mkdir(parents=True, exist_ok=True)
        qwen_path = PEMANTIK_RUNS_DIR / (run_name + "-qwen.md")
        qwen_path.write_text(
            "# Prompt Qwen %s (%s) — Templet %02d (manual)\n\nPrompt pengguna:\n%s\n\n---\n\n%s\n"
            % (today_str, weekday_name, num, user_prompt, reply),
            encoding="utf-8",
        )
        title_excerpt = ""
        for line in reply.splitlines():
            clean = line.strip().lstrip("# ").strip()
            if clean:
                title_excerpt = clean[:120]
                break
        history = _pemantik_read_json(PEMANTIK_LOG_FILE, [])
        if not isinstance(history, list):
            history = []
        history.append({"date": today_str, "template": num, "weekday": weekday_name,
                        "file": qwen_path.name, "title": title_excerpt, "source": "manual", "run": run_name})
        PEMANTIK_LOG_FILE.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        upd(stage="opencode", message="OpenCode sesi baru mengeksekusi prompt…",
            run=run_name, qwen_prompt=reply[:20000], qwen_file=qwen_path.name)
        work_dir = PEMANTIK_WORK_DIR / run_name
        work_dir.mkdir(parents=True, exist_ok=True)
        exec_prompt = reply + (
            "\n\nCatatan eksekusi: kerjakan prompt di atas di dalam folder kerja ini "
            "dan simpan hasil akhirnya sebagai file di folder ini (HTML bila berupa templat halaman), "
            "lalu selesai dengan ringkasan singkat."
        )
        exec_log = PEMANTIK_RUNS_DIR / (run_name + "-exec.log")
        try:
            used_model = _pemantik_run_rotating(exec_prompt, work_dir, exec_log)
        except Exception as exc:
            raise RuntimeError(str(exc)[:300] if str(exc) else "OpenCode gagal tanpa model tersedia")
        _pemantik_cleanup_screenshots(work_dir)
        outputs = []
        for fp in sorted(work_dir.rglob("*")):
            if not fp.is_file():
                continue
            rel = fp.relative_to(work_dir)
            if any(part.startswith(".") for part in rel.parts):
                continue
            rel_name = rel.as_posix()
            outputs.append({
                "name": rel_name,
                "size": fp.stat().st_size,
                "url": "/api/pemantik/work-file?run=" + urllib.parse.quote(run_name, safe="")
                       + "&name=" + urllib.parse.quote(rel_name, safe="/"),
            })
            if len(outputs) >= 50:
                break
        preview = next((o for o in outputs if o["name"].lower().endswith(".html")), None)
        upd(status="done", stage="done", message="Selesai.", run=run_name, model=used_model,
            outputs=outputs,
            preview_url=(preview or {}).get("url"),
            preview_name=(preview or {}).get("name"))
    except Exception as exc:
        upd(status="error", stage="error", message=str(exc)[:300])


def _pemantik_latest_qwen():
    lt = time.localtime()
    today_str = time.strftime("%Y-%m-%d", lt)
    num, _tp, _generation = _pemantik_template_for_date(lt)
    scheduled = PEMANTIK_RUNS_DIR / ("%s-templet-%02d.md" % (today_str, num))
    path = None
    kind = "scheduled"
    if scheduled.is_file():
        path = scheduled
    else:
        kind = "last"
        history = _pemantik_read_json(PEMANTIK_LOG_FILE, [])
        if isinstance(history, list):
            for entry in reversed(history):
                if not isinstance(entry, dict):
                    continue
                fname = str(entry.get("file") or "")
                candidate = PEMANTIK_RUNS_DIR / fname if fname else None
                if candidate is not None and candidate.is_file():
                    path = candidate
                    break
    if path is None:
        return None
    text = path.read_text(encoding="utf-8", errors="ignore")
    parts = text.split("\n---\n\n", 1)
    body = (parts[1] if len(parts) == 2 else text).strip()
    return {"file": path.name, "body": body, "kind": kind, "date": today_str, "template": num}


def _pemantik_save_qwen_edit(file_name, body):
    if not file_name or "/" in file_name or "\\" in file_name or file_name in (".", ".."):
        raise ValueError("Nama file tidak valid")
    path = PEMANTIK_RUNS_DIR / file_name
    if not path.is_file():
        raise FileNotFoundError("File prompt Qwen tidak ditemukan")
    text = path.read_text(encoding="utf-8", errors="ignore")
    marker = "\n---\n\n"
    idx = text.find(marker)
    if idx < 0:
        raise ValueError("Format file prompt tidak valid")
    head = text[:idx + len(marker)]
    path.write_text(head + str(body or "").strip() + "\n", encoding="utf-8")
    return path.name


def _pemantik_latest_exec():
    try:
        run_dirs = sorted(
            [p for p in PEMANTIK_WORK_DIR.iterdir() if p.is_dir()],
            key=lambda p: p.stat().st_mtime, reverse=True,
        )
    except Exception:
        return None
    for run_dir in run_dirs:
        outputs = []
        for fp in sorted(run_dir.rglob("*")):
            if not fp.is_file():
                continue
            rel = fp.relative_to(run_dir)
            if rel.parts[0] == "screenshots" or (len(rel.parts) == 1 and rel.name.startswith("verify.")) or any(part.startswith(".") for part in rel.parts):
                continue
            rel_name = rel.as_posix()
            outputs.append({
                "name": rel_name,
                "size": fp.stat().st_size,
                "url": "/api/pemantik/work-file?run=" + urllib.parse.quote(run_dir.name, safe="")
                       + "&name=" + urllib.parse.quote(rel_name, safe="/"),
            })
            if len(outputs) >= 50:
                break
        if not outputs:
            continue
        preview = next((o for o in outputs if o["name"].lower().endswith(".html")), None)
        body = ""
        for cand_name in (run_dir.name + "-qwen.md", run_dir.name + ".md"):
            cand = PEMANTIK_RUNS_DIR / cand_name
            if cand.is_file():
                text = cand.read_text(encoding="utf-8", errors="ignore")
                parts = text.split("\n---\n\n", 1)
                body = (parts[1] if len(parts) == 2 else text).strip()
                break
        return {
            "run": run_dir.name,
            "outputs": outputs,
            "preview_url": (preview or {}).get("url"),
            "preview_name": (preview or {}).get("name"),
            "qwen_prompt": body[:20000],
        }
    return None


def _pemantik_delete_run(run_name):
    if not run_name or "/" in run_name or "\\" in run_name or run_name in (".", ".."):
        raise ValueError("Nama run tidak valid")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", run_name):
        raise ValueError("Nama run tidak valid")
    work_dir = PEMANTIK_WORK_DIR / run_name
    removed_work = False
    if work_dir.is_dir():
        shutil.rmtree(work_dir, ignore_errors=True)
        removed_work = not work_dir.exists()
    removed_files = 0
    if PEMANTIK_RUNS_DIR.is_dir():
        for fp in sorted(PEMANTIK_RUNS_DIR.glob(run_name + "*")):
            if fp.is_file():
                fp.unlink(missing_ok=True)
                removed_files += 1
    history = _pemantik_read_json(PEMANTIK_LOG_FILE, [])
    removed_entries = 0
    if isinstance(history, list):
        kept = []
        for entry in history:
            if isinstance(entry, dict) and (entry.get("run") == run_name or str(entry.get("file") or "").startswith(run_name)):
                removed_entries += 1
                continue
            kept.append(entry)
        if removed_entries:
            PEMANTIK_LOG_FILE.write_text(json.dumps(kept, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"run": run_name, "work_removed": removed_work, "files_removed": removed_files, "log_entries_removed": removed_entries}


def _pemantik_loop():
    try:
        if not PEMANTIK_STATE_FILE.is_file():
            PEMANTIK_DIR.mkdir(parents=True, exist_ok=True)
            lt0 = time.localtime()
            init_fired = time.strftime("%Y-%m-%d", lt0) if lt0.tm_hour >= PEMANTIK_HOUR else ""
            PEMANTIK_STATE_FILE.write_text(
                json.dumps({"last_fired": init_fired, "last_attempt_epoch": 0, "last_error": ""}, indent=2) + "\n",
                encoding="utf-8",
            )
    except Exception:
        pass
    while True:
        try:
            lt = time.localtime()
            today_str = time.strftime("%Y-%m-%d", lt)
            state = _pemantik_read_json(PEMANTIK_STATE_FILE, {})
            if not isinstance(state, dict):
                state = {}
            if lt.tm_hour >= PEMANTIK_HOUR and state.get("last_fired") != today_str:
                last_attempt = float(state.get("last_attempt_epoch") or 0)
                if time.time() - last_attempt >= 1800:
                    state["last_attempt_epoch"] = time.time()
                    state["last_error"] = ""
                    try:
                        PEMANTIK_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    except Exception:
                        pass
                    try:
                        _pemantik_fire_once()
                    except Exception as exc:
                        try:
                            state2 = _pemantik_read_json(PEMANTIK_STATE_FILE, {})
                            if not isinstance(state2, dict):
                                state2 = {}
                            state2["last_error"] = str(exc)[:300]
                            PEMANTIK_STATE_FILE.write_text(json.dumps(state2, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                        except Exception:
                            pass
            # Tahap OpenCode pukul 08.00: kirim prompt Qwen hari ini (sekali per hari)
            try:
                state_now = _pemantik_read_json(PEMANTIK_STATE_FILE, {})
                if not isinstance(state_now, dict):
                    state_now = {}
                if (lt.tm_hour >= PEMANTIK_SEND_HOUR and state_now.get("sent_date") != today_str
                        and not _PEMANTIK_SENDING["active"]):
                    last_send = float(state_now.get("last_send_epoch") or 0)
                    if time.time() - last_send >= 1800:
                        num_today, _tp, _generation = _pemantik_template_for_date(lt)
                        run_file = PEMANTIK_RUNS_DIR / ("%s-templet-%02d.md" % (today_str, num_today))
                        if run_file.is_file():
                            state_now["last_send_epoch"] = time.time()
                            state_now["last_send_error"] = ""
                            try:
                                PEMANTIK_STATE_FILE.write_text(json.dumps(state_now, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                            except Exception:
                                pass
                            _PEMANTIK_SENDING["active"] = True

                            def _deliver_and_clear():
                                try:
                                    _pemantik_deliver_once()
                                except Exception as exc:
                                    try:
                                        st = _pemantik_read_json(PEMANTIK_STATE_FILE, {})
                                        if not isinstance(st, dict):
                                            st = {}
                                        st["last_send_error"] = str(exc)[:300]
                                        PEMANTIK_STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                                    except Exception:
                                        pass
                                finally:
                                    _PEMANTIK_SENDING["active"] = False

                            threading.Thread(target=_deliver_and_clear, daemon=True).start()
            except Exception:
                pass
        except Exception:
            pass
        time.sleep(20)


def _oc_warmup_loop():
    while True:
        try:
            _oc_serve_rec(DEFAULT_USER_ID)
        except Exception:
            pass
        time.sleep(60)


def main():
    https_server = http.server.ThreadingHTTPServer((HOST, PORT), Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain("cert.pem", "key.pem")
    https_server.socket = context.wrap_socket(https_server.socket, server_side=True)
    http_server = http.server.ThreadingHTTPServer((HOST, HTTP_PORT), Handler)
    threading.Thread(target=http_server.serve_forever, daemon=True).start()
    threading.Thread(target=_oc_warmup_loop, daemon=True).start()
    threading.Thread(target=_pemantik_loop, daemon=True).start()
    print(f"HTTPS + PIN login ready at https://{HOST}:{PORT}", flush=True)
    print(f"HTTP + PIN login ready at http://{HOST}:{HTTP_PORT}", flush=True)
    https_server.serve_forever()


if __name__ == "__main__":
    main()
