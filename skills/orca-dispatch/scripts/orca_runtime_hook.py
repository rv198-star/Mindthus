#!/usr/bin/env python3
"""Opt-in Antigravity hook adapter; unregistered sessions always pass through."""
from __future__ import annotations
import argparse, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path


def registry_path(): return Path(os.environ.get('ORCA_DISPATCH_REGISTRY', Path(__file__).with_name('bindings.json')))
def read_registry():
    try: value=json.loads(registry_path().read_text(encoding='utf-8'))
    except (OSError,json.JSONDecodeError): return {}
    return value if isinstance(value,dict) else {}
def save_registry(data): registry_path().write_text(json.dumps(data,indent=2,sort_keys=True)+'\n',encoding='utf-8')
def sha(cwd):
    import subprocess
    try: return subprocess.run(['git','rev-parse','HEAD'],cwd=cwd,capture_output=True,text=True,timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError): return ''
def passing_receipt(binding, cwd):
    path=binding.get('check_close_receipt_path_or_dir')
    if not path: return False
    p=Path(path)
    candidates=[p] if p.is_file() else sorted(p.glob('*.json')) if p.is_dir() else []
    for f in candidates:
        try: r=json.loads(f.read_text(encoding='utf-8'))
        except (OSError,json.JSONDecodeError): continue
        if r.get('status')=='PASS' and r.get('current_sha')==sha(cwd): return True
    return False
def command_text(obj):
    v=obj.get('toolInput',obj.get('tool_input',{}))
    return ' '.join(str(x) for x in v.values()) if isinstance(v,dict) else str(v)
def guard(event,b):
    name=event.get('hookEventName'); cwd=event.get('cwd') or '.'; conv=event.get('conversationId')
    if not isinstance(conv,str) or not conv or not isinstance(name,str) or not name: return {}
    try:
        Path(os.environ.get('ORCA_DISPATCH_LIVENESS',registry_path().with_name('hook-last-run.json'))).write_text(json.dumps({'conversationId':conv,'hookEventName':name,'ran_at':datetime.now(timezone.utc).isoformat()}),encoding='utf-8')
    except OSError: pass
    b=read_registry().get(conv)
    if not isinstance(b,dict) or b.get('role')!='task-line': return {}
    item=str(b.get('item_number','')); text=command_text(event)
    deny=None
    if name=='PreToolUse':
        if re.search(rf'orca\s+bot\s+item\s+done\s+{re.escape(item)}(?:\s|$)',text) and not passing_receipt(b,cwd): deny='Item closure requires a passing check-close receipt for current HEAD.'
        elif re.search(rf'orca\s+bot\s+item\s+set\s+{re.escape(item)}(?:\s|$)',text) and '--expected-version' not in text: deny='item set requires --expected-version.'
        elif 'orca orchestration send' in text and '--item' in text and item in text and b.get('bot_name') and f'--to bot:{b["bot_name"]}' in text: deny='Do not route this Item back to its owning task-line chat.'
        elif re.search(r'(?:MEMORY|SOUL)\.md',text) and re.search(r'write|edit|replace|apply_patch',text,re.I): deny='Task-line sessions must not edit shared MEMORY.md or SOUL.md.'
        if deny: return {'decision':'deny','reason':deny}
    if name=='PreInvocation' and event.get('invocationNum')==0:
        pending=', '.join(b.get('pending_criteria',[])) or 'Review Item for remaining criteria'
        msg=f"Item #{item}\nNorth Star: {b.get('goal_summary','(see Item)')}\nRemaining: {pending}; sync substantive changes to Home Chat."
        return {'injectSteps':[{'systemMessage':{'systemMessage':msg}}]}
    if name=='Stop':
        if event.get('continuationActive') is True: return {}
        if b.pop('sync_pending',False) or (event.get('closureClaimed') and not passing_receipt(b,cwd)):
            # Persist one-shot consumption to avoid repeated stop prompts.
            reg=read_registry(); reg[conv]=b; save_registry(reg)
            return {'decision':'continue','reason':'Resolve pending Home Chat sync or provide the passing check-close receipt.'}
    return {}
def main():
    p=argparse.ArgumentParser(); p.add_argument('action',nargs='?',choices=['hook','bind','unbind','status','set-sync-pending'],default='hook'); p.add_argument('conversation',nargs='?'); p.add_argument('--data'); a=p.parse_args()
    if a.action=='hook':
        try: e=json.load(sys.stdin)
        except json.JSONDecodeError: print('{}'); return 0
        print(json.dumps(guard(e,{}),ensure_ascii=False)); return 0
    reg=read_registry(); key=a.conversation
    if a.action=='bind': reg[key]=json.loads(a.data or '{}')
    elif a.action=='unbind': reg.pop(key,None)
    elif a.action=='set-sync-pending':
        if key in reg: reg[key]['sync_pending']=True
    if a.action!='status': save_registry(reg)
    print(json.dumps(reg.get(key) if key else reg,sort_keys=True)); return 0
if __name__=='__main__': raise SystemExit(main())
