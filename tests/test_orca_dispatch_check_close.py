import importlib.util,json,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('check_close',ROOT/'skills/orca-dispatch/scripts/check_close.py'); C=importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
SHA='a'*40; OTHER='b'*40
class CloseGateTests(unittest.TestCase):
 def base(self): return {'number':19,'description':'- [x] required behavior\n- [ ] second check'}, {'criteria':[{'text':'required behavior','verified':True,'evidence':'test output'}], 'audit':{'verified_sha':SHA},'deviations':[]}
 def test_empty_and_missing_criteria_fail(self):
  item,e=self.base(); e['criteria']=[]; self.assertEqual(C.evaluate(item,e,SHA)['status'],'FAIL')
  del e['criteria']; item['description']=''; self.assertEqual(C.evaluate(item,e,SHA)['status'],'FAIL')
 def test_per_criterion_evidence_and_unchecked_checklist(self):
  item,e=self.base(); e['criteria'].append({'text':'no proof','verified':True,'evidence':''})
  out=C.evaluate(item,e,SHA); self.assertTrue(any('evidence' in x for x in out['failures']))
  del e['criteria']; out=C.evaluate(item,e,SHA); self.assertTrue(any('not verified' in x for x in out['failures']))
 def test_orca_envelope_and_item_identity(self):
  payload={'result':{'item':{'number':19,'title':'Goal','chat':{'id':'chat'},'description':'- [x] done\n- [ ] pending'}}}
  self.assertEqual(C.unwrap_item(payload)['number'],19); self.assertEqual(len(C.parse_checklist(C.unwrap_item(payload)['description'])),2)
  e={'criteria':[{'text':'done','verified':True,'evidence':['audit','test']}],'audit':{'verified_sha':SHA}}
  self.assertEqual(C.evaluate(payload,e,SHA)['item_number'],19)
 def test_full_sha_mismatch_and_short_reject(self):
  item,e=self.base(); self.assertEqual(C.evaluate(item,e,OTHER)['status'],'FAIL')
  with self.assertRaises(ValueError): C.normalize_sha('abcdef1')
 def test_repo_prefix_resolves_to_canonical_commit(self):
  with tempfile.TemporaryDirectory() as d:
   subprocess.run(['git','init','-q',d],check=True); subprocess.run(['git','-C',d,'-c','user.name=Worker','-c','user.email=worker@example.invalid','commit','--allow-empty','-m','base'],capture_output=True,check=True)
   full=subprocess.run(['git','-C',d,'rev-parse','HEAD'],text=True,capture_output=True,check=True).stdout.strip(); self.assertEqual(C.normalize_sha(full[:8],d),full)
 def test_blocker_open_waived_reason_and_unknown(self):
  item,e=self.base(); e['deviations']=[{'severity':'blocker','status':'open'}]; self.assertEqual(C.evaluate(item,e,SHA)['status'],'FAIL')
  e['deviations']=[{'severity':'blocker','status':'waived_by_owner'}]; self.assertEqual(C.evaluate(item,e,SHA)['status'],'FAIL')
  e['deviations'][0]['rationale']='accepted'; self.assertEqual(C.evaluate(item,e,SHA)['status'],'PASS')
  e['deviations']=[{'severity':'blocker','status':'unknown'}]; self.assertEqual(C.evaluate(item,e,SHA)['status'],'FAIL')
 def test_receipt_digest_binds_item_and_evidence(self):
  item,e=self.base(); a=C.evaluate(item,e,SHA); item['number']=20; b=C.evaluate(item,e,SHA); self.assertNotEqual(a['receipt_sha256'],b['receipt_sha256'])
  item,e=self.base(); e['criteria'][0]['evidence']='different'; self.assertNotEqual(a['receipt_sha256'],C.evaluate(item,e,SHA)['receipt_sha256'])
 def test_cli_unknown_canonical_verified_sha_is_gate_failure_with_repo_dir(self):
  with tempfile.TemporaryDirectory() as d:
   repo=Path(d)/'repo'; repo.mkdir(); subprocess.run(['git','init','-q',str(repo)],check=True); subprocess.run(['git','-C',str(repo),'-c','user.name=Worker','-c','user.email=worker@example.invalid','commit','--allow-empty','-m','base'],check=True,capture_output=True)
   current=subprocess.run(['git','-C',str(repo),'rev-parse','HEAD'],check=True,capture_output=True,text=True).stdout.strip()
   evidence={'criteria':[{'text':'verified behavior','verified':True,'evidence':'test pass'}],'audit':{'verified_sha':'f'*40}}
   item={'number':19}; evidence_path=Path(d)/'evidence.json'; item_path=Path(d)/'item.json'; evidence_path.write_text(json.dumps(evidence)); item_path.write_text(json.dumps(item))
   command=[sys.executable,str(ROOT/'skills/orca-dispatch/scripts/check_close.py'),'--item-json',str(item_path),'--evidence-json',str(evidence_path),'--repo-dir',str(repo),'--current-sha',current,'--format','json']
   first=subprocess.run(command,check=False,capture_output=True,text=True); second=subprocess.run(command,check=False,capture_output=True,text=True)
   self.assertEqual(first.returncode,2,first.stderr+first.stdout)
   result=json.loads(first.stdout); self.assertEqual(result['status'],'FAIL'); self.assertIn('does not exactly match',result['failures'][0]); self.assertEqual(result['receipt_sha256'],json.loads(second.stdout)['receipt_sha256'])
 def test_cli_formats_exit_codes(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'input.json'; item,e=self.base(); f.write_text(json.dumps({'item':item,**e}))
   script=str(ROOT/'skills/orca-dispatch/scripts/check_close.py'); args=[sys.executable,script,'--item-json',str(f),'--current-sha',SHA]
   r=subprocess.run(args+['--format','json'],capture_output=True); self.assertEqual(r.returncode,0,r.stderr)
   r=subprocess.run(args+['--format','markdown'],capture_output=True); self.assertEqual(r.returncode,0); self.assertIn(b'## check-close: PASS',r.stdout)
   item['description']='- [ ] required behavior'; e['criteria']=[{'text':'required behavior','verified':False,'evidence':'test output'}]; f.write_text(json.dumps({'item':item,**e}))
   r=subprocess.run(args+['--format','markdown'],capture_output=True); self.assertEqual(r.returncode,2); self.assertIn(b'## check-close: FAIL',r.stdout)
if __name__=='__main__': unittest.main()
