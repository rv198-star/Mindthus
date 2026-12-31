import importlib.util, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 s=importlib.util.spec_from_file_location(name,ROOT/path); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
H=module('orca_hook','skills/orca-dispatch/scripts/orca_runtime_hook.py')

class RuntimeHookTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name); self.old_state=os.environ.get('ORCA_DISPATCH_STATE_DIR'); os.environ['ORCA_DISPATCH_STATE_DIR']=str(self.root/'state'); self.addCleanup(self.restore_state); H.registry_path=lambda:self.root/'registry.json'; H.liveness_path=lambda:self.root/'hook-last-run.json'; os.environ.pop('ORCA_AGENT_SESSION_ID',None); os.environ.pop('ANTIGRAVITY_CONVERSATION_ID',None)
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
if __name__=='__main__': unittest.main()
