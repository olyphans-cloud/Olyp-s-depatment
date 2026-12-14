"""TikTok Login Kit (OAuth 2.0) + Content Posting API client for OLYPHANTS.

Endpoints verified against official TikTok for Developers docs:
- Authorize:  https://www.tiktok.com/v2/auth/authorize/
- Token:      POST https://open.tiktokapis.com/v2/oauth/token/
- Draft:      POST https://open.tiktokapis.com/v2/post/publish/inbox/video/init/  (video.upload)
- Direct:     POST https://open.tiktokapis.com/v2/post/publish/video/init/        (video.publish)
- Creator:    POST https://open.tiktokapis.com/v2/post/publish/creator_info/query/

Security invariants:
- Client secret and tokens live server-side only (files under .tiktok/, mode 0600).
- Secrets are never returned to the frontend and never logged.
- Credentials come from environment variables (optionally a local
  .tiktok/tiktok.env file that only fills variables not already set).
"""
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AUTHORIZE_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
INBOX_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
VIDEO_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
CREATOR_INFO_URL = "https://open.tiktokapis.com/v2/post/publish/creator_info/query/"
SCOPES = "user.info.basic,video.upload,video.publish"
STATE_TTL = 600
CHUNK_SIZE = 10_000_000
_lock = threading.Lock()


class TikTokConfigError(Exception):
    pass


class TikTokAuthError(Exception):
    def __init__(self, code, message=""):
        super().__init__(code)
        self.code = code
        self.message = message


class TikTokAPIError(Exception):
    def __init__(self, code, message="", log_id=""):
        super().__init__(code)
        self.code = code
        self.message = message
        self.log_id = log_id


def _tiktok_dir():
    return Path(os.environ.get("OLYPHANTS_TIKTOK_DIR", str(ROOT / ".tiktok")))


def _state_file():
    return _tiktok_dir() / "oauth_state.json"


def _token_file():
    return _tiktok_dir() / "token.json"


def _env_file():
    return _tiktok_dir() / "tiktok.env"


def _load_env_file():
    """Fill missing env vars from .tiktok/tiktok.env (names-only loader, like
    ai_orchestrator.loader). Never overrides variables already present."""
    try:
        lines = _env_file().read_text(encoding="utf-8").splitlines()
    except Exception:
        return
    for ln in lines:
        ln = ln.strip()
        if not ln or ln.startswith("#") or "=" not in ln:
            continue
        key, value = ln.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def config():
    _load_env_file()
    return {
        "client_key": os.environ.get("TIKTOK_CLIENT_KEY", "").strip(),
        "client_secret": os.environ.get("TIKTOK_CLIENT_SECRET", "").strip(),
        "redirect_uri": os.environ.get("TIKTOK_REDIRECT_URI", "").strip(),
    }


def is_configured(cfg=None):
    cfg = cfg or config()
    return bool(cfg["client_key"] and cfg["client_secret"] and cfg["redirect_uri"])


def _load_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_json(path, data):
    _tiktok_dir().mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.chmod(0o600)
    os.replace(tmp, path)


# ---------------- OAuth state (CSRF protection, bound to dashboard session) ----------------

def create_state(session_token, user_id):
    state = secrets.token_urlsafe(32)
    now = time.time()
    with _lock:
        states = _load_json(_state_file())
        states = {
            k: v for k, v in states.items()
            if isinstance(v, dict) and v.get("expires", 0) > now
        }
        states[state] = {
            "expires": now + STATE_TTL,
            "user_id": str(user_id or ""),
            "auth": str(session_token or ""),
        }
        _save_json(_state_file(), states)
    return state


def consume_state(state, session_token):
    """Single-use validation of a state bound to the dashboard session token.
    Returns the bound user_id, or '' when invalid/expired/mismatched."""
    if not state:
        return ""
    now = time.time()
    with _lock:
        states = _load_json(_state_file())
        entry = states.get(state)
        states = {
            k: v for k, v in states.items()
            if isinstance(v, dict) and v.get("expires", 0) > now
        }
        states.pop(state, None)
        _save_json(_state_file(), states)
    if not isinstance(entry, dict) or entry.get("expires", 0) < now:
        return ""
    expected_auth = str(entry.get("auth") or "")
    uid = str(entry.get("user_id") or "")
    if (
        expected_auth
        and uid
        and session_token
        and secrets.compare_digest(expected_auth, session_token)
    ):
        return uid
    return ""


def build_authorize_url(state, cfg=None):
    cfg = cfg or config()
    if not cfg["client_key"] or not cfg["redirect_uri"]:
        raise TikTokConfigError("not_configured")
    params = [
        ("client_key", cfg["client_key"]),
        ("scope", SCOPES),
        ("response_type", "code"),
        ("redirect_uri", cfg["redirect_uri"]),
        ("state", state),
    ]
    return AUTHORIZE_URL + "?" + urllib.parse.urlencode(params)


# ---------------- HTTP transports (injectable for offline tests) ----------------

