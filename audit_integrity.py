import contextlib
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_FORMS = {
    "default": {"ensure_ascii": False, "sort_keys": True},
    "compact": {"ensure_ascii": False, "sort_keys": True, "separators": (",", ":")},
}


class AuditIntegrityError(RuntimeError):
    pass


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _reject_constant(value):
    raise ValueError("non_finite_number:" + value)


def _unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate_key:" + key)
        obj[key] = value
    return obj


def _parse(text):
    return json.loads(text, object_pairs_hook=_unique_keys, parse_constant=_reject_constant)


def _canonical(value, form):
    return json.dumps(value, **_FORMS[form])


def _result(ok, entries, message, **extra):
    result = {"ok": bool(ok), "entries": entries, "message": message}
    result.update(extra)
    return result


@contextlib.contextmanager
def locked_jsonl(path):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    lock_path = Path(str(target) + ".lock")
    flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW
    fd = os.open(str(lock_path), flags, 0o600)
    try:
        os.fchmod(fd, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _load_anchor(anchor):
    if anchor is None:
        return None
    if isinstance(anchor, (str, os.PathLike)):
        path = Path(anchor)
        if not path.is_file():
            raise ValueError("anchor_missing")
        try:
            anchor = _parse(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError("anchor_invalid_json:%s" % type(exc).__name__) from exc
    if not isinstance(anchor, dict):
        raise ValueError("anchor_not_object")
    expected_entries = anchor.get("entries")
    tail_hash = anchor.get("tail_hash")
    if expected_entries is None and tail_hash is None:
        raise ValueError("anchor_empty")
    if expected_entries is not None:
        if isinstance(expected_entries, bool) or not isinstance(expected_entries, int) or expected_entries < 0:
            raise ValueError("anchor_invalid_entries")
    if tail_hash is not None:
        if not isinstance(tail_hash, str) or not _HEX64.fullmatch(tail_hash):
            raise ValueError("anchor_invalid_tail_hash")
    return {"entries": expected_entries, "tail_hash": tail_hash}


def verify_jsonl_hash_chain(path, *, anchor=None):
    try:
        expected = _load_anchor(anchor)
    except ValueError as exc:
        return _result(False, 0, str(exc), anchored=False)
    anchored = expected is not None
    p = Path(path)
    if not p.is_file():
        return _result(False, 0, "missing", anchored=anchored)
    try:
        data = p.read_bytes()
    except Exception as exc:
        return _result(False, 0, "read_error:%s" % type(exc).__name__, anchored=anchored)
    if not data:
        return _result(False, 0, "empty_log", anchored=anchored)
    if not data.endswith(b"\n"):
        return _result(False, 0, "missing_final_newline", anchored=anchored)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return _result(False, 0, "invalid_utf8", anchored=anchored)
    lines = text.split("\n")[:-1]
    for number, line in enumerate(lines, 1):
        if not line.strip():
            return _result(False, number - 1, "blank_line", line=number, anchored=anchored)
    expected_prev = _sha256(b"")
    form_name = None
    tail_hash = None
    for number, line in enumerate(lines, 1):
        try:
            record = _parse(line)
        except Exception as exc:
            return _result(False, number - 1, "json_error:%s" % type(exc).__name__, line=number, anchored=anchored)
        if not isinstance(record, dict):
            return _result(False, number - 1, "not_object", line=number, anchored=anchored)
        entry_hash = record.get("entry_hash")
        prev_hash = record.get("prev_hash")
        if not isinstance(entry_hash, str) or not _HEX64.fullmatch(entry_hash):
            return _result(False, number - 1, "invalid_entry_hash", line=number, anchored=anchored)
        if not isinstance(prev_hash, str) or not _HEX64.fullmatch(prev_hash):
            return _result(False, number - 1, "invalid_prev_hash", line=number, anchored=anchored)
        if prev_hash != expected_prev:
            return _result(False, number - 1, "prev_hash_mismatch", line=number, anchored=anchored)
        matched = None
        for candidate in _FORMS:
            if line == _canonical(record, candidate):
                matched = candidate
                break
        if matched is None:
            return _result(False, number - 1, "canonical_form_mismatch", line=number, anchored=anchored)
        if form_name is None:
            form_name = matched
        elif matched != form_name:
            return _result(False, number - 1, "canonical_form_mixed", line=number, anchored=anchored)
        body = dict(record)
        body.pop("entry_hash", None)
        if _sha256(_canonical(body, matched).encode("utf-8")) != entry_hash:
            return _result(False, number - 1, "entry_hash_mismatch", line=number, anchored=anchored)
        tail_hash = entry_hash
        expected_prev = _sha256(line.encode("utf-8"))
    entries = len(lines)
    if expected is not None:
        if expected["entries"] is not None and expected["entries"] != entries:
            return _result(False, entries, "anchor_entries_mismatch", tail_hash=tail_hash, anchored=True)
        if expected["tail_hash"] is not None and expected["tail_hash"] != tail_hash:
            return _result(False, entries, "anchor_tail_hash_mismatch", tail_hash=tail_hash, anchored=True)
    return _result(True, entries, "ok", tail_hash=tail_hash, canonical_form=form_name or "default", anchored=anchored)


def require_jsonl_hash_chain(path, *, anchor=None):
    result = verify_jsonl_hash_chain(path, anchor=anchor)
    if not result["ok"]:
        raise AuditIntegrityError("audit_chain_verification_failed:%s" % result["message"])
    return result


def verify_anchored_jsonl_hash_chain(path, *, anchor_provider):
    if not callable(anchor_provider):
        return _result(False, 0, "anchor_provider_missing", anchored=False)
    try:
        anchor = anchor_provider(path)
    except Exception as exc:
        return _result(False, 0, "anchor_provider_failed:%s" % type(exc).__name__, anchored=False)
    if anchor is None:
        return _result(False, 0, "anchor_missing", anchored=False)
    result = verify_jsonl_hash_chain(path, anchor=anchor)
    if result["ok"] and not result["anchored"]:
        return _result(False, result["entries"], "anchor_missing", anchored=False)
    return result


def require_anchored_jsonl_hash_chain(path, *, anchor_provider):
    result = verify_anchored_jsonl_hash_chain(path, anchor_provider=anchor_provider)
    if not result["ok"]:
        raise AuditIntegrityError("anchored_audit_chain_verification_failed:%s" % result["message"])
    return result


def verify_audit_chain_set(paths, *, anchors=None, allow_missing=False, require_anchored=False):
    if anchors is None:
        anchors = {}
    if not isinstance(anchors, dict):
        return _result(False, 0, "invalid_anchor_set", anchored=False)
    if isinstance(paths, (str, os.PathLike)):
        paths = [paths]
    try:
        paths = list(paths)
    except TypeError:
        return _result(False, 0, "invalid_log_set", anchored=False)
    results = {}
    entries = 0
    all_anchored = True
    for path in paths:
        key = str(path)
        if key in results:
            return _result(False, entries, "duplicate_log", anchored=all_anchored, results=results)
        result = verify_jsonl_hash_chain(path, anchor=anchors.get(key))
        results[key] = result
        if not result["ok"]:
            if allow_missing and result["message"] == "missing":
                continue
            return _result(
                False,
                entries,
                "audit_chain_set_failure:%s" % result["message"],
                anchored=all_anchored,
                log=key,
                results=results,
            )
        entries += result["entries"]
        all_anchored = all_anchored and bool(result["anchored"])
        if require_anchored and not result["anchored"]:
            return _result(False, entries, "anchor_missing", anchored=False, log=key, results=results)
    return _result(True, entries, "ok", anchored=all_anchored, results=results)


def require_audit_chain_set(paths, *, anchors=None, allow_missing=False, require_anchored=False):
    result = verify_audit_chain_set(
        paths,
        anchors=anchors,
        allow_missing=allow_missing,
        require_anchored=require_anchored,
    )
    if not result["ok"]:
        raise AuditIntegrityError("audit_chain_set_verification_failed:%s" % result["message"])
    return result
