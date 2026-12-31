#!/usr/bin/env python3
"""Read-only closure gates for an Orca dispatch Item."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys
from pathlib import Path


def load(path):
    if path == '-': return json.load(sys.stdin)
    return json.loads(Path(path).read_text(encoding='utf-8'))


def sha_from_repo(path):
    p = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=path, capture_output=True, text=True, check=True)
    return p.stdout.strip()


def evaluate(item, evidence, current_sha):
    item = item if isinstance(item, dict) else {}
    evidence = evidence if isinstance(evidence, dict) else {}
    criteria = evidence.get('criteria', item.get('criteria', []))
    if not isinstance(criteria, list): raise ValueError('criteria must be a list')
    failures, summary = [], []
    for i, criterion in enumerate(criteria):
        if isinstance(criterion, str): criterion = {'text': criterion, 'verified': False}
        if not isinstance(criterion, dict): raise ValueError('each criterion must be an object or string')
        label = str(criterion.get('text', criterion.get('id', f'criterion-{i+1}')))
        ok = criterion.get('verified', criterion.get('status') in ('verified', 'passed')) is True
        summary.append({'criterion': label, 'verified': ok})
        if not ok: failures.append(f'Acceptance criterion not verified: {label}')
    audit = evidence.get('audit', {})
    if not isinstance(audit, dict): raise ValueError('audit must be an object')
    verified = audit.get('verified_sha')
    if not current_sha: failures.append('current_sha is missing')
    if not verified: failures.append('verified_sha is missing')
    elif current_sha and not sha_match(current_sha, verified): failures.append('current_sha does not match verified_sha')
    deviations = evidence.get('deviations', [])
    if not isinstance(deviations, list): raise ValueError('deviations must be a list')
    open_blockers, waived = [], []
    for d in deviations:
        if not isinstance(d, dict): raise ValueError('each deviation must be an object')
        if d.get('severity') != 'blocker': continue
        if d.get('status') == 'open': open_blockers.append(d)
        elif d.get('status') == 'waived_by_owner':
            if not str(d.get('waive_reason', '')).strip():
                failures.append('Blocker waiver is missing waive_reason')
            else: waived.append(d)
    if open_blockers: failures.append(f'{len(open_blockers)} open blocker deviation(s)')
    payload = {'status': 'FAIL' if failures else 'PASS', 'item_number': item.get('item_number', item.get('number')), 'current_sha': current_sha, 'verified_sha': verified, 'criteria_summary': summary, 'open_blockers': open_blockers, 'waived_blockers': waived, 'failures': failures}
    payload['receipt_sha256'] = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()
    return payload


def sha_match(a, b):
    a, b = str(a).lower(), str(b).lower()
    return bool(re.fullmatch(r'[0-9a-f]{7,64}', a) and re.fullmatch(r'[0-9a-f]{7,64}', b) and (a.startswith(b) or b.startswith(a)))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--item-json'); p.add_argument('--evidence-json'); p.add_argument('--item', type=int); p.add_argument('--current-sha'); p.add_argument('--repo-dir'); p.add_argument('--json', action='store_true')
    a = p.parse_args(argv)
    try:
        item = load(a.item_json) if a.item_json else {}
        if a.item is not None and not a.item_json:
            item = json.loads(subprocess.run(['orca','bot','item','show',str(a.item),'--json'], capture_output=True,text=True,check=True).stdout)
        evidence = load(a.evidence_json) if a.evidence_json else item
        sha = a.current_sha or (sha_from_repo(a.repo_dir) if a.repo_dir else None)
        result = evaluate(item, evidence, sha)
    except (OSError, ValueError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
        print(f'check-close: {exc}', file=sys.stderr); return 1
    if a.json: print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        print(f"## check-close: {result['status']}\n\n- Item: {result['item_number']}\n- Current SHA: {result['current_sha']}\n- Verified SHA: {result['verified_sha']}\n- Criteria: {sum(x['verified'] for x in result['criteria_summary'])}/{len(result['criteria_summary'])} verified\n- Open blockers: {len(result['open_blockers'])}\n- Waived blockers: {len(result['waived_blockers'])}\n- Receipt SHA-256: `{result['receipt_sha256']}`")
        for failure in result['failures']: print(f'- FAIL: {failure}')
    return 0 if result['status'] == 'PASS' else 2

if __name__ == '__main__': raise SystemExit(main())
