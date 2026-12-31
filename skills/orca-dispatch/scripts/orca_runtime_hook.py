#!/usr/bin/env python3
"""Opt-in Orca process guards with native Agent adapters."""
from __future__ import annotations
import argparse, hashlib, json, os, re, shlex, subprocess, sys, tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

EVENTS={
    'SessionStart','SessionEnd','UserPromptSubmit','PreToolUse','PostToolUse',
    'PreInvocation','PostInvocation','Stop','Interrupt',
}
RUNTIMES=('antigravity','codex','claude','pi')
PI_EVENTS={
    'session_start':'SessionStart',
    'before_agent_start':'UserPromptSubmit',
    'tool_call':'PreToolUse',
    'tool_result':'PostToolUse',
    'agent_before_settle':'Stop',
    'session_shutdown':'SessionEnd',
}
TOOL_NAMES={
    'Bash':'run_command','shell':'run_command','exec_command':'run_command','bash':'run_command',
    'Write':'write_file','write':'write_file','Edit':'edit_file','MultiEdit':'edit_file','edit':'edit_file',
}
SHARED_FILES=('MEMORY.md','SOUL.md')
PATCH_PATH=re.compile(r'^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$',re.MULTILINE)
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
def atomic_json(path, payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,encoding='utf-8',mode='w',delete=False) as f:
        temporary=Path(f.name)
        try:
            json.dump(payload,f,ensure_ascii=False,sort_keys=True)
            f.write('\n')
            f.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
def save_registry(x):
    atomic_json(registry_path(),x)
@contextmanager
def registry_lock():
    path=registry_path().with_suffix('.lock')
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a+b') as f:
        if os.name=='nt':
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_LOCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX)
        yield
def identities(event, runtime=None):
    vals=[('orca_session_id',os.environ.get('ORCA_AGENT_SESSION_ID')),('conversation_id',event.get('conversationId'))]
    if runtime is None:
        vals.append(('conversation_id',os.environ.get('ANTIGRAVITY_CONVERSATION_ID')))
    return [(k,v.strip()) for k,v in vals if isinstance(v,str) and v.strip()]
def runtime_key(runtime, orca_session_id, conversation_id):
    return json.dumps([runtime,orca_session_id,conversation_id],separators=(',',':'))
def binding_for(event, runtime=None, registry=None):
    reg=read_registry() if registry is None else registry
    if runtime is not None:
        ids=dict(identities(event,runtime))
        orca_sid=ids.get('orca_session_id')
        native_sid=ids.get('conversation_id')
        if orca_sid and native_sid:
            key=runtime_key(runtime,orca_sid,native_sid)
            return key,reg.get(key)
        return None,None
    for field,key in identities(event):
        for binding_key,b in reg.items():
            if isinstance(b,dict) and 'runtime' not in b and b.get(field)==key: return binding_key,b
    return None,None
def liveness_file(runtime=None):
    path=liveness_path()
    return path.with_name(f'hook-last-run-{runtime}.json') if runtime else path
def write_liveness(event, runtime=None):
    name=event.get('hookEventName'); ids=identities(event,runtime)
    if name not in EVENTS or not ids: return
    record={'hookEventName':name,'ran_at':datetime.now(timezone.utc).isoformat(),'session_ids':{k:v for k,v in ids}}
    atomic_json(liveness_file(runtime),record)
def liveness(max_age, runtime=None):
    try: x=json.loads(liveness_file(runtime).read_text(encoding='utf-8'))
    except (OSError,json.JSONDecodeError): return False
    name=x.get('hookEventName'); ids=x.get('session_ids'); stamp=datetime.fromisoformat(x.get('ran_at','').replace('Z','+00:00'))
    age=(datetime.now(timezone.utc)-stamp).total_seconds()
    if name not in EVENTS or not isinstance(ids,dict) or not 0<=age<=max_age: return False
    if runtime:
        return all(isinstance(ids.get(k),str) and ids[k].strip() for k in ('orca_session_id','conversation_id'))
    return any(isinstance(v,str) and v.strip() for v in ids.values())
def git_revision(cwd, *args):
    try:
        env={key:value for key,value in os.environ.items() if not key.startswith('GIT_')}
        return subprocess.run(['git','rev-parse',*args],cwd=cwd,env=env,
                              capture_output=True,text=True,check=True,timeout=2).stdout.strip()
    except (OSError,subprocess.SubprocessError): return None
def head(cwd):
    commit=git_revision(cwd,'--verify','HEAD^{commit}')
    return commit if commit and re.fullmatch('[0-9a-f]{40}',commit) else None
