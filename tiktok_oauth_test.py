"""Offline tests for tiktok_oauth.py — fake transports, no network, no real secrets.
Run: python3 tiktok_oauth_test.py
"""
import json
import os
import stat
import sys
import tempfile
import time
import urllib.parse

TMP = tempfile.mkdtemp(prefix="tiktok-test-")
os.environ["OLYPHANTS_TIKTOK_DIR"] = TMP
os.environ["TIKTOK_CLIENT_KEY"] = "test-client-key"
os.environ["TIKTOK_CLIENT_SECRET"] = "test-secret-do-not-print"
os.environ["TIKTOK_REDIRECT_URI"] = "https://example.com/api/tiktok/callback"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiktok_oauth as tk  # noqa: E402

FAILURES = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(extra)) if (extra and not cond) else ""))
    if not cond:
        FAILURES.append(name)


def make_video(path, nbytes=25):
    with open(path, "wb") as fh:
        fh.write(b"x" * nbytes)
    return path


def token_resp(access="act.fake", refresh="rft.fake1"):
    return {
        "access_token": access,
        "refresh_token": refresh,
        "expires_in": 7200,
        "refresh_expires_in": 86400,
        "open_id": "oid-fake-1",
        "scope": tk.SCOPES,
        "token_type": "Bearer",
    }


# ---- 1. Authorize URL shape -------------------------------------------------
state = tk.create_state("sess-123", "user_001")
url = tk.build_authorize_url(state)
q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
check("authorize.host", urllib.parse.urlparse(url).netloc == "www.tiktok.com")
check("authorize.path", urllib.parse.urlparse(url).path == "/v2/auth/authorize/")
check("authorize.client_key", q.get("client_key") == ["test-client-key"])
check("authorize.response_type", q.get("response_type") == ["code"])
check("authorize.redirect_uri", q.get("redirect_uri") == ["https://example.com/api/tiktok/callback"])
check("authorize.state", q.get("state") == [state])
scope = (q.get("scope") or [""])[0]
check("authorize.scopes", all(s in scope for s in ("user.info.basic", "video.upload", "video.publish")), scope)

# ---- 2. State single-use + binding ------------------------------------------
check("state.valid_once", tk.consume_state(state, "sess-123") == "user_001")
check("state.replay_fails", tk.consume_state(state, "sess-123") == "")
s2 = tk.create_state("sess-123", "user_001")
check("state.wrong_session_fails", tk.consume_state(s2, "sess-WRONG") == "")
s3 = tk.create_state("sess-123", "user_001")
data = tk._load_json(tk._state_file())
data[s3]["expires"] = time.time() - 1
tk._save_json(tk._state_file(), data)
check("state.expired_fails", tk.consume_state(s3, "sess-123") == "")

# ---- 3. Exchange success + storage ------------------------------------------
captured = {}


def fake_form_ok(url, data):
    captured["url"] = url
    captured["data"] = dict(data)
    return token_resp()


result = tk.exchange_code("code-abc", post_form=fake_form_ok)
check("exchange.url", captured["url"] == tk.TOKEN_URL)
check("exchange.grant", captured["data"].get("grant_type") == "authorization_code")
check("exchange.redirect_exact", captured["data"].get("redirect_uri") == "https://example.com/api/tiktok/callback")
check("exchange.code_sent", captured["data"].get("code") == "code-abc")
tok_file = tk._token_file()
check("token.file_exists", tok_file.is_file())
check("token.file_mode_0600", stat.S_IMODE(tok_file.stat().st_mode) == 0o600, oct(stat.S_IMODE(tok_file.stat().st_mode)))
st = tk.status()
check("status.connected", st["connected"] and st["access_valid"])
check("status.no_token_leak", "act.fake" not in json.dumps(result) and "test-secret" not in json.dumps(result))
check("status.no_secret_leak", "test-secret" not in json.dumps(st) and "act.fake" not in json.dumps(st))

# ---- 4. Exchange error passthrough ------------------------------------------
def fake_form_err(url, data):
    return {"error": "invalid_grant", "error_description": "bad code", "log_id": "LOG123"}


try:
    tk.exchange_code("bad", post_form=fake_form_err)
    check("exchange.error_raises", False)
except tk.TikTokAPIError as exc:
    check("exchange.error_raises", exc.code == "invalid_grant" and exc.log_id == "LOG123")
    check("exchange.error_no_leak", "test-secret" not in str(exc) and "act.fake" not in str(exc))

# ---- 5. Refresh rotation ------------------------------------------------------
tok = tk._load_json(tk._token_file())
tok["expires_at"] = time.time() - 10
tk._save_json(tk._token_file(), tok)
refresh_captured = {}


def fake_refresh(url, data):
    refresh_captured["data"] = dict(data)
    return token_resp(access="act.fake2", refresh="rft.fake2")


new_access = tk.ensure_access_token(post_form=fake_refresh)
check("refresh.new_access", new_access == "act.fake2")
check("refresh.grant", refresh_captured["data"].get("grant_type") == "refresh_token")
check("refresh.rotated_stored", tk._load_token().get("refresh_token") == "rft.fake2")

