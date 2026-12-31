#!/usr/bin/env python3
"""Opt-in Antigravity hooks with explicit per-session bindings and fail-open defaults."""
from __future__ import annotations
import argparse, json, os, re, shlex, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

EVENTS={'SessionStart','PreToolUse','PostToolUse','PreInvocation','PostInvocation','Stop'}
def state_dir():
    configured=os.environ.get('ORCA_DISPATCH_STATE_DIR')
    if configured and configured.strip(): return Path(configured).expanduser()
    xdg=os.environ.get('XDG_STATE_HOME')
    if xdg and xdg.strip(): return Path(xdg).expanduser()/'orca-dispatch'
    return Path.home()/'.local'/'state'/'orca-dispatch'
def registry_path(): return state_dir()/'bindings.json'
def liveness_path(): return state_dir()/'hook-last-run.json'
def read_registry():
    try:
        x=json.loads(registry_path().read_text(encoding='utf-8'))
        return x if isinstance(x,dict) else {}
    except (OSError,json.JSONDecodeError): return {}
def save_registry(x):
    registry_path().parent.mkdir(parents=True,exist_ok=True)
    registry_path().write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
def identities(event):
    vals=[('orca_session_id',os.environ.get('ORCA_AGENT_SESSION_ID')),('conversation_id',event.get('conversationId')),('conversation_id',os.environ.get('ANTIGRAVITY_CONVERSATION_ID'))]
    return [(k,v.strip()) for k,v in vals if isinstance(v,str) and v.strip()]
def binding_for(event):
    reg=read_registry()
    for field,key in identities(event):
        for binding_key,b in reg.items():
            if isinstance(b,dict) and b.get(field)==key: return binding_key,b
    return None,None
def write_liveness(event):
    name=event.get('hookEventName'); ids=identities(event)
    if name not in EVENTS or not ids: return
    record={'hookEventName':name,'ran_at':datetime.now(timezone.utc).isoformat(),'session_ids':{k:v for k,v in ids}}
    liveness_path().parent.mkdir(parents=True,exist_ok=True); liveness_path().write_text(json.dumps(record,sort_keys=True)+'\n',encoding='utf-8')
def liveness(max_age):
    try: x=json.loads(liveness_path().read_text(encoding='utf-8'))
    except (OSError,json.JSONDecodeError): return False
    name=x.get('hookEventName'); ids=x.get('session_ids'); stamp=datetime.fromisoformat(x.get('ran_at','').replace('Z','+00:00'))
    age=(datetime.now(timezone.utc)-stamp).total_seconds()
    return bool(name in EVENTS and isinstance(ids,dict) and any(isinstance(v,str) and v.strip() for v in ids.values()) and 0<=age<=max_age)
def head(cwd):
    try:
        x=subprocess.run(['git','rev-parse','--verify','HEAD^{commit}'],cwd=cwd,capture_output=True,text=True,timeout=3).stdout.strip().lower()
        return x if re.fullmatch('[0-9a-f]{40}',x) else None
    except (OSError,subprocess.SubprocessError): return None
def valid_receipt(binding,cwd):
    target=binding.get('check_close_receipt_path_or_dir'); commit=head(cwd)
    if not target or not commit: return False
    p=Path(target); files=[p] if p.is_file() else sorted(p.glob('*.json')) if p.is_dir() else []
    for f in files:
        try: r=json.loads(f.read_text(encoding='utf-8'))
        except (OSError,json.JSONDecodeError): continue
        if r.get('status')=='PASS' and r.get('current_sha')==commit and r.get('item_number')==binding.get('item_number'): return True
    return False
def split_commands(text):
    lexer=shlex.shlex(text,posix=True,punctuation_chars=';&|')
    lexer.whitespace_split=True; lexer.commenters=''
    segments=[]; current=[]
    try: tokens=list(lexer)
    except ValueError: return []
    for t in tokens:
        if t and all(c in ';&|' for c in t):
            if current: segments.append(current); current=[]
        else: current.append(t)
    if current: segments.append(current)
    return segments
def argv_orca(args):
    if not args: return False,0
    base=Path(args[0]).name
    if base=='orca': return True,1
    if re.fullmatch(r'\$\{ORCA_CLI_COMMAND:-orca\}',args[0]): return True,1
    return False,0
def opt(args,key):
    for i,a in enumerate(args):
        if a==key and i+1<len(args): return args[i+1]
        if a.startswith(key+'='): return a.split('=',1)[1]
    return None
def shared_path(event):
    ti=event.get('toolInput',{}); name=event.get('toolCall',{}).get('name')
    if name in ('write_file','edit_file') or event.get('toolName') in ('write_file','edit_file'):
        if isinstance(ti,dict):
            v=ti.get('Path',ti.get('path',ti.get('file_path')))
            return isinstance(v,str) and Path(v).name in ('MEMORY.md','SOUL.md')
    return False