def _read_json_response(req):
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read().decode("utf-8") or "{}")
        except Exception:
            raise TikTokAPIError("http_%s" % exc.code, "HTTP error") from None
    except TikTokAPIError:
        raise
    except Exception:
        raise TikTokAPIError("network_error", "TikTok tidak dapat dihubungi") from None


def _default_post_form(url, data):
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Cache-Control": "no-cache",
        },
    )
    return _read_json_response(req)


def _default_post_json(url, headers, obj):
    body = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST", headers=dict(headers))
    return _read_json_response(req)


def _default_put(url, headers, data):
    req = urllib.request.Request(url, data=data, method="PUT", headers=dict(headers))
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except Exception:
        raise TikTokAPIError("network_error", "Upload ke TikTok gagal dihubungi") from None


def _token_error(resp):
    code = str(resp.get("error") or "")
    if not code or code == "ok":
        return None
    return TikTokAPIError(
        code,
        str(resp.get("error_description") or ""),
        str(resp.get("log_id") or resp.get("logid") or ""),
    )


def _posting_error(resp):
    err = resp.get("error") if isinstance(resp, dict) else None
    if not isinstance(err, dict):
        return TikTokAPIError("invalid_response", "Respons TikTok tidak valid")
    code = str(err.get("code") or "")
    if code == "ok":
        return None
    return TikTokAPIError(
        code or "unknown_error",
        str(err.get("message") or ""),
        str(err.get("log_id") or err.get("logid") or ""),
    )


# ---------------- Token storage & lifecycle ----------------

def _save_token_response(resp, previous=None):
    previous = previous or {}
    now = time.time()
    data = {
        "access_token": str(resp.get("access_token") or ""),
        "refresh_token": str(resp.get("refresh_token") or previous.get("refresh_token") or ""),
        "open_id": str(resp.get("open_id") or previous.get("open_id") or ""),
        "scope": str(resp.get("scope") or previous.get("scope") or ""),
        "token_type": str(resp.get("token_type") or "Bearer"),
        "expires_at": now + int(resp.get("expires_in") or 0),
        "refresh_expires_at": now + int(resp.get("refresh_expires_in") or 0),
        "updated_at": now,
    }
    with _lock:
        _save_json(_token_file(), data)
    return data


def _load_token():
    return _load_json(_token_file())


def clear_token():
    with _lock:
        try:
            _token_file().unlink(missing_ok=True)
        except Exception:
            pass


def status():
    """Public status for the dashboard. Never includes token values."""
    cfg = config()
    tok = _load_token()
    now = time.time()
    has_access = bool(tok.get("access_token"))
    access_valid = bool(has_access and tok.get("expires_at", 0) > now)
    refresh_valid = bool(tok.get("refresh_token")) and (
        not tok.get("refresh_expires_at") or tok.get("refresh_expires_at", 0) > now
    )
    return {
        "configured": is_configured(cfg),
        "connected": bool(has_access or refresh_valid),
        "access_valid": access_valid,
        "scopes": str(tok.get("scope") or ""),
        "access_expires_at": tok.get("expires_at", 0),
        "refresh_expires_at": tok.get("refresh_expires_at", 0),
    }


def exchange_code(code, cfg=None, post_form=None):
    cfg = cfg or config()
    if not is_configured(cfg):
        raise TikTokConfigError("not_configured")
    if not code:
        raise TikTokAPIError("invalid_request", "Authorization code kosong")
    transport = post_form or _default_post_form
    resp = transport(
        TOKEN_URL,
        {
            "client_key": cfg["client_key"],
            "client_secret": cfg["client_secret"],
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": cfg["redirect_uri"],
        },
    )
    if not isinstance(resp, dict):
        raise TikTokAPIError("invalid_response", "Respons TikTok tidak valid")
    err = _token_error(resp)
    if err:
        raise err
    if not resp.get("access_token"):
        raise TikTokAPIError("invalid_response", "Access token tidak tersedia")
    _save_token_response(resp)
    return status()


def refresh_access_token(cfg=None, post_form=None):
    cfg = cfg or config()
    if not cfg["client_key"] or not cfg["client_secret"]:
        raise TikTokConfigError("not_configured")
    current = _load_token()
    refresh_token = str(current.get("refresh_token") or "")
    if not refresh_token:
        raise TikTokAuthError("not_connected", "Belum terhubung ke TikTok")
    transport = post_form or _default_post_form
    resp = transport(
        TOKEN_URL,
        {
            "client_key": cfg["client_key"],
            "client_secret": cfg["client_secret"],
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        },
    )
    if not isinstance(resp, dict):
        raise TikTokAPIError("invalid_response", "Respons TikTok tidak valid")
    err = _token_error(resp)
    if err:
        if err.code in ("invalid_grant",):
            clear_token()
            raise TikTokAuthError("reauth_required", "Sesi TikTok berakhir, hubungkan ulang") from None
        raise err
    if not resp.get("access_token"):
        raise TikTokAPIError("invalid_response", "Access token tidak tersedia")
    saved = _save_token_response(resp, previous=current)
    return saved


