#!/usr/bin/env python3
"""Read-only, version-bound closure verification for an Orca Item."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

SHA_RE = re.compile(r'^[0-9a-f]{40}$')
CHECK_RE = re.compile(r'^\s*[-*]\s*\[([ xX])\]\s+(.+?)\s*$')
SCHEMA = 'mindthus.orca-dispatch.check-close.v1'


def load_json(path):
    text = sys.stdin.read() if path == '-' else Path(path).read_text(encoding='utf-8')
    value = json.loads(text)
    if not isinstance(value, dict): raise ValueError('JSON input must be an object')
    return value


def unwrap_item(payload):
    result = payload.get('result')
    if isinstance(result, dict) and isinstance(result.get('item'), dict): return result['item']
    if isinstance(payload.get('item'), dict): return payload['item']
    return payload


def parse_checklist(description):
    out=[]
    for line in str(description or '').splitlines():
        m=CHECK_RE.match(line)
        if m:
            out.append({'text':m.group(2), 'verified':m.group(1).lower()=='x', 'evidence': []})
    return out


def normalize_sha(value, repo_dir=None):
    if not isinstance(value,str) or not value: raise ValueError('SHA is missing')
    if re.fullmatch(r'[0-9a-fA-F]{40}',value): return value.lower()
    if repo_dir:
        p=subprocess.run(['git','rev-parse','--verify',f'{value}^{{commit}}'],cwd=repo_dir,capture_output=True,text=True)
        result=p.stdout.strip().lower()
        if p.returncode or not SHA_RE.fullmatch(result): raise ValueError(f'cannot resolve commit SHA: {value}')
        return result
    value=value.lower()
    if not SHA_RE.fullmatch(value): raise ValueError('SHA must be a canonical full 40-hex commit SHA without --repo-dir')
    return value


def criterion_evidence_ok(value):
    if isinstance(value,str): return bool(value.strip())
    if isinstance(value,list): return bool(value) and all(isinstance(x,str) and x.strip() for x in value)
    return False


def evaluate(item_payload, evidence, current_sha, item_number=None):
    item=unwrap_item(item_payload)
    if not isinstance(evidence,dict): raise ValueError('evidence JSON must be an object')
    number=item_number if item_number is not None else item.get('item_number',item.get('number'))
    if isinstance(number,str) and number.isdigit(): number=int(number)
    if not isinstance(number,int) or isinstance(number,bool) or number <= 0: raise ValueError('item_number must be a positive integer')
    required=item.get('criteria')
    if required is None: required=parse_checklist(item.get('description',''))
    supplied=evidence.get('criteria')
    if supplied is None: supplied=[]
    if not isinstance(required,list) or not isinstance(supplied,list): raise ValueError('criteria must be a list')
    failures=[]; normalized=[]
    if not required and not supplied: failures.append('Acceptance criteria checklist is missing or empty')
    def criterion(value,idx):
        if isinstance(value,str): value={'text':value}
        if not isinstance(value,dict): raise ValueError(f'criterion {idx} must be an object or string')
        text=str(value.get('text',value.get('id',f'criterion-{idx}'))).strip()
        return value,text
    def criterion_key(value,text):
        ident=value.get('id') if isinstance(value,dict) else None
        return ('id',str(ident)) if ident else ('text',' '.join(text.split()).casefold())
    supplied_by_key={}
    for idx,c in enumerate(supplied,1):
        c,text=criterion(c,idx); supplied_by_key[criterion_key(c,text)]=(c,text)
    for idx,c in enumerate(required,1):
        c,text=criterion(c,idx); key=criterion_key(c,text)
        if key not in supplied_by_key: failures.append(f'Required Item criterion missing from evidence: {text}')
    for idx,c in enumerate(supplied,1):
        c,text=criterion(c,idx)
        verified=c.get('verified') is True or c.get('status') in ('verified','passed')
        proof=c.get('evidence')
        normalized.append({'text':text,'verified':verified,'evidence':proof})
        if not verified: failures.append(f'Acceptance criterion not verified: {text}')
        if not criterion_evidence_ok(proof): failures.append(f'Acceptance criterion lacks non-empty evidence: {text}')
    audit=evidence.get('audit',{})
    if not isinstance(audit,dict): raise ValueError('audit must be an object')
    verified_raw=audit.get('verified_sha')
    verified=None
    if verified_raw:
        try: verified=normalize_sha(verified_raw)
        except ValueError: failures.append('verified_sha must be a pinned canonical 40-hex commit SHA')
    if not current_sha: failures.append('current_sha is missing')
    if not verified: failures.append('verified_sha is missing')
    if current_sha and verified and current_sha != verified: failures.append('current_sha does not exactly match verified_sha')
    deviations=evidence.get('deviations',[])
    if not isinstance(deviations,list): raise ValueError('deviations must be a list')
    opened=[]; waived=[]
    for d in deviations:
        if not isinstance(d,dict): raise ValueError('each deviation must be an object')
        if d.get('severity')!='blocker': continue
        status=d.get('status')
        if status=='open': opened.append(d)
        elif status=='closed': pass
        elif status=='waived_by_owner':
            if not str(d.get('waive_reason',d.get('rationale',''))).strip(): failures.append('Blocker waiver is missing waive_reason/rationale')
            else: waived.append(d)
        else: failures.append(f'Blocker deviation has invalid status: {status!r}')
    if opened: failures.append(f'{len(opened)} open blocker deviation(s)')
    payload={'schema_version':SCHEMA,'item_number':number,'current_sha':current_sha,'verified_sha':verified,'criteria':normalized,'open_blockers':opened,'waived_blockers':waived,'failures':failures,'status':'FAIL' if failures else 'PASS'}
    payload['receipt_sha256']=hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    return payload


def markdown(r):
    lines=[f"## check-close: {r['status']}",'',f"- Item: {r['item_number']}",f"- Current SHA: `{r['current_sha']}`",f"- Verified SHA: `{r['verified_sha']}`",f"- Criteria: {sum(c['verified'] and criterion_evidence_ok(c['evidence']) for c in r['criteria'])}/{len(r['criteria'])} verified with evidence",f"- Open blockers: {len(r['open_blockers'])}",f"- Waived blockers: {len(r['waived_blockers'])}",f"- Receipt SHA-256: `{r['receipt_sha256']}`"]
    lines += [f"- {'PASS' if c['verified'] and criterion_evidence_ok(c['evidence']) else 'FAIL'}: {c['text']} — evidence: {c['evidence']}" for c in r['criteria']]
    lines += [f'- FAIL: {f}' for f in r['failures']]
    return '\n'.join(lines)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--item-json'); p.add_argument('--evidence-json'); p.add_argument('--item',type=int); p.add_argument('--item-number',type=int); p.add_argument('--current-sha'); p.add_argument('--repo-dir'); p.add_argument('--json',action='store_true'); p.add_argument('--format',choices=('json','markdown'))
    a=p.parse_args(argv)
    try:
        item_payload=load_json(a.item_json) if a.item_json else {}
        if a.item is not None and not a.item_json:
            item_payload=json.loads(subprocess.run(['orca','bot','item','show',str(a.item),'--json'],capture_output=True,text=True,check=True).stdout)
        item=unwrap_item(item_payload)
        if a.item is not None and a.item_number is not None and a.item != a.item_number: raise ValueError('--item and --item-number disagree')
        n=a.item_number if a.item_number is not None else a.item
        evidence=load_json(a.evidence_json) if a.evidence_json else item_payload if 'criteria' in item_payload or 'audit' in item_payload else item
        cur=normalize_sha(a.current_sha, a.repo_dir) if a.current_sha else normalize_sha('HEAD',a.repo_dir) if a.repo_dir else None
        verified=evidence.get('audit',{}).get('verified_sha') if isinstance(evidence.get('audit',{}),dict) else None
        result=evaluate(item_payload,evidence,cur,n)
    except (OSError,ValueError,json.JSONDecodeError,subprocess.SubprocessError,TypeError) as exc:
        print(f'check-close: {exc}',file=sys.stderr); return 1
    fmt=a.format or ('json' if a.json else 'markdown')
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2) if fmt=='json' else markdown(result))
    return 0 if result['status']=='PASS' else 2
if __name__=='__main__': raise SystemExit(main())
