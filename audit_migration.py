#!/usr/bin/env python3
import argparse
import datetime
import hashlib
import json
import os
import re
import secrets
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_integrity

GENESIS_HASH = hashlib.sha256(b"").hexdigest()
LEGACY_STATUS = "UNVERIFIED LEGACY"
TOOL_VERSION = "1.0"
LEGACY_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}) (?P<action>[^\s]+)(?: (?P<detail>.*))?$"
)
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class MigrationError(RuntimeError):
    pass


def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(record):
    return json.dumps(record, ensure_ascii=False, sort_keys=True)


def _read_regular(path):
    path = Path(path)
    if path.is_symlink():
        raise MigrationError("refusing_symlink:%s" % path)
    st = path.stat()
    if not stat.S_ISREG(st.st_mode):
        raise MigrationError("not_regular_file:%s" % path)
    return path.read_bytes()


def _fsync_dir(path):
    try:
        fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def _write_exclusive(path, data, mode=0o444):
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise MigrationError("refusing_overwrite:%s" % path)
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    fd = os.open(str(path), flags, mode)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(path, mode)
        _fsync_dir(path.parent)
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise


def _atomic_write(path, data, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".%s.migrate." % path.name, dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
        _fsync_dir(path.parent)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _append_record(records, body, prev_hash):
    record = dict(body)
    record["prev_hash"] = prev_hash
    line = _canonical(record)
    record["entry_hash"] = _sha256_bytes(line.encode("utf-8"))
    line = _canonical(record)
    records.append(record)
    return _sha256_bytes(line.encode("utf-8"))


def parse_legacy_lines(data):
    if not data:
        raise MigrationError("empty_source")
    if not data.endswith(b"\n"):
        raise MigrationError("missing_final_newline")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MigrationError("invalid_utf8") from exc
    lines = text.split("\n")[:-1]
    if not lines:
        raise MigrationError("empty_source")
    parsed = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            raise MigrationError("blank_line:%d" % number)
        if "\r" in line or "\x00" in line:
            raise MigrationError("unsafe_line:%d" % number)
        match = LEGACY_RE.fullmatch(line)
        if match is None:
            raise MigrationError("unrecognized_legacy_format:%d" % number)
        ts = match.group("ts")
        try:
            datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S")
        except ValueError as exc:
            raise MigrationError("invalid_legacy_timestamp:%d" % number) from exc
        body = {
            "ts": ts,
            "action": match.group("action"),
            "legacy_status": LEGACY_STATUS,
            "legacy_line": line,
        }
        if match.group("detail") is not None:
            body["detail"] = match.group("detail")
        parsed.append((number, line, body))
    return parsed


def build_migrated(data, *, source_sha256, backup_sha256, backup_path, marker_ts=None):
    if _sha256_bytes(data) != source_sha256:
        raise MigrationError("source_sha256_mismatch")
    if source_sha256 != backup_sha256:
        raise MigrationError("backup_sha256_mismatch")
    parsed = parse_legacy_lines(data)
    records = []
    prev_hash = GENESIS_HASH
    mapping = []
    for number, line, body in parsed:
        prev_hash = _append_record(records, body, prev_hash)
        mapping.append(
            {
                "source_line": number,
                "legacy_line_sha256": _sha256_bytes(line.encode("utf-8")),
                "ts": body["ts"],
                "action": body["action"],
                "legacy_status": LEGACY_STATUS,
                "prev_hash": records[-1]["prev_hash"],
                "entry_hash": records[-1]["entry_hash"],
            }
        )
    created = marker_ts or datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    marker_body = {
        "ts": created,
        "actor": "system:audit-migration",
        "action": "audit_log_migrated",
        "detail": "legacy_records=%d source_sha256=%s backup_sha256=%s status=%s"
        % (len(parsed), source_sha256, backup_sha256, LEGACY_STATUS),
        "record_kind": "migration_marker",
        "legacy_records": len(parsed),
        "legacy_record_status": LEGACY_STATUS,
        "source_sha256": source_sha256,
        "backup_sha256": backup_sha256,
        "backup_path": str(backup_path),
        "migration_tool": "audit_migration.py",
        "migration_version": TOOL_VERSION,
    }
    prev_hash = _append_record(records, marker_body, prev_hash)
    rendered = ("\n".join(_canonical(record) for record in records) + "\n").encode("utf-8")
    anchor = {
        "entries": len(records),
        "tail_hash": records[-1]["entry_hash"],
        "legacy_records": len(parsed),
        "legacy_record_status": LEGACY_STATUS,
        "source_sha256": source_sha256,
        "backup_sha256": backup_sha256,
        "created_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "migration_tool": "audit_migration.py",
        "migration_version": TOOL_VERSION,
    }
    return {
        "records": records,
        "rendered": rendered,
        "anchor": anchor,
        "mapping": mapping,
        "legacy_records": len(parsed),
    }


def verify_rendered(rendered, anchor, legacy_lines=None, records=None):
    fd, temporary = tempfile.mkstemp(prefix=".audit.verify.")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(rendered)
        result = audit_integrity.verify_jsonl_hash_chain(temporary, anchor=anchor)
        if not result.get("ok"):
            raise MigrationError("migrated_chain_invalid:%s" % result.get("message"))
        if result.get("entries") != anchor["entries"]:
            raise MigrationError("migrated_entry_count_mismatch")
        if result.get("tail_hash") != anchor["tail_hash"]:
            raise MigrationError("migrated_tail_hash_mismatch")
        if result.get("canonical_form") != "default":
            raise MigrationError("migrated_canonical_form:%s" % result.get("canonical_form"))
        if legacy_lines is not None:
            if len(legacy_lines) != anchor.get("legacy_records"):
                raise MigrationError("legacy_count_mismatch")
            if records is not None:
                for index, original in enumerate(legacy_lines):
                    record = records[index]
                    if record.get("legacy_status") != LEGACY_STATUS:
                        raise MigrationError("legacy_marker_missing:%d" % (index + 1))
                    if record.get("legacy_line") != original:
                        raise MigrationError("legacy_line_changed:%d" % (index + 1))
        return result
    finally:
        try:
            os.unlink(temporary)
        except OSError:
            pass


def _build_manifest(result, source_path, backup_path, target_path, source_sha256, backup_sha256):
    return {
        "migration_tool": "audit_migration.py",
        "migration_version": TOOL_VERSION,
        "migration_timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source_path": str(source_path),
        "target_path": str(target_path),
        "backup_path": str(backup_path),
        "source_sha256": source_sha256,
        "backup_sha256": backup_sha256,
        "legacy_status": LEGACY_STATUS,
        "legacy_records": result["legacy_records"],
        "total_records": len(result["records"]),
        "anchor": result["anchor"],
        "records": result["mapping"],
    }


def build_to_file(source_path, backup_path, expected_sha256, output_path, anchor_path, manifest_path):
    source_path = Path(source_path)
    backup_path = Path(backup_path)
    output_path = Path(output_path)
    source = _read_regular(source_path)
    if _sha256_bytes(source) != expected_sha256:
        raise MigrationError("source_sha256_mismatch")
    backup = _read_regular(backup_path)
    if _sha256_bytes(backup) != expected_sha256:
        raise MigrationError("backup_sha256_mismatch")
    if source != backup:
        raise MigrationError("backup_content_mismatch")
    result = build_migrated(
        source,
        source_sha256=expected_sha256,
        backup_sha256=expected_sha256,
        backup_path=backup_path,
    )
    legacy_lines = source.decode("utf-8").split("\n")[:-1]
    verification = verify_rendered(result["rendered"], result["anchor"], legacy_lines, result["records"])
    if output_path.exists() or output_path.is_symlink():
        raise MigrationError("refusing_overwrite:%s" % output_path)
    _atomic_write(output_path, result["rendered"], 0o600)
    result["anchor"]["target_path"] = str(output_path)
    result["anchor"]["target_sha256"] = _sha256_bytes(result["rendered"])
    _write_exclusive(anchor_path, (json.dumps(result["anchor"], indent=2, sort_keys=True) + "\n").encode("utf-8"))
    manifest = _build_manifest(result, source_path, backup_path, output_path, expected_sha256, expected_sha256)
    manifest["verification"] = verification
    manifest["status"] = "built_verified"
    manifest["manifest_path"] = str(manifest_path)
    _write_exclusive(manifest_path, (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return manifest


def apply_migration(source_path, backup_path, expected_sha256, anchor_path, manifest_path, receipt_path):
    source_path = Path(source_path)
    backup_path = Path(backup_path)
    anchor_path = Path(anchor_path)
    manifest_path = Path(manifest_path)
    receipt_path = Path(receipt_path)
    with audit_integrity.locked_jsonl(source_path):
        source = _read_regular(source_path)
        if _sha256_bytes(source) != expected_sha256:
            raise MigrationError("source_sha256_mismatch")
        backup = _read_regular(backup_path)
        if _sha256_bytes(backup) != expected_sha256:
            raise MigrationError("backup_sha256_mismatch")
        if source != backup:
            raise MigrationError("backup_content_mismatch")
        result = build_migrated(
            source,
            source_sha256=expected_sha256,
            backup_sha256=expected_sha256,
            backup_path=backup_path,
        )
        legacy_lines = source.decode("utf-8").split("\n")[:-1]
        verification = verify_rendered(result["rendered"], result["anchor"], legacy_lines, result["records"])
        result["anchor"]["target_path"] = str(source_path)
        result["anchor"]["target_sha256"] = _sha256_bytes(result["rendered"])
        anchor_bytes = (json.dumps(result["anchor"], indent=2, sort_keys=True) + "\n").encode("utf-8")
        _write_exclusive(anchor_path, anchor_bytes)
        manifest = _build_manifest(result, source_path, backup_path, source_path, expected_sha256, expected_sha256)
        manifest["verification"] = verification
        manifest["status"] = "prepared"
        manifest["anchor_path"] = str(anchor_path)
        manifest["receipt_path"] = str(receipt_path)
        _write_exclusive(manifest_path, (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
        try:
            _atomic_write(source_path, result["rendered"], 0o600)
            deployed = audit_integrity.verify_jsonl_hash_chain(source_path, anchor=result["anchor"])
            if not deployed.get("ok"):
                raise MigrationError("post_deploy_verification_failed:%s" % deployed.get("message"))
        except Exception as exc:
            _atomic_write(source_path, backup, 0o644)
            receipt = {
                "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "status": "rolled_back",
                "error": "%s:%s" % (type(exc).__name__, exc),
                "target_path": str(source_path),
                "backup_path": str(backup_path),
                "restored_sha256": _sha256_bytes(backup),
            }
            _write_exclusive(receipt_path, (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8"))
            raise
        receipt = {
            "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "status": "deployed_verified",
            "source_sha256": expected_sha256,
            "backup_sha256": expected_sha256,
            "target_path": str(source_path),
            "target_sha256": _sha256_bytes(result["rendered"]),
            "backup_path": str(backup_path),
            "legacy_records": result["legacy_records"],
            "total_records": len(result["records"]),
            "anchor": result["anchor"],
            "verification": deployed,
            "manifest_path": str(manifest_path),
        }
        _write_exclusive(receipt_path, (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8"))
        return receipt


def rollback_migration(target_path, backup_path, expected_current_sha256):
    target_path = Path(target_path)
    backup_path = Path(backup_path)
    with audit_integrity.locked_jsonl(target_path):
        current = _read_regular(target_path)
        if _sha256_bytes(current) != expected_current_sha256:
            raise MigrationError("current_target_sha256_mismatch")
        backup = _read_regular(backup_path)
        _atomic_write(target_path, backup, 0o644)
        restored = _read_regular(target_path)
        if restored != backup:
            raise MigrationError("rollback_readback_mismatch")
        return {"restored_sha256": _sha256_bytes(restored), "bytes": len(restored)}


def main(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("--source", required=True)
    build.add_argument("--backup", required=True)
    build.add_argument("--expected-sha256", required=True)
    build.add_argument("--output", required=True)
    build.add_argument("--anchor", required=True)
    build.add_argument("--manifest", required=True)
    apply_parser = sub.add_parser("apply")
    apply_parser.add_argument("--source", required=True)
    apply_parser.add_argument("--backup", required=True)
    apply_parser.add_argument("--expected-sha256", required=True)
    apply_parser.add_argument("--anchor", required=True)
    apply_parser.add_argument("--manifest", required=True)
    apply_parser.add_argument("--receipt", required=True)
    rollback = sub.add_parser("rollback")
    rollback.add_argument("--target", required=True)
    rollback.add_argument("--backup", required=True)
    rollback.add_argument("--expected-current-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            result = build_to_file(
                args.source,
                args.backup,
                args.expected_sha256,
                args.output,
                args.anchor,
                args.manifest,
            )
        elif args.command == "apply":
            result = apply_migration(
                args.source,
                args.backup,
                args.expected_sha256,
                args.anchor,
                args.manifest,
                args.receipt,
            )
        else:
            result = rollback_migration(args.target, args.backup, args.expected_current_sha256)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": "%s:%s" % (type(exc).__name__, exc)}, sort_keys=True))
        return 1
    print(json.dumps({"ok": True, "result": result}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
