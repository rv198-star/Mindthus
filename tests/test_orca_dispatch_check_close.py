import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
 s=importlib.util.spec_from_file_location(name,ROOT/path); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
C=load('check_close','skills/orca-dispatch/scripts/check_close.py')
H=load('runtime_hook','skills/orca-dispatch/scripts/orca_runtime_hook.py')

class CloseTests(unittest.TestCase):
 def test_gates_and_sha_invalidation(self):
  item={'number':7}; ev={'criteria':[{'text':'tests','verified':True}],'audit':{'verified_sha':'abcdef1234567'},'deviations':[]}
  self.assertEqual(C.evaluate(item,ev,'abcdef1234567')['status'],'PASS')
  self.assertEqual(C.evaluate(item,ev,'abcdef1234568')['status'],'FAIL')
  ev['criteria'][0]['verified']=False
  self.assertEqual(C.evaluate(item,ev,'abcdef1234567')['status'],'FAIL')
 def test_blocker_waiver(self):
  ev={'criteria':[],'audit':{'verified_sha':'abcdef1234567'},'deviations':[{'severity':'blocker','status':'open'}]}
  self.assertEqual(C.evaluate({},ev,'abcdef1234567')['status'],'FAIL')
  ev['deviations'][0]={'severity':'blocker','status':'waived_by_owner','waive_reason':'accepted'}
  self.assertEqual(C.evaluate({},ev,'abcdef1234567')['status'],'PASS')
 def test_receipt_deterministic(self):
  x={'criteria':[],'audit':{'verified_sha':'abcdef1234567'}}
  self.assertEqual(C.evaluate({},x,'abcdef1234567'),C.evaluate({},x,'abcdef1234567'))
 def test_cli_outputs_and_exit(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'e.json'; p.write_text(json.dumps({'criteria':[],'audit':{'verified_sha':'abcdef1234567'}}))
   cmd=[sys.executable,str(ROOT/'skills/orca-dispatch/scripts/check_close.py'),'--evidence-json',str(p),'--current-sha','abcdef1234567']
   self.assertEqual(subprocess.run(cmd+['--json'],capture_output=True).returncode,0)
   self.assertEqual(subprocess.run(cmd+['--current-sha','abcdef1234568'],capture_output=True).returncode,2)
   self.assertIn(b'## check-close',subprocess.run(cmd,capture_output=True).stdout)

class HookTests(unittest.TestCase):
 def setup_registry(self,td):
  H.registry_path=lambda:Path(td)/'bindings.json'
  H.save_registry({'c':{'role':'task-line','item_number':12,'bot_name':'WorkerBot','goal_summary':'goal','pending_criteria':['a']}})
 def test_unmanaged_and_invocation(self):
  with tempfile.TemporaryDirectory() as td:
   self.setup_registry(td)
   self.assertEqual(H.guard({'conversationId':'other','hookEventName':'Stop'},{}),{})
   self.assertIn('injectSteps',H.guard({'conversationId':'c','hookEventName':'PreInvocation','invocationNum':0},{}))
   self.assertEqual(H.guard({'conversationId':'c','hookEventName':'PreInvocation','invocationNum':2},{}),{})
 def test_pretool_guards(self):
  with tempfile.TemporaryDirectory() as td:
   self.setup_registry(td)
   for cmd in ('orca bot item done 12','orca bot item set 12 --title x','orca orchestration send --to bot:WorkerBot --item 12','write MEMORY.md'):
    self.assertEqual(H.guard({'conversationId':'c','hookEventName':'PreToolUse','toolInput':{'command':cmd}}, {})['decision'],'deny')
 def test_stop_one_shot_and_unfinished_allow(self):
  with tempfile.TemporaryDirectory() as td:
   self.setup_registry(td)
   self.assertEqual(H.guard({'conversationId':'c','hookEventName':'Stop','continuationActive':True},{}),{})
   self.assertEqual(H.guard({'conversationId':'c','hookEventName':'Stop'},{}),{})
   reg=H.read_registry(); reg['c']['sync_pending']=True; H.save_registry(reg)
   self.assertEqual(H.guard({'conversationId':'c','hookEventName':'Stop'}, {})['decision'],'continue')
   self.assertEqual(H.guard({'conversationId':'c','hookEventName':'Stop'},{}),{})
 def test_liveness_only_valid_identity(self):
  with tempfile.TemporaryDirectory() as td:
   self.setup_registry(td); live=Path(td)/'live'; import os
   os.environ['ORCA_DISPATCH_LIVENESS']=str(live)
   H.guard({'conversationId':'c','hookEventName':'Stop'},{}); self.assertTrue(live.exists())
   live.unlink(); H.guard({'conversationId':'','hookEventName':'Stop'},{}); self.assertFalse(live.exists())
 def test_bind_unbind(self):
  with tempfile.TemporaryDirectory() as td:
   H.registry_path=lambda:Path(td)/'bindings.json'
   H.save_registry({'x':{'role':'task-line'}}); H.read_registry().pop('x'); H.save_registry({})
   self.assertEqual(H.read_registry(),{})

if __name__=='__main__': unittest.main()
