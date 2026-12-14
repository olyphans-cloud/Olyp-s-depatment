"""Verification for migrated AI provider foundation. No secrets printed."""
from __future__ import annotations
import json, os, sys, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ai_orchestrator.loader import load_env, load_config, status

def _mask(s):
    if not s: return ''
    return s[:4] + '...' + s[-4:] if len(s)>8 else '***'

def check_key(name, base_url, model):
    key=os.environ.get(name,'').strip()
    if not key:
        return {'key':name,'present':False,'ok':False,'error':'missing'}
    body=json.dumps({'model':model,'messages':[{'role':'user','content':'Reply with exactly: OK'}],'max_tokens':5,'temperature':0}).encode()
    req=urllib.request.Request(base_url.rstrip('/')+'/chat/completions', data=body, method='POST', headers={
        'Authorization':'Bearer '+key,'Content-Type':'application/json','Accept':'application/json','User-Agent':'OLYPHANTS-AI-VERIFY/1.0'
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data=json.loads(resp.read(200000).decode('utf-8'))
        content=((data.get('choices') or [{}])[0].get('message') or {}).get('content','')
        return {'key':name,'present':True,'ok':True,'http':200,'model':data.get('model',model),'reply_preview':str(content)[:20]}
    except urllib.error.HTTPError as e:
        err_body=''
        try: err_body=e.read(500).decode('utf-8','replace')
        except Exception: pass
        # sanitize
        err_body=re.sub(r'sk-[A-Za-z0-9_-]+','[REDACTED]',err_body)
        err_body=re.sub(r'gsk_[A-Za-z0-9_-]+','[REDACTED]',err_body)
        err_body=re.sub(r'Bearer\s+\S+','Bearer [REDACTED]',err_body)
        return {'key':name,'present':True,'ok':False,'http':e.code,'error':err_body[:200]}
    except Exception as e:
        return {'key':name,'present':True,'ok':False,'error':type(e).__name__}

import re

def main():
    load_env()
    cfg=load_config()
    st=status()
    base_url=os.environ.get('GROQ_BASE_URL', cfg.get('base_url','https://api.groq.com/openai/v1'))
    model=os.environ.get('GROQ_MODEL', cfg.get('model','qwen/qwen3.8-27b'))
    results=[]
    for k in ['GROQ_API_KEY','GROQ_API_KEY_2','GROQ_API_KEY_3']:
        results.append(check_key(k, base_url, model))
    report={
        'status':st,
        'base_url':base_url,
        'model':model,
        'checks':results,
        'all_ok': all(r.get('ok') for r in results),
        'any_ok': any(r.get('ok') for r in results),
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report['any_ok'] else 1

if __name__=='__main__':
    raise SystemExit(main())
