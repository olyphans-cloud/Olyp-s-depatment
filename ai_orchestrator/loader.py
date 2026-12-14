"""Load AI provider env/config for OLYPHANTS Orchestrator foundation.

This module ONLY loads configuration and exposes helpers. It does not start
any orchestration workflow, delegation, or automation.
"""
from __future__ import annotations
import json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORCH_DIR = ROOT / '.orchestrator'
ENV_FILE = ORCH_DIR / 'ai_provider.env'
CONFIG_FILE = Path(__file__).resolve().parent / 'config.json'


def load_env(path=ENV_FILE, override=False):
    path = Path(path)
    if not path.is_file():
        return {}
    loaded = {}
    for raw in path.read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        k = k.strip()
        v = v.strip()
        if not k:
            continue
        if override or k not in os.environ:
            os.environ[k] = v
        loaded[k] = '***' if any(s in k.upper() for s in ('KEY','TOKEN','SECRET','PASSWORD')) else v
    return loaded


def load_config():
    if not CONFIG_FILE.is_file():
        return {}
    return json.loads(CONFIG_FILE.read_text(encoding='utf-8'))


def status():
    cfg = load_config()
    env_present = ENV_FILE.is_file()
    keys = [k for k in ['GROQ_API_KEY','GROQ_API_KEY_2','GROQ_API_KEY_3'] if os.environ.get(k)]
    return {
        'config_present': CONFIG_FILE.is_file(),
        'env_file_present': env_present,
        'env_file_path': str(ENV_FILE),
        'provider': cfg.get('provider'),
        'model': cfg.get('model'),
        'base_url': cfg.get('base_url'),
        'candidate_role': cfg.get('candidate_role'),
        'configured_key_count': len(keys),
        'keys_present': {k: bool(os.environ.get(k)) for k in ['GROQ_API_KEY','GROQ_API_KEY_2','GROQ_API_KEY_3']},
    }