# ---- 6. Refresh invalid_grant clears + reauth ---------------------------------
def fake_refresh_bad(url, data):
    return {"error": "invalid_grant", "error_description": "expired", "log_id": "LOG9"}


try:
    tk.refresh_access_token(post_form=fake_refresh_bad)
    check("refresh.invalid_grant", False)
except tk.TikTokAuthError as exc:
    check("refresh.invalid_grant", exc.code == "reauth_required")
check("refresh.cleared_after_invalid", not tk._token_file().exists())

# ---- 7. Missing config ----------------------------------------------------------
saved_secret = os.environ.pop("TIKTOK_CLIENT_SECRET", "")
try:
    tk.exchange_code("x", post_form=fake_form_ok)
    check("config.missing_secret_raises", False)
except tk.TikTokConfigError:
    check("config.missing_secret_raises", True)
os.environ["TIKTOK_CLIENT_SECRET"] = saved_secret

# ---- 8. Draft upload (inbox) ----------------------------------------------------
tk.exchange_code("code-abc", post_form=fake_form_ok)
video = make_video(os.path.join(TMP, "clip.mp4"), 25)
init_calls = []
put_calls = []


def fake_post_json_ok(url, headers, obj):
    init_calls.append((url, dict(headers), dict(obj)))
    if "creator_info" in url:
        return {"data": {"privacy_level_options": ["SELF_ONLY"]}, "error": {"code": "ok", "message": ""}}
    if "inbox" in url:
        return {"data": {"publish_id": "v_inbox_1", "upload_url": "https://upload.example/x"},
                "error": {"code": "ok", "message": ""}}
    return {"data": {"publish_id": "v_pub_1", "upload_url": "https://upload.example/y"},
            "error": {"code": "ok", "message": ""}}


def fake_put(url, headers, data):
    put_calls.append((url, dict(headers), bytes(data)))
    return 200


res = tk.upload_draft(video, post_json=fake_post_json_ok, put_bytes=fake_put)
check("draft.publish_id", res["publish_id"] == "v_inbox_1" and res["mode"] == "draft")
check("draft.init_url", init_calls[-1][0] == tk.INBOX_INIT_URL)
check("draft.init_auth", init_calls[-1][1].get("Authorization", "").startswith("Bearer act."))
body = init_calls[-1][2]
check("draft.source_info", body.get("source_info", {}).get("source") == "FILE_UPLOAD"
      and body["source_info"].get("video_size") == 25
      and body["source_info"].get("total_chunk_count") == 1, body)
check("draft.put_range", put_calls[-1][1].get("Content-Range") == "bytes 0-24/25")
check("draft.put_bytes", len(put_calls[-1][2]) == 25)

# ---- 9. Direct post: consent gate ----------------------------------------------
init_calls.clear(); put_calls.clear()
try:
    tk.direct_post(video, {"privacy_level": "SELF_ONLY", "title": "t"}, consent=False,
                   post_json=fake_post_json_ok, put_bytes=fake_put)
    check("direct.consent_required", False)
except tk.TikTokAPIError as exc:
    check("direct.consent_required", exc.code == "consent_required")
check("direct.consent_no_calls", len(init_calls) == 0 and len(put_calls) == 0)

# ---- 10. Direct post: privacy mismatch ------------------------------------------
init_calls.clear(); put_calls.clear()
try:
    tk.direct_post(video, {"privacy_level": "PUBLIC_TO_EVERYONE", "title": "t"}, consent=True,
                   post_json=fake_post_json_ok, put_bytes=fake_put)
    check("direct.privacy_mismatch", False)
except tk.TikTokAPIError as exc:
    check("direct.privacy_mismatch", exc.code == "privacy_level_option_mismatch")
check("direct.privacy_no_init", all("video/init" not in u for (u, _, _) in init_calls))

# ---- 11. Direct post success ------------------------------------------------------
init_calls.clear(); put_calls.clear()
res = tk.direct_post(video, {"privacy_level": "SELF_ONLY", "title": "Halo #olyphants"}, consent=True,
                     post_json=fake_post_json_ok, put_bytes=fake_put)
check("direct.publish_id", res["publish_id"] == "v_pub_1" and res["mode"] == "direct")
video_inits = [(u, b) for (u, _, b) in init_calls if "video/init" in u]
check("direct.init_url", bool(video_inits) and video_inits[-1][0] == tk.VIDEO_INIT_URL)
check("direct.post_info", video_inits[-1][1].get("post_info", {}).get("privacy_level") == "SELF_ONLY"
      and video_inits[-1][1].get("post_info", {}).get("title") == "Halo #olyphants")

# ---- 12. Creator info error passthrough --------------------------------------------
def fake_creator_err(url, headers, obj):
    return {"data": {}, "error": {"code": "scope_not_authorized", "message": "no scope", "log_id": "L7"}}


try:
    tk.creator_info(post_json=fake_creator_err)
    check("creator.error_passthrough", False)
except tk.TikTokAPIError as exc:
    check("creator.error_passthrough", exc.code == "scope_not_authorized" and exc.log_id == "L7")

print("---")
if FAILURES:
    print("FAILURES:", FAILURES)
    sys.exit(1)
print("ALL TESTS PASSED")
