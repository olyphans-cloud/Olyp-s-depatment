import hashlib
import json
import os
import secrets
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Optional

DENY = "DENY"

ALLOW = "ALLOW"
HALT = "HALT"
CLEAR = "CLEAR"
UNKNOWN = "UNKNOWN"

BLOCKED_CLEAR_SOURCES = ("telegram", "ai", "agent", "bot", "scheduler", "background", "system")
NO_CSRF_SOURCES = ("scheduler", "background", "system")


@dataclass
class EmergencyContext:
    actor: str = ""
    owner_id: str = ""
    session_token: str = ""
    csrf_token: str = ""
    pin: str = ""
    reason: str = ""
    source: str = "web"
    session_resolver: Optional[Callable[[str], Optional[Mapping[str, Any]]]] = None
    pin_verifier: Optional[Callable[[str, str], bool]] = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def public(self):
        return {
            "actor": str(self.actor or ""),
            "owner_id": str(self.owner_id or ""),
            "source": str(self.source or "web"),
            "reason": str(self.reason or "")[:200],
            "has_session": bool(self.session_token),
            "has_csrf": bool(self.csrf_token),
            "has_pin": bool(self.pin),
        }


def _orch_dir():
    return Path(os.environ.get("OLYPHANTS_ORCH_DIR", str(Path(__file__).resolve().parent / ".orchestrator"))).resolve()