def ensure_access_token(cfg=None, post_form=None):
    tok = _load_token()
    if tok.get("access_token") and tok.get("expires_at", 0) - time.time() > 300:
        return str(tok["access_token"])
    if tok.get("refresh_token"):
        saved = refresh_access_token(cfg=cfg, post_form=post_form)
        return str(saved["access_token"])
    raise TikTokAuthError("not_connected", "Belum terhubung ke TikTok")


# ---------------- Content Posting API ----------------

def _bearer_headers(access_token):
    return {
        "Authorization": "Bearer " + access_token,
        "Content-Type": "application/json; charset=UTF-8",
    }


def creator_info(cfg=None, post_form=None, post_json=None):
    access_token = ensure_access_token(cfg=cfg, post_form=post_form)
    transport = post_json or _default_post_json
    resp = transport(CREATOR_INFO_URL, _bearer_headers(access_token), {})
    if not isinstance(resp, dict):
        raise TikTokAPIError("invalid_response", "Respons TikTok tidak valid")
    err = _posting_error(resp)
    if err:
        raise err
    data = resp.get("data")
    return data if isinstance(data, dict) else {}


def _init_upload(url, access_token, source_info, post_info=None, post_json=None):
    body = {"source_info": source_info}
    if post_info is not None:
        body = {"post_info": post_info, "source_info": source_info}
    transport = post_json or _default_post_json
    resp = transport(url, _bearer_headers(access_token), body)
    if not isinstance(resp, dict):
        raise TikTokAPIError("invalid_response", "Respons TikTok tidak valid")
    err = _posting_error(resp)
    if err:
        raise err
    data = resp.get("data")
    if not isinstance(data, dict) or not data.get("publish_id"):
        raise TikTokAPIError("invalid_response", "publish_id tidak tersedia")
    return data


def _upload_file(upload_url, file_path, put_bytes=None):
    transport = put_bytes or _default_put
    path = Path(file_path)
    size = path.stat().st_size
    if size <= 0:
        raise TikTokAPIError("invalid_param", "File video kosong")
    chunk_size = min(size, CHUNK_SIZE)
    offset = 0
    with path.open("rb") as handle:
        while offset < size:
            chunk = handle.read(min(chunk_size, size - offset))
            if not chunk:
                break
            headers = {
                "Content-Type": "video/mp4",
                "Content-Length": str(len(chunk)),
                "Content-Range": "bytes %d-%d/%d" % (offset, offset + len(chunk) - 1, size),
            }
            status_code = transport(upload_url, headers, chunk)
            if not (200 <= int(status_code) < 300):
                raise TikTokAPIError("upload_failed", "Upload chunk gagal (HTTP %s)" % status_code)
            offset += len(chunk)


def _file_source_info(file_path):
    size = Path(file_path).stat().st_size
    chunk_size = min(size, CHUNK_SIZE)
    total = (size + chunk_size - 1) // chunk_size if chunk_size else 0
    return {
        "source": "FILE_UPLOAD",
        "video_size": size,
        "chunk_size": chunk_size,
        "total_chunk_count": total,
    }


def upload_draft(file_path, cfg=None, post_form=None, post_json=None, put_bytes=None):
    """Upload a video as a TikTok inbox draft (scope video.upload).
    The user finishes editing/posting inside TikTok."""
    access_token = ensure_access_token(cfg=cfg, post_form=post_form)
    data = _init_upload(
        INBOX_INIT_URL,
        access_token,
        _file_source_info(file_path),
        post_json=post_json,
    )
    if data.get("upload_url"):
        _upload_file(str(data["upload_url"]), file_path, put_bytes=put_bytes)
    return {"publish_id": str(data.get("publish_id") or ""), "mode": "draft"}


def direct_post(file_path, post_info, consent=False, cfg=None, post_form=None, post_json=None, put_bytes=None):
    """Directly post a video (scope video.publish).
    Requires explicit user consent and a privacy_level that the creator
    account actually offers (validated via creator_info/query)."""
    if not consent:
        raise TikTokAPIError("consent_required", "Persetujuan pengguna wajib (consent=true)")
    info = creator_info(cfg=cfg, post_form=post_form, post_json=post_json)
    options = info.get("privacy_level_options") or []
    privacy = str((post_info or {}).get("privacy_level") or "")
    if not privacy:
        raise TikTokAPIError("invalid_param", "privacy_level wajib diisi")
    if options and privacy not in options:
        raise TikTokAPIError(
            "privacy_level_option_mismatch",
            "privacy_level tidak termasuk pilihan akun kreator",
        )
    title = str((post_info or {}).get("title") or "")
    if len(title) > 2200:
        raise TikTokAPIError("invalid_param", "Judul maksimal 2200 karakter")
    access_token = ensure_access_token(cfg=cfg, post_form=post_form)
    data = _init_upload(
        VIDEO_INIT_URL,
        access_token,
        _file_source_info(file_path),
        post_info=dict(post_info),
        post_json=post_json,
    )
    if data.get("upload_url"):
        _upload_file(str(data["upload_url"]), file_path, put_bytes=put_bytes)
    return {"publish_id": str(data.get("publish_id") or ""), "mode": "direct"}