def orca_result(args, field):
    executable=os.environ.get('ORCA_CLI_COMMAND') or 'orca'
    try:
        result=subprocess.run([executable,*args,'--environment','local','--json'],
                              check=True,capture_output=True,text=True,timeout=1.5)
        payload=json.loads(result.stdout)
        value=payload['result'][field] if payload.get('ok') is True else None
        return value if isinstance(value,dict) else {}
    except (OSError,subprocess.SubprocessError,ValueError,KeyError,TypeError,AttributeError):
        return {}
def closure_worktree(binding, selector):
    item=orca_result(['bot','item','show',str(binding['item_number'])],'item')
    chat=item.get('chat') or {}
    if (item.get('number')!=binding['item_number'] or chat.get('kind')!='chat'
        or chat.get('id')!=binding['orca_session_id'] or chat.get('wasHome') is not False):
        return None
    tree=orca_result(['worktree','show','--worktree',selector],'worktree')
    identity=tree.get('identity') or {}
    path=tree.get('path')
    if (identity.get('executionHostId')!='local' or tree.get('isBare') is not False
        or tree.get('isArchived') is not False or f"identity:{identity.get('key')}"!=selector
        or not isinstance(path,str) or not Path(path).is_absolute()):
        return None
    try:
        root=Path(path).resolve(strict=True)
        if root.is_dir() and (root/'.git').exists():
            return str(root)
    except (OSError,RuntimeError):
        return None
    return None
def valid_receipt(binding,cwd):
    target=binding.get('check_close_receipt_path_or_dir')
    if not target: return False
    if 'closure_worktree' in binding:
        tree=binding['closure_worktree']
        cwd=closure_worktree(binding,tree['identity'])
        if cwd!=tree['path']: return False
        revision=git_revision(cwd,'--absolute-git-dir','--verify','HEAD^{commit}')
        git_dir,_,commit=(revision or '').partition('\n')
        if git_dir!=tree['git_dir']: return False
    else:
        commit=head(cwd)
    if not target or not commit: return False
    p=Path(target); files=[p] if p.is_file() else sorted(p.glob('*.json')) if p.is_dir() else []
    for f in files:
        try: r=json.loads(f.read_text(encoding='utf-8'))
        except (OSError,json.JSONDecodeError): continue
        if not isinstance(r,dict) or r.get('status')!='PASS' or r.get('current_sha')!=commit or r.get('item_number')!=binding.get('item_number'):
            continue
        if 'runtime' in binding:
            digest=r.pop('receipt_sha256',None)
            canonical=json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
            if (r.get('schema_version')!='mindthus.orca-dispatch.check-close.v1'
                or r.get('verified_sha')!=commit or digest!=hashlib.sha256(canonical).hexdigest()):
                continue
        return True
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
def item_mutation(args):
    return len(args)>=3 and args[:2]==['bot','item'] and args[2] in (
        'add','set','done','cancel','comment','link','unlink','ask','reassign',
    )
def protected_action(args):
    return item_mutation(args) or args[:2] in (
        ['orchestration','reply'],['orchestration','send'],['orchestration','worker-start'],
    )
def item_target(args, item, scoped):
    if not scoped: return item in args[3:]
    selector=opt(args,'--id')
    if selector is not None:
        return selector==item and (args[3].startswith('--') or args[3]==item)
    return args[3:4]==[item]
def command_denial(event,b):
    item=str(b.get('item_number')); bot=b.get('bot_name'); tool=event.get('toolCall',{}).get('name',event.get('toolName'))
    ti=event.get('toolCall',{}).get('args',event.get('toolInput',{}))
    retired=b.get('retired') is True
    worker=b.get('role')=='worker'
    scoped='runtime' in b
    if tool in ('write_file','edit_file','apply_patch'):
        if isinstance(ti,dict):
            v=ti.get('Path',ti.get('path',ti.get('file_path')))
            patch=ti.get('command')
            paths=PATCH_PATH.findall(patch) if tool=='apply_patch' and isinstance(patch,str) else [v]
            if any(isinstance(path,str) and Path(path.strip()).name in SHARED_FILES for path in paths):
                return 'Only Home may edit shared MEMORY.md or SOUL.md.'
    text=''
    if isinstance(ti,dict): text=ti.get('CommandLine',ti.get('command',ti.get('command_line','')))
    if tool=='run_command' and isinstance(text,str):
        if re.search(r'(?:>>?|\btee)\s*(?:[^\s]*[/\\])?(?:MEMORY|SOUL)\.md\b',text): return 'Only Home may edit shared MEMORY.md or SOUL.md.'
        for args in split_commands(text):
            yes,i=argv_orca(args)
            if not yes: continue
            a=args[i:]
            if retired and protected_action(a): return 'This Orca runtime binding was replaced. Re-read the main Item and use its current authorized Chat.'
            if worker and item_mutation(a): return 'Workers return evidence to their coordinator. The task Chat owns Item writes.'
            if scoped and item_mutation(a) and (a[2]=='add' or not item_target(a,item,scoped)):
                return 'Task-line sessions may only update their bound Item.'
            if scoped and a[:3]==['bot','item','reassign'] and opt(a,'--expected-version') is None:
                return 'item reassign requires --expected-version.'
            if 'closure_worktree' in b and a[:3]==['bot','item','done']:
                return 'Worktree-bound closure requires item set --expected-version with --status done.'
            if len(a)>=4 and a[:3]==['bot','item','done'] and item_target(a,item,scoped) and not valid_receipt(b,event.get('cwd') or '.'): return 'Item closure requires a passing check-close receipt for this Item and current HEAD.'
            if len(a)>=4 and a[:3]==['bot','item','set'] and item_target(a,item,scoped):
                if opt(a,'--status')=='done' and not valid_receipt(b,event.get('cwd') or '.'): return 'Item closure requires a passing check-close receipt for this Item and current HEAD.'
                if opt(a,'--expected-version') is None: return 'item set requires --expected-version.'
            if len(a)>=3 and a[:2]==['orchestration','send'] and bot and opt(a,'--to')==f'bot:{bot}' and opt(a,'--item')==item and not opt(a,'--chat'): return 'Do not route this Item back to its owning task-line chat.'
    return None
