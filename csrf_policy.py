import secrets
from typing import Any, Callable, Mapping, Optional

CSRF_HEADER = "X-CSRF-Token"
DENIED_BODY = {"ok": False, "message": "Permintaan tidak valid."}

STATE_CHANGING_ENDPOINTS = frozenset({
    "/api/permissions/decide",
    "/api/permissions/revoke",
    "/api/emergency/stop",
    "/api/emergency/clear",
    "/api/risk/report",
    "/api/owner-directive/issue",
    "/api/owner-directive/revoke",
    "/api/orchestrator/action",
    "/api/workspace/create",
    "/api/workspace/rename",
    "/api/workspace/open",
    "/api/workspace/close",
    "/api/workspace/delete",
    "/api/workspace/delete-folder",
    "/api/projects/delete",
    "/api/integration/dana/connect",
    "/api/integration/telegram/permissions",
    "/api/integration/telegram/send",
    "/api/olyphants-code/run",
    "/api/opencode/run",
    "/api/olyphants-code/stream",
    "/api/opencode/stream",
    "/api/logout",
    "/api/auth/pin/change",
})

PIN_CHANGE_ENDPOINTS = frozenset({"/api/auth/pin/change"})


def csrf_from_request(handler, header=None):
    headers = getattr(handler, "headers", None) or {}
    try:
        value = headers.get(header or CSRF_HEADER)
    except Exception:
        value = None
    return str(value or "").strip()


def csrf_ok(handler, record=None, *, token=None):
    expected = str((record or {}).get("csrf") or "")
    supplied = str(token if token is not None else csrf_from_request(handler))
    return bool(expected and supplied and secrets.compare_digest(expected, supplied))


def require_csrf(handler, record=None, *, event="csrf_denied", style="error", on_denied=None, token=None):
    if csrf_ok(handler, record, token=token):
        return True
    if on_denied is not None:
        on_denied(403)
    else:
        reply = getattr(handler, "json_reply", None)
        if callable(reply):
            body = dict(DENIED_BODY)
            if style == "error":
                body = {"error": "Permintaan tidak valid."}
            reply(403, body)
    return False


def scan_endpoint_coverage(source):
    missing = []
    lines = str(source).splitlines()
    blocks = []
    current = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("if path ") and line.startswith("        if path "):
            current = {"header": stripped, "body": []}
            blocks.append(current)
        elif current is not None:
            current["body"].append(stripped)
    for endpoint in sorted(STATE_CHANGING_ENDPOINTS):
        matched = [block for block in blocks if endpoint in block["header"]]
        if not matched or not any("require_csrf" in line for line in matched[0]["body"]):
            missing.append(endpoint)
    return missing
