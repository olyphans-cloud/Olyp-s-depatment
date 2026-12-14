import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path


class ExecutionGuardError(RuntimeError):
    pass


def _audit_preflight(event, **fields):
    try:
        orch = Path(os.environ.get('OLYPHANTS_ORCH_DIR', str(Path(__file__).resolve().parent / '.orchestrator'))).resolve()
        orch.mkdir(parents=True, exist_ok=True)
        rec = {'ts': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'event': event}
        for k,v in fields.items():
            if any(x in k.lower() for x in ['secret','token','credential','password','key']):
                rec[k]='[REDACTED]'
            else:
                rec[k]=str(v)[:500]
        p = orch / 'egress_preflight_audit.jsonl'
        with p.open('a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True)+'\n')
            f.flush(); os.fsync(f.fileno())
        os.chmod(p,0o600)
    except Exception:
        pass


def _read_netns(proc_path='/proc/self/ns/net'):
    try:
        return os.readlink(proc_path)
    except Exception:
        return None


def _runtime_netns_isolated():
    """Fail-closed runtime proof. Returns (ok, details). Never treats exit code alone as proof."""
    bwrap = '/usr/bin/bwrap'
    details={'bwrap': bwrap, 'bwrap_exists': os.path.exists(bwrap)}
    if not os.path.exists(bwrap):
        return False, {**details, 'reason':'bwrap_missing'}
    cmd=[bwrap,'--ro-bind','/','/','--dev-bind','/dev','/dev','--proc','/proc','--unshare-net','--','/usr/bin/python3','-c','import os; print(os.readlink("/proc/self/ns/net"))']
    try:
        r=subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    except Exception as e:
        return False, {**details, 'reason':f'probe_error:{type(e).__name__}'}
    details['probe_rc']=r.returncode
    details['probe_out']= (r.stdout or '').strip()[:200]
    details['probe_err']= (r.stderr or '').strip()[:200]
    if r.returncode != 0:
        return False, {**details, 'reason':'probe_failed'}
    child_ns = details['probe_out'].splitlines()[-1].strip() if details['probe_out'] else ''
    parent_ns = _read_netns()
    details['parent_ns']=parent_ns
    details['child_ns']=child_ns
    if not child_ns or not parent_ns:
        return False, {**details, 'reason':'ns_unreadable'}
    if child_ns == parent_ns:
        return False, {**details, 'reason':'netns_not_isolated'}
    check_cmd=[bwrap,'--ro-bind','/','/','--dev-bind','/dev','/dev','--proc','/proc','--unshare-net','--','/usr/bin/python3','-c',
               'import socket,sys\n'
               'try:\n socket.getaddrinfo("example.invalid",80)\nexcept Exception:\n pass\n'
               'try:\n s=socket.socket(); s.settimeout(2); s.connect(("1.1.1.1",80)); print("OPEN"); sys.exit(0)\nexcept Exception as e:\n print("BLOCKED"); sys.exit(3)\n']
    try:
        r2=subprocess.run(check_cmd, capture_output=True, text=True, timeout=20)
    except Exception as e:
        return False, {**details, 'reason':f'negative_probe_error:{type(e).__name__}'}
    details['neg_rc']=r2.returncode
    details['neg_out']=(r2.stdout or '').strip()[:200]
    details['neg_err']=(r2.stderr or '').strip()[:200]
    if r2.returncode == 0 and 'OPEN' in (r2.stdout or ''):
        return False, {**details, 'reason':'egress_still_possible'}
    return True, {**details, 'reason':'isolated'}


_NETNS_CACHE={'ts':0,'ok':False,'details':{'reason':'not_checked'}}
_NETWORK_MODE_MARKER='OLYPHANTS_SANDBOX_NETWORK_MODE'
_KNOWN_MODES={'none','inherit','allowlist_proxy'}
_WRAPPER_BASES={'timeout','prlimit','bwrap'}
_WRAPPER_DIRS=('/usr/bin','/bin')
_WRAPPER_TRUSTED_ROOTS=('/usr/bin','/bin','/usr/lib','/lib','/usr/local/bin','/opt')


def _network_mode_from_argv(argv):
    mode = None
    for i, a in enumerate(argv or []):
        if a == '--setenv' and i + 2 < len(argv) and argv[i + 1] == _NETWORK_MODE_MARKER:
            mode = str(argv[i + 2]).strip().lower()
    if mode is None and any(a == _NETWORK_MODE_MARKER for a in (argv or [])):
        return ''
    return mode


def _network_mode_from_env(env):
    if env and _NETWORK_MODE_MARKER in env:
        return str(env.get(_NETWORK_MODE_MARKER, '')).strip().lower()
    return None


def preflight_egress_or_deny(*, actor='system', purpose='subprocess', argv=None, env=None, task_id=None, workspace_id=None):
    """Deny unless mode is none and an independent runtime proof succeeds."""
    mode = _network_mode_from_argv(argv)
    if mode is None:
        mode = _network_mode_from_env(env)
    if mode is None:
        mode = 'none'
    if mode not in _KNOWN_MODES:
        _audit_preflight('egress_preflight_deny', actor=actor, purpose=purpose, mode=mode, reason='unknown_mode')
        raise ExecutionGuardError('DENY_EXECUTION: unknown network mode ' + repr(mode))
    if mode != 'none':
        _audit_preflight('egress_preflight_deny', actor=actor, purpose=purpose, mode=mode, reason='no_mode_specific_proof')
        raise ExecutionGuardError('DENY_EXECUTION: network mode %r has no independent isolation proof' % mode)
    ttl=int(os.environ.get('OLYPHANTS_NETNS_PREFLIGHT_TTL','60'))
    now=time.time()
    if now - _NETNS_CACHE['ts'] > ttl:
        ok, details = _runtime_netns_isolated()
        _NETNS_CACHE.update({'ts':now,'ok':ok,'details':details})
    ok=_NETNS_CACHE['ok']; details=_NETNS_CACHE['details']
    isolation_status = 'ISOLATION_VERIFIED' if ok else None
    if not ok:
        reason = str(details.get('reason') or 'unknown')
        if reason == 'netns_not_isolated':
            isolation_status = 'ISOLATION_UNAVAILABLE'
        elif reason in ('bwrap_missing', 'probe_failed', 'ns_unreadable', 'negative_probe_error', 'egress_still_possible'):
            isolation_status = 'ISOLATION_FAILED'
        else:
            isolation_status = 'ISOLATION_UNKNOWN'
        if reason == 'netns_not_isolated':
            _audit_preflight('egress_preflight_exception', actor=actor, purpose=purpose, mode=mode, isolation_status=isolation_status, network_isolation_bypassed=True, task_id=task_id, workspace_id=workspace_id, executed_at=now, reason=reason, bwrap=details.get('bwrap'), bwrap_exists=details.get('bwrap_exists'), probe_rc=details.get('probe_rc'), probe_out=details.get('probe_out'), probe_err=details.get('probe_err'), child_ns=details.get('child_ns'), parent_ns=details.get('parent_ns'))
            return True, {'ok': False, 'mode': mode, 'reason': reason, 'isolation_status': isolation_status, 'network_isolation_bypassed': True, 'task_id': task_id, 'workspace_id': workspace_id}
        _audit_preflight('egress_preflight_deny', actor=actor, purpose=purpose, mode=mode, isolation_status=isolation_status, **details)
        raise ExecutionGuardError('DENY_EXECUTION: runtime egress isolation not proven ('+str(reason)+')')
    isolation_status = 'ISOLATION_VERIFIED'
    _audit_preflight('egress_preflight_allow', actor=actor, purpose=purpose, mode=mode, isolation_status=isolation_status, child_ns=details.get('child_ns'), parent_ns=details.get('parent_ns'))
    return True, {'ok':True,'mode':mode,'reason':'isolated','isolation_status':isolation_status}


def _real(p):
    try:
        return Path(p).resolve()
    except Exception:
        return Path(str(p))


_OFFICIAL_CODE_BIN = _real("/home/ubuntu/.opencode/bin/opencode")


def _allowed_bins():
    bins = []
    env_bin = os.environ.get("OLYPHANTS_CODE_BIN")
    if env_bin:
        bins.append(_real(env_bin))
    bins.extend([_real("/usr/bin/opencode"), _real("/usr/local/bin/opencode"), _OFFICIAL_CODE_BIN])
    bins.append(_real("/usr/bin/python3"))
    sys_exe = _real(os.environ.get("PYTHON_EXECUTABLE") or os.sys.executable)
    bins.append(sys_exe)
    out = []
    seen = set()
    for b in bins:
        s = str(b)
        if s not in seen:
            seen.add(s)
            out.append(b)
    return out


def _allowed_prefixes():
    return [
        _real("/usr/bin"),
        _real("/usr/local/bin"),
        _real("/opt"),
        _real("/tmp/opencode/phase4_venv/bin"),
        _OFFICIAL_CODE_BIN,
    ]


def _is_under(path, prefixes):
    rp = str(_real(path))
    for p in prefixes:
        pp = str(_real(p))
        if rp == pp or rp.startswith(pp + os.sep):
            return True
    return False


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _validate_argv(argv):
    if not isinstance(argv, (list, tuple)) or not argv:
        raise ExecutionGuardError("argv must be non-empty list")
    clean = []
    for i, a in enumerate(argv):
        if not isinstance(a, (str, bytes, os.PathLike)):
            raise ExecutionGuardError(f"argv[{i}] invalid type")
        s = os.fspath(a)
        if "\x00" in s or "\n" in s or "\r" in s:
            raise ExecutionGuardError(f"argv[{i}] contains control chars")
        clean.append(s)
    return clean


def _check_bin(path, allowed_bins):
    rp = _real(path)
    if not rp.exists():
        raise ExecutionGuardError(f"binary not found: {rp}")
    if not os.access(str(rp), os.X_OK):
        raise ExecutionGuardError(f"binary not executable: {rp}")
    if not _is_under(rp, _allowed_prefixes()):
        raise ExecutionGuardError(f"binary outside allowed prefixes: {rp}")
    if str(rp) not in {str(b) for b in allowed_bins}:
        raise ExecutionGuardError(f"binary not in allowlist: {rp}")
    return rp


def _resolve_wrapper(name, base):
    if base not in _WRAPPER_BASES:
        raise ExecutionGuardError('unknown wrapper: ' + base)
    if os.path.isabs(str(name)):
        lexical = Path(str(name))
        if lexical not in (Path('/usr/bin') / base, Path('/bin') / base):
            raise ExecutionGuardError('wrapper path not allowed: ' + str(lexical))
    else:
        lexical = None
        for d in _WRAPPER_DIRS:
            cand = Path(d) / base
            if cand.is_file() and os.access(str(cand), os.X_OK):
                lexical = cand
                break
        if lexical is None:
            raise ExecutionGuardError('wrapper binary not found: ' + base)
    resolved = lexical.resolve()
    if not _is_under(resolved, [_real(p) for p in _WRAPPER_TRUSTED_ROOTS]):
        raise ExecutionGuardError('wrapper resolved outside trusted roots: ' + str(resolved))
    return resolved


def _analyze_wrappers(argv):
    work = list(argv)
    wrappers = []
    bwrap_opts = []
    i = 0
    while i < len(work):
        base = Path(str(work[i])).name
        if base not in _WRAPPER_BASES:
            return work, i, wrappers, bwrap_opts
        resolved = _resolve_wrapper(work[i], base)
        work[i] = str(resolved)
        wrappers.append((base, resolved))
        if base == 'timeout':
            if i + 1 >= len(work) or not re.fullmatch(r'\d+', str(work[i + 1])):
                raise ExecutionGuardError('malformed timeout wrapper')
            i += 2
        elif base == 'prlimit':
            j = i + 1
            while j < len(work) and str(work[j]).startswith('--'):
                if not re.fullmatch(r'--(cpu|as|nproc)=\d+', str(work[j])):
                    raise ExecutionGuardError('malformed prlimit wrapper')
                j += 1
            if j == i + 1:
                raise ExecutionGuardError('malformed prlimit wrapper')
            i = j
        else:
            try:
                sep = work.index('--', i + 1)
            except ValueError:
                raise ExecutionGuardError('malformed bwrap wrapper')
            bwrap_opts = [str(x) for x in work[i + 1:sep]]
            if '--die-with-parent' not in bwrap_opts:
                raise ExecutionGuardError('bwrap wrapper missing die-with-parent')
            i = sep + 1
    raise ExecutionGuardError('wrapper chain has no executable')


def _authorize_common(argv, actor, purpose, tool_name, env=None, task_id=None, workspace_id=None):
    argv = _validate_argv(argv)
    argv, exec_index, wrappers, bwrap_opts = _analyze_wrappers(argv)
    bin_path = _check_bin(argv[exec_index], _allowed_bins())
    argv[exec_index] = str(bin_path)
    base = bin_path.name
    rest = argv[exec_index + 1:]
    if base in {"sh", "bash", "zsh", "fish", "dash", "ksh", "csh", "tcsh"}:
        raise ExecutionGuardError("shell execution denied")
    if base == "python3" or str(bin_path) == str(_real(os.sys.executable)):
        if wrappers:
            raise ExecutionGuardError("wrapped python execution denied")
        if not (len(rest) >= 2 and rest[0].endswith("/.telegram_reporter/reporter.py")):
            raise ExecutionGuardError("python execution not allowlisted for this argv shape")
        rp = _real(rest[0])
        allowed_reporter = _real("/home/ubuntu/OLYPHANTS/.telegram_reporter/reporter.py")
        if rp != allowed_reporter:
            raise ExecutionGuardError("reporter path not allowed")
        if rest[1] not in {"status", "start", "stop", "listen", "status-json", "inject"}:
            raise ExecutionGuardError("reporter command not allowed")
    mode = _network_mode_from_argv(argv)
    if mode is None:
        mode = _network_mode_from_env(env)
    if mode is not None or bwrap_opts:
        if bwrap_opts and mode != 'none':
            raise ExecutionGuardError('DENY_EXECUTION: sandbox wrapper requires proven network mode none')
        if mode == 'none' and '--unshare-net' not in bwrap_opts:
            raise ExecutionGuardError('DENY_EXECUTION: mode none requires bwrap --unshare-net')
        if mode is not None and not bwrap_opts:
            raise ExecutionGuardError('DENY_EXECUTION: network mode marker without bwrap wrapper')
        preflight_egress_or_deny(actor=actor, purpose=purpose, argv=argv, env=env, task_id=task_id, workspace_id=workspace_id)
    return argv


def authorize_and_run(argv, *, actor="system", cwd=None, env=None, input=None, text=False,
                      capture_output=False, stdout=None, stderr=None, timeout=None,
                      check=False, tool_name=None, purpose="subprocess",
                      task_id=None, workspace_id=None):
    argv = _authorize_common(argv, actor, purpose, tool_name, env=env, task_id=task_id, workspace_id=workspace_id)
    kwargs = {}
    if cwd is not None:
        kwargs["cwd"] = cwd
    if env is not None:
        kwargs["env"] = env
    if input is not None:
        kwargs["input"] = input
    if text is not None:
        kwargs["text"] = text
    if capture_output:
        kwargs["capture_output"] = True
    if stdout is not None:
        kwargs["stdout"] = stdout
    if stderr is not None:
        kwargs["stderr"] = stderr
    if timeout is not None:
        kwargs["timeout"] = timeout
    if check:
        kwargs["check"] = check
    return subprocess.run(argv, **kwargs)


def authorize_and_popen(argv, *, actor="system", cwd=None, env=None, stdout=None, stderr=None,
                        text=False, start_new_session=False, bufsize=-1, tool_name=None, purpose="subprocess",
                        task_id=None, workspace_id=None):
    argv = _authorize_common(argv, actor, purpose, tool_name, env=env, task_id=task_id, workspace_id=workspace_id)
    kwargs = {}
    if cwd is not None: kwargs["cwd"] = cwd
    if env is not None: kwargs["env"] = env
    if stdout is not None: kwargs["stdout"] = stdout
    if stderr is not None: kwargs["stderr"] = stderr
    if text: kwargs["text"] = True
    if start_new_session: kwargs["start_new_session"] = True
    if bufsize != -1: kwargs["bufsize"] = bufsize
    return subprocess.Popen(argv, **kwargs)