def bind_context(binding):
    pending=binding.get('pending_criteria',[])
    pending=', '.join(map(str,pending)) if isinstance(pending,list) else str(pending)
    return (
        f"Item #{binding.get('item_number')}\nNorth Star: {binding.get('goal_summary','(see Item)')}\n"
        f"Remaining: {pending or 'review acceptance checklist'}; sync substantive changes to Home Chat."
    )
def guard(event, runtime=None):
    if not isinstance(event,dict): return {}
    name=event.get('hookEventName')
    if name not in EVENTS: return {}
    write_liveness(event,runtime)
    _,b=binding_for(event,runtime)
    if not isinstance(b,dict): return {}
    if name=='PreToolUse':
        reason=command_denial(event,b) if b.get('role') in ('task-line','worker') or b.get('retired') else None
        return {'decision':'deny','reason':reason} if reason else {}
    if b.get('role')!='task-line' or b.get('retired'): return {}
    if name=='PreInvocation' and event.get('invocationNum')==0:
        return {'injectSteps':[{'systemMessage':{'systemMessage':bind_context(b)}}]}
    if name=='UserPromptSubmit':
        return {'context':bind_context(b)}
    if name=='Stop':
        if bool(event.get('continuationActive')): return {}
        if b.get('sync_pending') is True:
            with registry_lock():
                reg=read_registry()
                _,current=binding_for(event,runtime,reg)
                if not isinstance(current,dict) or current.get('retired') or current.get('sync_pending') is not True: return {}
                current['sync_pending']=False
                save_registry(reg)
            return {'decision':'continue','reason':'Resolve pending Home Chat sync or provide the passing check-close receipt.'}
        if event.get('closureClaimed') is True and not valid_receipt(b,event.get('cwd') or '.'):
            return {'decision':'continue','reason':'Provide the passing check-close receipt for the current HEAD.'}
    return {}

def native_hook(runtime, event):
    if not isinstance(event,dict): return {}
    if runtime in (None,'antigravity'):
        return guard(event,runtime)
    name=event.get('hook_event_name')
    if runtime=='pi':
        name=PI_EVENTS.get(name) if isinstance(name,str) else None
    tool=event.get('tool_name')
    result=guard({
        'hookEventName':name,
        'conversationId':event.get('session_id'),
        'cwd':event.get('cwd'),
        'toolName':TOOL_NAMES.get(tool,tool) if isinstance(tool,str) else None,
        'toolInput':event.get('tool_input'),
        'continuationActive':event.get('stop_hook_active') is True,
    },runtime)
    if runtime=='pi':
        return result
    if result.get('decision')=='deny':
        return {'hookSpecificOutput':{
            'hookEventName':'PreToolUse','permissionDecision':'deny','permissionDecisionReason':result['reason'],
        }}
    if 'context' in result:
        return {'hookSpecificOutput':{'hookEventName':'UserPromptSubmit','additionalContext':result['context']}}
    if result.get('decision')=='continue':
        return {'decision':'block','reason':result['reason']}
    return {}

def matching_bindings(registry,args):
    supplied={'orca_session_id':args.orca_session_id,'conversation_id':args.conversation_id}
    pairs=[(field,value) for field,value in supplied.items() if value]
    check=all if args.runtime else any
    return [
        k for k,b in registry.items()
        if isinstance(b,dict) and b.get('runtime')==args.runtime
        and check(b.get(field)==value for field,value in pairs)
    ]