def append_audit(path, record):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    previous = ""
    if target.exists():
        try:
            lines = target.read_bytes().splitlines()
            if lines:
                previous = json.loads(lines[-1].decode("utf-8")).get("entry_hash", "")
        except Exception:
            previous = ""
    entry = dict(record)
    entry["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    entry["prev_hash"] = str(previous or "")
    canonical = json.dumps(entry, ensure_ascii=False, sort_keys=True)
    entry["entry_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    try:
        os.chmod(target, 0o600)
    except OSError:
        pass
    return entry


def read_audit(path):
    target = Path(path)
    if not target.exists():
        return []
    rows = []
    for line in target.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except Exception:
            rows.append({"malformed": True})
    return rows


def _default_task_stopper(reason, actor, source):
    import sqlite3

    db_path = _orch_dir() / "orchestrator.db"
    if not db_path.exists():
        return {"ok": True, "cancelled": 0}
    conn = None
    try:
        conn = sqlite3.connect(str(db_path), timeout=5)
        cursor = conn.execute(
            "UPDATE tasks SET status='CANCELLED', end_reason='EMERGENCY_STOP' "
            "WHERE status IN ('QUEUED','PREPARING','SCHEDULED','RUNNING')"
        )
        conn.commit()
        return {"ok": True, "cancelled": int(cursor.rowcount or 0)}
    except Exception:
        return {"ok": False, "cancelled": 0}
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


class EmergencyController:
    def __init__(self, *, owner_id="", session_resolver=None, pin_verifier=None, audit_sink=None, task_stopper=None, stop_file=None, audit_file=None):
        self.owner_id = str(owner_id or os.environ.get("OLYPHANTS_ORCH_USER_ID", "user_001"))
        self.session_resolver = session_resolver
        self.pin_verifier = pin_verifier
        self.audit_sink = audit_sink or (lambda record: append_audit(self.audit_file, record))
        self.task_stopper = task_stopper if task_stopper is not None else _default_task_stopper
        self.stop_file = Path(stop_file) if stop_file else _orch_dir() / "EMERGENCY_STOP"
        self.audit_file = Path(audit_file) if audit_file else _orch_dir() / "emergency_audit.jsonl"
        self.failures = []
        self._lock = threading.Lock()

    def _failure(self, event, error):
        row = {"event": event, "error": type(error).__name__}
        with self._lock:
            self.failures.append(row)
        try:
            append_audit(self.audit_file.parent / "emergency_failures.jsonl", row)
        except Exception:
            pass
        return row

    def _audit(self, event, ctx, reason="", **extra):
        record = {
            "event": event,
            "actor": str(ctx.actor or ""),
            "owner_id": str(ctx.owner_id or ""),
            "source": str(ctx.source or "web"),
            "reason": str(reason or ctx.reason or "")[:200],
            "request": secrets.token_hex(8),
        }
        record.update(extra)
        try:
            self.audit_sink(record)
            return True
        except Exception as exc:
            self._failure("audit_sink_" + event, exc)
            return False

    def _resolve_owner(self, ctx):
        resolver = ctx.session_resolver or self.session_resolver
        if resolver is None:
            return None, "SESSION_RESOLVER_MISSING"
        if not str(ctx.session_token or ""):
            return None, "SESSION_TOKEN_MISSING"
        try:
            record = resolver(str(ctx.session_token))
        except Exception:
            return None, "SESSION_RESOLVER_FAILED"
        if not isinstance(record, Mapping):
            return None, "OWNER_LOGIN_REQUIRED"
        expires = float(record.get("expires", 0) or 0)
        if expires and expires <= time.time():
            return None, "SESSION_EXPIRED"
        session_user = str(record.get("user_id") or record.get("owner_id") or "")
        actor = str(ctx.actor or "")
        owner = str(ctx.owner_id or self.owner_id)
        if not session_user or session_user != owner or actor != owner:
            return None, "OWNER_LOGIN_MISMATCH"
        return dict(record), ""

    def _csrf_ok(self, ctx, session):
        source = str(ctx.source or "web").lower()
        if source in NO_CSRF_SOURCES:
            return True
        expected = str((session or {}).get("csrf") or "")
        supplied = str(ctx.csrf_token or "")
        return bool(expected and supplied and secrets.compare_digest(expected, supplied))

    def _pin_ok(self, ctx):
        verifier = ctx.pin_verifier or self.pin_verifier
        if verifier is None:
            return False, "PIN_VERIFIER_MISSING"
        if not str(ctx.pin or ""):
            return False, "PIN_MISSING"
        try:
            return bool(verifier(str(ctx.pin), str(ctx.reason or "emergency_clear"))), ""
        except Exception:
            return False, "PIN_VERIFIER_FAILED"

    def is_active(self):
        return self.stop_file.exists()

    def halt(self, context=None, *, actor="", owner_id="", session_token="", csrf_token="", reason="", source="web", session_resolver=None, **kwargs):
        ctx = self._context(context, actor, owner_id, session_token, csrf_token, "", reason, source, session_resolver, kwargs)
        session, error = self._resolve_owner(ctx)
        if error:
            self._audit("emergency_halt_denied", ctx, reason, detail=error)
            return {"ok": False, "decision": DENY, "reason": error, "failures": list(self.failures)}
        if not self._csrf_ok(ctx, session):
            self._audit("emergency_halt_denied", ctx, reason, detail="CSRF_INVALID")
            return {"ok": False, "decision": DENY, "reason": "CSRF_INVALID", "failures": list(self.failures)}
        clean_reason = " ".join(str(reason or ctx.reason or "owner_stop_all").split())[:200] or "owner_stop_all"
        active = self.is_active()
        try:
            self.stop_file.parent.mkdir(parents=True, exist_ok=True)
            self.stop_file.write_text(
                json.dumps({"reason": clean_reason, "actor": str(ctx.actor), "source": str(ctx.source), "ts": time.time()}, sort_keys=True),
                encoding="utf-8",
            )
            os.chmod(self.stop_file, 0o600)
        except Exception as exc:
            self._failure("stop_file_write", exc)
            return {"ok": False, "decision": UNKNOWN, "reason": "STOP_FILE_WRITE_FAILED", "failures": list(self.failures)}
        try:
            self.task_stopper(clean_reason, str(ctx.actor), str(ctx.source))
        except Exception as exc:
            self._failure("tasks_error", exc)
        self._audit("emergency_halt", ctx, clean_reason, already_active=active)
        return {
            "ok": True,
            "decision": HALT,
            "reason": clean_reason,
            "active": True,
            "already_active": active,
            "failures": list(self.failures),
        }

    def clear(self, context=None, *, actor="", owner_id="", session_token="", csrf_token="", pin="", reason="", source="web", session_resolver=None, pin_verifier=None, **kwargs):
        ctx = self._context(context, actor, owner_id, session_token, csrf_token, pin, reason, source, session_resolver, kwargs)
        if pin_verifier is not None:
            ctx.pin_verifier = pin_verifier
        source_name = str(ctx.source or "web").lower()
        if source_name in BLOCKED_CLEAR_SOURCES:
            self._audit("emergency_clear_denied", ctx, ctx.reason, detail="CHANNEL_FORBIDDEN")
            return {"ok": False, "decision": DENY, "reason": "CHANNEL_FORBIDDEN", "failures": list(self.failures)}
        session, error = self._resolve_owner(ctx)
        if error:
            self._audit("emergency_clear_denied", ctx, ctx.reason, detail=error)
            return {"ok": False, "decision": DENY, "reason": error, "failures": list(self.failures)}
        if not self._csrf_ok(ctx, session):
            self._audit("emergency_clear_denied", ctx, ctx.reason, detail="CSRF_INVALID")
            return {"ok": False, "decision": DENY, "reason": "CSRF_INVALID", "failures": list(self.failures)}
        clean_reason = " ".join(str(ctx.reason or "").split())[:200]
        if not clean_reason:
            self._audit("emergency_clear_denied", ctx, "", detail="REASON_REQUIRED")
            return {"ok": False, "decision": DENY, "reason": "REASON_REQUIRED", "failures": list(self.failures)}
        ok, error = self._pin_ok(ctx)
        if not ok:
            self._audit("emergency_clear_denied", ctx, clean_reason, detail=error)
            return {"ok": False, "decision": DENY, "reason": error, "failures": list(self.failures)}
        try:
            if self.stop_file.exists():
                self.stop_file.unlink()
        except Exception as exc:
            self._failure("stop_file_unlink", exc)
            return {"ok": False, "decision": UNKNOWN, "reason": "STOP_FILE_UNLINK_FAILED", "failures": list(self.failures)}
        self._audit("emergency_clear", ctx, clean_reason, pin_verified_server_side=True)
        return {"ok": True, "decision": CLEAR, "reason": clean_reason, "active": False, "failures": list(self.failures)}

    def assert_task_allowed(self, task_id="", source="web", context=None):
        if self.is_active():
            return {
                "ok": False,
                "decision": DENY,
                "reason": "EMERGENCY_STOP_ACTIVE",
                "task_id": str(task_id or ""),
                "source": str(source or "web"),
            }
        return {"ok": True, "decision": ALLOW, "task_id": str(task_id or ""), "source": str(source or "web")}

    admit_task = assert_task_allowed

    def _context(self, context, actor, owner_id, session_token, csrf_token, pin, reason, source, session_resolver, kwargs):
        if isinstance(context, EmergencyContext):
            return context
        if isinstance(context, Mapping):
            return EmergencyContext(**dict(context))
        return EmergencyContext(
            actor=str(actor or ""),
            owner_id=str(owner_id or ""),
            session_token=str(session_token or ""),
            csrf_token=str(csrf_token or ""),
            pin=str(pin or ""),
            reason=str(reason or ""),
            source=str(source or "web"),
            session_resolver=session_resolver,
            pin_verifier=kwargs.get("pin_verifier"),
        )


_default = None
_default_lock = threading.Lock()


def default_controller():
    global _default
    with _default_lock:
        if _default is None:
            _default = EmergencyController()
        return _default


def emergency_halt(context=None, **kwargs):
    return default_controller().halt(context, **kwargs)


def emergency_clear(context=None, **kwargs):
    return default_controller().clear(context, **kwargs)


def is_active():
    return default_controller().is_active()


def assert_task_allowed(task_id="", source="web", context=None):
    return default_controller().assert_task_allowed(task_id=task_id, source=source, context=context)


admit_task = assert_task_allowed
