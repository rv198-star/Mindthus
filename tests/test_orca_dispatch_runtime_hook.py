import importlib.util, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 s=importlib.util.spec_from_file_location(name,ROOT/path); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
H=module('orca_hook','skills/orca-dispatch/scripts/orca_runtime_hook.py')

class RuntimeHookTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name); self.old_state=os.environ.get('ORCA_DISPATCH_STATE_DIR'); os.environ['ORCA_DISPATCH_STATE_DIR']=str(self.root/'state'); self.addCleanup(self.restore_state); H.registry_path=lambda:self.root/'registry.json'; H.liveness_path=lambda:self.root/'hook-last-run.json'
  for key in ('ORCA_AGENT_SESSION_ID','ANTIGRAVITY_CONVERSATION_ID'):
   value=os.environ.pop(key,None)
   if value is not None: self.addCleanup(os.environ.__setitem__,key,value)
   else: self.addCleanup(os.environ.pop,key,None)
  H.save_registry({'task':{'role':'task-line','item_number':8,'bot_name':'Worker','orca_session_id':'orca-chat-uuid','conversation_id':'agent-conv-uuid','goal_summary':'Ship change','pending_criteria':['tests']},'home':{'role':'home','orca_session_id':'home-uuid','conversation_id':'home-conv'}})
 def restore_state(self):
  if self.old_state is None: os.environ.pop('ORCA_DISPATCH_STATE_DIR',None)
  else: os.environ['ORCA_DISPATCH_STATE_DIR']=self.old_state
 def event(self,tool='run_command',cmd='',**kw): return {'hookEventName':'PreToolUse','conversationId':'agent-conv-uuid','cwd':str(self.root),'toolCall':{'name':tool,'args':{'CommandLine':cmd}},**kw}
 def runhook(self,e): return H.guard(e)
 def test_state_paths_stay_outside_repo_and_overrides_work(self):
  old={k:os.environ.pop(k,None) for k in ('ORCA_DISPATCH_STATE_DIR','XDG_STATE_HOME')}
  try:
   H.registry_path=lambda:H.state_dir()/'bindings.json'; H.liveness_path=lambda:H.state_dir()/'hook-last-run.json'
   default_registry=H.registry_path(); default_live=H.liveness_path()
   skill=ROOT/'skills'/'orca-dispatch'; self.assertFalse(default_registry.is_relative_to(skill)); self.assertFalse(default_live.is_relative_to(skill))
   self.assertFalse((skill/'scripts'/'bindings.json').exists())
   os.environ['ORCA_DISPATCH_STATE_DIR']=str(self.root/'chosen'); self.assertEqual(H.registry_path(),self.root/'chosen'/'bindings.json'); self.assertEqual(H.liveness_path(),self.root/'chosen'/'hook-last-run.json')
   os.environ.pop('ORCA_DISPATCH_STATE_DIR'); os.environ['XDG_STATE_HOME']=str(self.root/'xdg'); self.assertEqual(H.registry_path(),self.root/'xdg'/'orca-dispatch'/'bindings.json')
  finally:
   for k,v in old.items():
    if v is None: os.environ.pop(k,None)
    else: os.environ[k]=v
 def test_dual_identity_primary_fallback_and_home_passthrough(self):
  os.environ['ORCA_AGENT_SESSION_ID']='orca-chat-uuid'
  self.assertEqual(self.runhook({'hookEventName':'PreInvocation','conversationId':'wrong','invocationNum':0})['injectSteps'][0]['systemMessage']['systemMessage'].splitlines()[0],'Item #8')
  os.environ.pop('ORCA_AGENT_SESSION_ID')
  self.assertIn('injectSteps',self.runhook({'hookEventName':'PreInvocation','conversationId':'agent-conv-uuid','invocationNum':0}))
  self.assertEqual(self.runhook({'hookEventName':'Stop','conversationId':'home-conv'}),{})
  self.assertEqual(self.runhook({'hookEventName':'Stop','conversationId':'unmanaged'}),{})
 def test_pretool_command_parsing_and_closure_receipt(self):
  e=self.event(cmd='echo "orca bot item done 8"'); self.assertEqual(self.runhook(e),{})
  for command in ('orca bot item done 8','git status && /opt/bin/orca bot item done 8','echo ok || orca bot item done 8','orca bot item set --title hi 8 --expected-version=3 --status=done'):
   self.assertEqual(self.runhook(self.event(cmd=command)).get('decision'),'deny',command)
  self.assertEqual(self.runhook(self.event(cmd='git commit -m "orca bot item done 8"')), {})
  self.assertEqual(self.runhook(self.event(cmd='orca bot item set 8 --expected-version 3')), {})
  receipt={'status':'PASS','item_number':8,'current_sha':H.head(str(self.root))}
  # Create a real repository and bind a current-HEAD receipt.
  subprocess.run(['git','init','-q',str(self.root)],check=True); subprocess.run(['git','-C',str(self.root),'-c','user.name=Worker','-c','user.email=worker@example.invalid','commit','--allow-empty','-m','base'],check=True,capture_output=True)
  receipt['current_sha']=H.head(str(self.root)); p=self.root/'receipt.json'; p.write_text(json.dumps(receipt)); r=H.read_registry(); r['task']['check_close_receipt_path_or_dir']=str(p); H.save_registry(r)
  self.assertEqual(self.runhook(self.event(cmd='orca bot item done 8')), {})
 def test_expected_version_flag_forms_and_self_route(self):
  for command in ('orca bot item set 8 --expected-version 5','orca bot item set --expected-version=5 8'):
   self.assertEqual(self.runhook(self.event(cmd=command)),{})
  for command in ('orca bot item set 8 --title x','orca bot item set --title=x 8'):
   self.assertEqual(self.runhook(self.event(cmd=command)).get('decision'),'deny')
  self.assertEqual(self.runhook(self.event(cmd='orca orchestration send --to=bot:Worker --item=8')),{'decision':'deny','reason':'Do not route this Item back to its owning task-line chat.'})
  self.assertEqual(self.runhook(self.event(cmd='orca orchestration send --item 8 --chat other --to bot:Worker')), {})
 def test_shared_files_and_home_allow(self):
  for tool in ('write_file','edit_file'):
   e={'hookEventName':'PreToolUse','conversationId':'agent-conv-uuid','cwd':str(self.root),'toolCall':{'name':tool,'args':{'Path':'some/dir/MEMORY.md'}}}; self.assertEqual(self.runhook(e).get('decision'),'deny')
  self.assertEqual(self.runhook(self.event(cmd='echo x > SOUL.md')).get('decision'),'deny')
  reg=H.read_registry(); reg['task']['role']='home'; H.save_registry(reg)
  self.assertEqual(self.runhook(self.event('write_file',Path='MEMORY.md')), {})
 def test_binding_keys_do_not_collide_after_unbind(self):
  H.save_registry({})
  def bind(session,conversation):
   self.assertEqual(H.main(['bind','--orca-session-id',session,'--conversation-id',conversation,'--data',json.dumps({'role':'task-line','item_number':7,'pending_criteria':[]})]),0)
  bind('session-A','conv-A'); bind('session-B','conv-B')
  self.assertEqual(H.main(['unbind','--orca-session-id','session-A']),0)
  bind('session-C','conv-C')
  reg=H.read_registry(); self.assertIn('orca:session-B',reg); self.assertIn('orca:session-C',reg)
  e={'hookEventName':'PreToolUse','conversationId':'conv-B','cwd':str(self.root),'toolCall':{'name':'run_command','args':{'CommandLine':'orca bot item done 7'}}}
  self.assertEqual(H.guard(e).get('decision'),'deny')
 def test_stop_sync_pending_is_one_shot(self):
  reg=H.read_registry(); reg['task']['sync_pending']=True; H.save_registry(reg)
  stop={'hookEventName':'Stop','conversationId':'agent-conv-uuid','continuationActive':False}
  first=self.runhook(stop); self.assertEqual(first.get('decision'),'continue'); self.assertFalse(H.read_registry()['task']['sync_pending'])
  self.assertEqual(self.runhook(stop),{})
 def test_invocation_stop_and_strict_schemas(self):
  x=self.runhook({'hookEventName':'PreInvocation','conversationId':'agent-conv-uuid','invocationNum':0})
  self.assertEqual(set(x),{'injectSteps'}); self.assertEqual(set(x['injectSteps'][0]),{'systemMessage'})
  self.assertEqual(self.runhook({'hookEventName':'PreInvocation','conversationId':'agent-conv-uuid','invocationNum':1}),{})
  for e in ({'hookEventName':'Stop','conversationId':'agent-conv-uuid','continuationActive':True},{'hookEventName':'Stop','conversationId':'agent-conv-uuid'}): self.assertEqual(self.runhook(e),{})
  reg=H.read_registry(); reg['task']['sync_pending']=True; H.save_registry(reg)
  self.assertEqual(set(self.runhook({'hookEventName':'Stop','conversationId':'agent-conv-uuid'})),{'decision','reason'})
 def test_liveness_strict_and_fresh(self):
  H.write_liveness({'hookEventName':'NotReal','conversationId':'agent-conv-uuid'}); self.assertFalse(H.liveness(300))
  H.write_liveness({'hookEventName':'Stop','conversationId':'agent-conv-uuid'}); self.assertTrue(H.liveness(300)); self.assertFalse(H.liveness(-1))
  H.liveness_path().write_text(json.dumps({'hookEventName':'Stop','session_ids':{},'ran_at':'2000-01-01T00:00:00+00:00'})); self.assertFalse(H.liveness(1))
 def test_cli_requires_ids_lifecycle_and_malformed_input(self):
  script=str(ROOT/'skills/orca-dispatch/scripts/orca_runtime_hook.py')
  r=subprocess.run([sys.executable,script,'bind'],capture_output=True); self.assertNotEqual(r.returncode,0)
  r=subprocess.run([sys.executable,script,'bind','--conversation-id','new','--data','{"role":"task-line","item_number":9}'],capture_output=True); self.assertEqual(r.returncode,0,r.stderr)
  status=subprocess.run([sys.executable,script,'status'],capture_output=True,text=True); self.assertIn('bindings',status.stdout)
  live=subprocess.run([sys.executable,script,'liveness'],capture_output=True,text=True); self.assertIn('live',live.stdout)
  r=subprocess.run([sys.executable,script,'unbind','--conversation-id','new'],capture_output=True); self.assertEqual(r.returncode,0)
  malformed=subprocess.run([sys.executable,script,'hook'],input='{bad',text=True,capture_output=True); self.assertEqual((malformed.returncode,malformed.stdout.strip()),(0,'{}'))

 def bind_runtime(self,runtime,session,conversation,role='task-line',*extra):
  return H.main(['bind','--runtime',runtime,'--orca-session-id',session,
                 '--conversation-id',conversation,'--data',json.dumps({'role':role,'item_number':8}),*extra])

 def native(self,runtime,conversation,name,command=None,**fields):
  if runtime=='antigravity':
   event={'hookEventName':name,'conversationId':conversation,'toolName':'run_command',
          'toolInput':{'CommandLine':command},'cwd':str(self.root)}
  else:
   event={'hook_event_name':name,'session_id':conversation,'tool_name':'bash' if runtime=='pi' else 'Bash',
          'tool_input':{'command':command},'cwd':str(self.root)}
  return H.native_hook(runtime,{**event,**fields})

 def test_native_return_contracts_and_unbound_passthrough(self):
  for runtime in H.RUNTIMES:
   with self.subTest(runtime=runtime):
    sid,conversation=f'{runtime}-orca',f'{runtime}-native'
    os.environ['ORCA_AGENT_SESSION_ID']=sid
    self.assertEqual(self.bind_runtime(runtime,sid,conversation),0)
    name='tool_call' if runtime=='pi' else 'PreToolUse'
    self.assertEqual(self.native(runtime,conversation,name,'orca bot item show 8'),{})
    self.assertEqual(self.native(runtime,conversation,name,'orca bot item set 8 --expected-version 4'),{})
    denial=self.native(runtime,conversation,name,'orca bot item set 8 --title missing-version')
    if runtime in ('codex','claude'):
     self.assertEqual(denial['hookSpecificOutput']['permissionDecision'],'deny')
    else:
     self.assertEqual(denial['decision'],'deny')
    self.assertTrue(self.native(runtime,conversation,name,'orca bot item set 9 --expected-version 8'))
    self.assertEqual(self.native(runtime,'unknown',name,'orca bot item done 8'),{})
    self.assertTrue(H.liveness(300,runtime))
    os.environ.pop('ORCA_AGENT_SESSION_ID')
    self.assertEqual(self.native(runtime,conversation,name,'orca bot item done 8'),{})
    self.assertFalse(H.liveness(300,runtime))
    self.assertEqual(H.main(['unbind','--runtime',runtime,'--orca-session-id',sid,'--conversation-id',conversation]),0)

 def test_replacement_fences_old_runtime_and_old_chat(self):
  self.assertEqual(self.bind_runtime('codex','same-chat','first'),0)
  self.assertEqual(self.bind_runtime('claude','same-chat','second'),1)
  self.assertEqual(self.bind_runtime('claude','same-chat','second','task-line','--replace'),0)
  os.environ['ORCA_AGENT_SESSION_ID']='same-chat'
  self.assertTrue(self.native('codex','first','PreToolUse','orca orchestration reply --id prior'))
  self.assertEqual(self.native('codex','first','UserPromptSubmit'),{})
  self.assertEqual(self.native('claude','second','PreToolUse','orca bot item set 8 --expected-version=4'),{})
  self.assertIn('Item #8',self.native('claude','second','UserPromptSubmit')['hookSpecificOutput']['additionalContext'])
  self.assertEqual(self.bind_runtime('pi','takeover-chat','third','task-line','--replace'),0)
  self.assertTrue(self.native('claude','second','PreToolUse','orca bot item set 8 --expected-version=5'))
  os.environ['ORCA_AGENT_SESSION_ID']='takeover-chat'
  self.assertEqual(self.native('pi','third','tool_call','orca bot item set 8 --expected-version=5'),{})
  self.assertEqual(self.native('pi','third','tool_call','orca bot item set 8 --expected-version=5',
                               hook_event_name='unknown'),{})

 def test_worker_and_home_are_distinct_roles(self):
  self.assertEqual(self.bind_runtime('claude','worker','one','worker'),0)
  self.assertEqual(self.bind_runtime('claude','home','two','home'),0)
  os.environ['ORCA_AGENT_SESSION_ID']='worker'
  self.assertTrue(self.native('claude','one','PreToolUse','orca bot item set 8 --expected-version=1'))
  self.assertEqual(self.native('claude','one','PreToolUse','orca orchestration send --type worker_done'),{})
  os.environ['ORCA_AGENT_SESSION_ID']='home'
  self.assertEqual(self.native('claude','two','PreToolUse','orca orchestration worker-start --agent pi'),{})
  self.assertEqual(self.native('claude','two','UserPromptSubmit'),{})

 def test_native_stop_is_one_shot_across_invocations(self):
  self.assertEqual(self.bind_runtime('claude','task-chat','thread'),0)
  args=['set-sync-pending','--runtime','claude','--orca-session-id','task-chat','--conversation-id','thread']
  self.assertEqual(H.main(args),0)
  os.environ['ORCA_AGENT_SESSION_ID']='task-chat'
  self.assertEqual(self.native('claude','thread','Stop',stop_hook_active=True),{})
  self.assertEqual(self.native('claude','thread','Stop')['decision'],'block')
  self.assertEqual(self.native('claude','thread','Stop'),{})

 def test_codex_native_patch_checks_shared_source_and_destination(self):
  self.assertEqual(self.bind_runtime('codex','task-chat','thread'),0)
  os.environ['ORCA_AGENT_SESSION_ID']='task-chat'
  for patch in ('*** Update File: notes/SOUL.md\n','*** Update File: notes/DRAFT.md\n*** Move to: MEMORY.md\n'):
   self.assertTrue(self.native('codex','thread','PreToolUse',patch,tool_name='apply_patch'))
  self.assertEqual(self.native('codex','thread','PreToolUse',
                               '*** Add File: docs/notes.md\n',tool_name='apply_patch'),{})

 def test_native_closure_uses_check_close_receipt(self):
  subprocess.run(['git','init','-q',str(self.root)],check=True)
  subprocess.run(['git','-C',str(self.root),'-c','user.name=Worker','-c','user.email=worker@example.invalid',
                  'commit','--allow-empty','-m','base'],check=True,capture_output=True)
  commit=H.head(str(self.root))
  self.assertEqual(self.bind_runtime('claude','task-chat','thread'),0)
  os.environ['ORCA_AGENT_SESSION_ID']='task-chat'
  close=module('check_close','skills/orca-dispatch/scripts/check_close.py')
  receipt=close.evaluate({'number':8,'criteria':['synthetic']},
                         {'criteria':[{'text':'synthetic','verified':True,'evidence':'fixture'}],
                          'audit':{'verified_sha':commit}},commit)
  path=self.root/'receipt.json'
  self.assertEqual(H.main(['record-receipt','--runtime','claude','--orca-session-id','task-chat',
                           '--conversation-id','thread','--receipt',str(path)]),0)
  command='orca bot item set 8 --expected-version 4 --status done'
  path.write_text(json.dumps(receipt))
  self.assertEqual(self.native('claude','thread','PreToolUse',command),{})
  receipt['criteria'][0]['evidence']='changed after receipt'
  path.write_text(json.dumps(receipt))
  self.assertTrue(self.native('claude','thread','PreToolUse',command))

 def test_worktree_closure_requires_live_item_owner_worktree_and_revision(self):
  worktree=self.root/'checkout'
  subprocess.run(['git','init','-q',str(worktree)],check=True)
  def commit(message):
   subprocess.run(['git','-C',str(worktree),'-c','user.name=Worker','-c','user.email=worker@example.invalid',
                   'commit','--allow-empty','-m',message],check=True,capture_output=True)
  commit('base')
  sha=H.head(str(worktree))
  item={'number':8,'chat':{'kind':'chat','id':'task-chat','wasHome':False}}
  tree={'path':str(worktree),'isBare':False,'isArchived':False,
        'identity':{'executionHostId':'local','key':'wt2:local:fixture'}}
  args=['--runtime','claude','--orca-session-id','task-chat','--conversation-id','thread']
  os.environ['ORCA_AGENT_SESSION_ID']='task-chat'
  updated='orca bot item set 8 --expected-version 4 --status done'
  close=module('check_close','skills/orca-dispatch/scripts/check_close.py')
  receipt=close.evaluate({'number':8,'criteria':['synthetic']},
                         {'criteria':[{'text':'synthetic','verified':True,'evidence':'fixture'}],
                          'audit':{'verified_sha':sha}},sha)
  path=self.root/'receipt.json'
  path.write_text(json.dumps(receipt))
  with patch.object(H,'orca_result',side_effect=lambda _,field:{'item':item,'worktree':tree}[field]):
   self.assertEqual(self.bind_runtime('claude','task-chat','thread','task-line',
                                      '--closure-worktree','identity:wt2:local:fixture'),0)
   self.assertEqual(H.main(['record-receipt',*args,'--receipt',str(path)]),0)
   self.assertEqual(self.native('claude','thread','PreToolUse',updated),{})
   self.assertTrue(self.native('claude','thread','PreToolUse','orca bot item done 8'))
   self.assertTrue(self.native('claude','thread','PreToolUse','orca bot item reassign 8 --to owner'))
   item['chat']['id']='successor'
   self.assertTrue(self.native('claude','thread','PreToolUse',updated))
   self.assertEqual(self.bind_runtime('claude','task-chat','thread','task-line',
                                      '--closure-worktree','identity:wt2:local:fixture'),1)
   item['chat']['id']='task-chat'
   tree['isArchived']=True
   self.assertTrue(self.native('claude','thread','PreToolUse',updated))
   tree['isArchived']=False
   with patch.dict(os.environ,{'GIT_DIR':str(worktree/'.git')}):
    self.assertIsNone(H.head(str(self.root)))
   commit('new head')
   self.assertTrue(self.native('claude','thread','PreToolUse',updated))
  self.assertEqual(H.native_hook('pi','not-a-dict'),{})

 def test_pi_adapter_contract_and_permission_boundary(self):
  os.environ['ORCA_AGENT_SESSION_ID']='orca-chat-uuid'
  self.assertEqual(self.bind_runtime('pi','orca-chat-uuid','agent-conv-uuid'),0)
  denied=H.native_hook('pi',{'hook_event_name':'tool_call','session_id':'agent-conv-uuid',
                            'tool_name':'bash','tool_input':{'command':'orca bot item set 9 --title synthetic'}})
  self.assertEqual(denied,{'decision':'deny','reason':'Task-line sessions may only update their bound Item.'})
  # No denial is pass-through, not an explicit permission allow.
  self.assertEqual(H.native_hook('pi',{'hook_event_name':'tool_call','session_id':'agent-conv-uuid',
                                       'tool_name':'bash','tool_input':{'command':'orca bot item show 8'}}),{})
  self.assertEqual(H.native_hook('pi',{'hook_event_name':'tool_call','session_id':'unknown',
                                       'tool_name':'bash','tool_input':{'command':'orca bot item set 9 --title synthetic'}}),{})
  self.assertNotIn('PermissionRequest',H.PI_EVENTS)
  self.assertEqual(H.main(['unbind','--runtime','pi','--orca-session-id','orca-chat-uuid',
                           '--conversation-id','agent-conv-uuid']),0)

 def test_antigravity_taskline_exact_synthetic_item_matcher(self):
  os.environ['ORCA_AGENT_SESSION_ID']='orca-chat-uuid'
  self.assertEqual(self.bind_runtime('antigravity','orca-chat-uuid','ag-conv'),0)
  def event(command, tool='run_command'):
   return {'hookEventName':'PreToolUse','conversationId':'ag-conv','toolName':tool,
           'toolInput':{'CommandLine':command},'cwd':str(self.root)}
  # This is a synthetic non-bound Item number; unit fixture never invokes Orca CLI.
  denied=H.native_hook('antigravity',event('orca bot item set --title M270_SYNTHETIC 2147483647'))
  self.assertEqual(denied,{'decision':'deny','reason':'Task-line sessions may only update their bound Item.'})
  self.assertEqual(H.native_hook('antigravity',event('orca bot item show 2147483647')),{})
  self.assertEqual(H.native_hook('antigravity',event('orca bot item set --title M270_SYNTHETIC 2147483647','write_file')),{})
  self.assertEqual(H.main(['unbind','--runtime','antigravity','--orca-session-id','orca-chat-uuid',
                           '--conversation-id','ag-conv']),0)

 def test_antigravity_roles_are_distinct_in_unit_fixtures(self):
  for role in ('home','task-line','worker'):
   session, conv=f'ag-{role}',f'conv-{role}'
   os.environ['ORCA_AGENT_SESSION_ID']=session
   self.assertEqual(self.bind_runtime('antigravity',session,conv,role),0)
   event={'hookEventName':'PreToolUse','conversationId':conv,'toolName':'run_command',
          'toolInput':{'CommandLine':'orca bot item set --title M270_SYNTHETIC 2147483647'},'cwd':str(self.root)}
   result=H.native_hook('antigravity',event)
   if role=='task-line':
    self.assertEqual(result,{'decision':'deny','reason':'Task-line sessions may only update their bound Item.'})
   elif role=='worker':
    self.assertEqual(result,{'decision':'deny','reason':'Workers return evidence to their coordinator. The task Chat owns Item writes.'})
   else:
    self.assertEqual(result,{})
   self.assertEqual(H.main(['unbind','--runtime','antigravity','--orca-session-id',session,
                            '--conversation-id',conv]),0)

 if __name__=='__main__': unittest.main()