def configure(args, registry):
    if args.action=='bind':
        data=json.loads(args.data or '{}')
        roles=('home','task-line','worker') if args.runtime else ('home','task-line')
        if not isinstance(data,dict) or data.get('role') not in roles:
            raise ValueError(f"bind data requires role {' / '.join(roles)}")
        if any(field in data for field in ('runtime','retired','closure_worktree')):
            raise ValueError('runtime, retirement and closure worktree are controlled by bind flags')
        if args.orca_session_id: data['orca_session_id']=args.orca_session_id.strip()
        if args.conversation_id: data['conversation_id']=args.conversation_id.strip()
        if args.runtime:
            number=data.get('item_number')
            if data['role'] in ('task-line','worker') and (type(number) is not int or number<1):
                raise ValueError('task-line and worker bindings need a positive item_number')
            data['runtime']=args.runtime
            if args.closure_worktree:
                if data['role']!='task-line' or not args.closure_worktree.startswith('identity:'):
                    raise ValueError('--closure-worktree requires a typed task-line and an Orca identity: selector')
                path=closure_worktree(data,args.closure_worktree)
                git_dir=git_revision(path,'--absolute-git-dir') if path else None
                if not git_dir or not head(path):
                    raise ValueError('could not verify the current Item owner and local Git worktree')
                data['closure_worktree']={'identity':args.closure_worktree,'path':path,'git_dir':git_dir}
            key=runtime_key(args.runtime,data['orca_session_id'],data['conversation_id'])
            conflicts=[
                b for k,b in registry.items()
                if k!=key and isinstance(b,dict) and b.get('runtime') and not b.get('retired')
                and (b.get('orca_session_id')==data['orca_session_id'] or (
                    data['role']==b.get('role')=='task-line' and b.get('item_number')==number
                ))
            ]
            if (conflicts or registry.get(key,{}).get('retired')) and not args.replace:
                raise ValueError('binding would replace an active or retired identity; explicit --replace required')
            for previous in conflicts:
                previous['retired']=True
                previous.pop('sync_pending',None)
                previous.pop('check_close_receipt_path_or_dir',None)
        else:
            key=('orca:' + data['orca_session_id']) if data.get('orca_session_id') else ('conv:' + data['conversation_id'])
        registry[key]=data
        return 1
    matches=matching_bindings(registry,args)
    if args.action=='record-receipt' and not args.receipt:
        raise ValueError('--receipt is required')
    updated=0
    for key in matches:
        binding=registry[key]
        if args.action=='unbind':
            registry.pop(key)
        elif binding.get('retired'):
            continue
        elif args.action=='set-sync-pending':
            binding['sync_pending']=True
        elif args.action=='record-receipt':
            binding['check_close_receipt_path_or_dir']=args.receipt
        updated+=1
    return updated

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['hook','bind','unbind','status','liveness','set-sync-pending','record-receipt'],nargs='?',default='hook')
    p.add_argument('--runtime',choices=RUNTIMES)
    p.add_argument('--orca-session-id')
    p.add_argument('--conversation-id')
    p.add_argument('--data')
    p.add_argument('--receipt')
    p.add_argument('--closure-worktree',help='Orca identity: selector for the task-line Git revision')
    p.add_argument('--replace',action='store_true')
    p.add_argument('--max-age-seconds',type=int,default=300)
    a=p.parse_args(argv)
    if a.action=='hook':
        try: result=native_hook(a.runtime,json.load(sys.stdin))
        except (OSError,ValueError,TypeError): result={}
        print(json.dumps(result,ensure_ascii=False,separators=(',',':')))
        return 0
    if a.action=='liveness':
        try: ok=liveness(a.max_age_seconds,a.runtime)
        except (OSError,ValueError,TypeError,KeyError): ok=False
        print(json.dumps({'live':ok})); return 0 if ok else 2
    if a.action=='status':
        print(json.dumps({'bindings':read_registry(),'liveness':liveness_file(a.runtime).exists()},sort_keys=True))
        return 0
    a.orca_session_id=(a.orca_session_id or '').strip().removeprefix('orca_session_id:')
    a.conversation_id=(a.conversation_id or '').strip()
    try:
        if (a.runtime and not (a.orca_session_id and a.conversation_id)) or not (a.orca_session_id or a.conversation_id):
            raise ValueError('runtime bindings require both --orca-session-id and --conversation-id; legacy bindings need at least one')
        if a.closure_worktree and (a.action!='bind' or not a.runtime):
            raise ValueError('--closure-worktree is only supported for typed bind')
        with registry_lock():
            reg=read_registry()
            updated=configure(a,reg)
            if updated: save_registry(reg)
    except (OSError,ValueError) as exc:
        print(str(exc),file=sys.stderr)
        return 1
    print(json.dumps({'updated':updated},sort_keys=True))
    return 0
if __name__=='__main__': raise SystemExit(main())
