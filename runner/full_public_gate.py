"""Unified public LAB workflow conclusions; never a product or clinical acceptance result."""
import json,os
from pathlib import Path
from .core import TARGETS
from .__main__ import write

GROUPS=('baseline-v4','public-research','synthetic-user-isolation')
STATES=('success','failure','cancelled','skipped','missing')
def summarize(needs):
    if not isinstance(needs,dict):raise ValueError('Expected needs object')
    states={}
    for key in GROUPS:
        row=needs.get(key)
        val=row.get('result','missing') if isinstance(row,dict) else 'missing'
        if val not in STATES:raise ValueError('Unknown workflow result')
        states[key]=val
    passed=set(needs)==set(GROUPS) and all(v=='success' for v in states.values())
    return {'scope':'FRESH_FULL_PUBLIC_LAB_CI_CONCLUSIONS','status':'PASS' if passed else 'NOT_PASS','stageAcceptance':'NOT_ACCEPTED','productAcceptance':'NOT_RUN','V3Android':'BLOCKED','M06NumericalEngine':'NOT_VERIFIED','TC_CALC':'NOT_RUN','finalWorkIsolation':'PARTIAL','sourceCommit':TARGETS['V4'],'jobs':states,'unexpectedJobs':sorted(set(needs)-set(GROUPS)),'note':'Public workflow conclusions only. Actual V3, final WORK and authenticated per-suite evidence audit remain separate.'}
def main():
    report=summarize(json.loads(os.environ['NEEDS']))
    report.update(labCommit=os.environ['GITHUB_SHA'],runId=int(os.environ['GITHUB_RUN_ID']))
    out=Path(os.environ['RUNNER_TEMP'])/'lab-full-public';out.mkdir(exist_ok=False)
    write(out/'conclusions.json',report)
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f:
        f.write('## Full public LAB conclusions\n\n| Group | CI result |\n|---|---|\n')
        for name,state in report['jobs'].items():f.write(f'| {name} | {state} |\n')
        f.write('\nV3 Android: BLOCKED. Final WORK: PARTIAL. M06 numerical engine: NOT_VERIFIED. Product acceptance: NOT_RUN.\n')
    return 0 if report['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