def command_denial(event,b):
    item=str(b.get('item_number')); bot=b.get('bot_name'); tool=event.get('toolCall',{}).get('name',event.get('toolName'))
    ti=event.get('toolCall',{}).get('args',event.get('toolInput',{}))
    if tool in ('write_file','edit_file'):
        if isinstance(ti,dict):
            v=ti.get('Path',ti.get('path',ti.get('file_path')))
            if isinstance(v,str) and Path(v).name in ('MEMORY.md','SOUL.md'): return 'Task-line sessions must not edit shared MEMORY.md or SOUL.md.'
    text=''
    if isinstance(ti,dict): text=ti.get('CommandLine',ti.get('command',ti.get('command_line','')))
    if tool=='run_command' and isinstance(text,str):
        if re.search(r'(?:>>?|\btee)\s*(?:[^\s]*[/\\])?(?:MEMORY|SOUL)\.md\b',text): return 'Task-line sessions must not edit shared MEMORY.md or SOUL.md.'
        for args in split_commands(text):
            yes,i=argv_orca(args)
            if not yes: continue
            a=args[i:]
            if len(a)>=4 and a[:3]==['bot','item','done'] and a[3]==item and not valid_receipt(b,event.get('cwd') or '.'): return 'Item closure requires a passing check-close receipt for this Item and current HEAD.'
            if len(a)>=3 and a[:3]==['bot','item','set'] and item in a[3:]:
                if opt(a,'--status')=='done' and not valid_receipt(b,event.get('cwd') or '.'): return 'Item closure requires a passing check-close receipt for this Item and current HEAD.'
                if opt(a,'--expected-version') is None: return 'item set requires --expected-version.'
            if len(a)>=3 and a[:2]==['orchestration','send'] and bot and opt(a,'--to')==f'bot:{bot}' and opt(a,'--item')==item and not opt(a,'--chat'): return 'Do not route this Item back to its owning task-line chat.'
            if len(a)>=3 and a[:2]==['orchestration','send'] and bot and opt(a,'--to')==f'bot:{bot}' and opt(a,'--item')==item and not opt(a,'--chat'): return 'Do not route this Item back to its owning task-line chat.'
    return None
def guard(event):
    if not isinstance(event,dict): return {}
    name=event.get('hookEventName')
    write_liveness(event)
    binding_key,b=binding_for(event)
    if not isinstance(b,dict) or b.get('role')!='task-line': return {}
    if name=='PreToolUse':
        reason=command_denial(event,b)
        return {'decision':'deny','reason':reason} if reason else {}
    if name=='PreInvocation' and event.get('invocationNum')==0:
        pending=b.get('pending_criteria',[]); pending=', '.join(pending) if isinstance(pending,list) else str(pending)
        return {'injectSteps':[{'systemMessage':{'systemMessage':f"Item #{b.get('item_number')}\nNorth Star: {b.get('goal_summary','(see Item)')}\nRemaining: {pending or 'review acceptance checklist'}; sync substantive changes to Home Chat."}}]}
    if name=='Stop':
        if bool(event.get('continuationActive')): return {}
        if b.get('sync_pending') is True or (event.get('closureClaimed') is True and not valid_receipt(b,event.get('cwd') or '.')):
            # One continuation per observed stop condition; operator re-arms sync explicitly.
            if b.get('sync_pending') is True:
                reg=read_registry()
                if binding_key in reg and isinstance(reg[binding_key],dict):
                    reg[binding_key]['sync_pending']=False
                save_registry(reg)
            return {'decision':'continue','reason':'Resolve pending Home Chat sync or provide the passing check-close receipt.'}
    return {}
def main(argv=None):
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['hook','bind','unbind','status','liveness','set-sync-pending','record-receipt'],nargs='?',default='hook'); p.add_argument('--orca-session-id'); p.add_argument('--conversation-id'); p.add_argument('--data'); p.add_argument('--receipt'); p.add_argument('--max-age-seconds',type=int,default=300); a=p.parse_args(argv)
    if a.action=='hook':
        try: event=json.load(sys.stdin)
        except (ValueError,TypeError): print('{}'); return 0
        print(json.dumps(guard(event),ensure_ascii=False,separators=(',',':'))); return 0
    if a.action=='liveness':
        try: ok=liveness(a.max_age_seconds)
        except (OSError,ValueError,TypeError,KeyError): ok=False
        print(json.dumps({'live':ok})); return 0 if ok else 2
    if a.action=='status': print(json.dumps({'bindings':read_registry(),'liveness':liveness_path().exists()},sort_keys=True)); return 0
    keys=[x for x in (a.orca_session_id,a.conversation_id) if isinstance(x,str) and x.strip()]
    if not keys: print('an explicit --orca-session-id and/or --conversation-id is required',file=sys.stderr); return 1
    reg=read_registry()
    if a.action=='bind':
        try: data=json.loads(a.data or '{}')
        except ValueError as e: print(str(e),file=sys.stderr); return 1
        if not isinstance(data,dict) or data.get('role') not in ('home','task-line'): print('bind data requires role home or task-line',file=sys.stderr); return 1
        data=dict(data)
        if a.orca_session_id: data['orca_session_id']=a.orca_session_id.strip()
        if a.conversation_id: data['conversation_id']=a.conversation_id.strip()
        binding_key=('orca:' + data['orca_session_id']) if data.get('orca_session_id') else ('conv:' + data['conversation_id'])
        reg[binding_key]=data
    else:
        matches=[k for k,v in reg.items() if isinstance(v,dict) and any(v.get(field)==key for field,key in [('orca_session_id',a.orca_session_id),('conversation_id',a.conversation_id)] if key)]
        if a.action=='unbind':
            for k in matches: reg.pop(k,None)
        elif a.action=='set-sync-pending':
            for k in matches: reg[k]['sync_pending']=True
        elif a.action=='record-receipt':
            if not a.receipt: print('--receipt is required',file=sys.stderr); return 1
            for k in matches: reg[k]['check_close_receipt_path_or_dir']=a.receipt
        else: return 1
    save_registry(reg); print(json.dumps({'updated':len(keys)},sort_keys=True)); return 0
if __name__=='__main__': raise SystemExit(main())
