"""Aggregate public research CI conclusions without claiming product acceptance."""
import json,os
from pathlib import Path
from .core import TARGETS
from .__main__ import write

SUITES=('v3-admission','v3-sdk-contract','v3-launch-fixture','research-numeric','research-numeric-android','research-m06','research-m06-android')
def summarize(needs):
    if not isinstance(needs,dict):raise ValueError('Expected workflow needs object')
    states={}
    for key in SUITES:
        row=needs.get(key)
        states[key]=row.get('result','missing') if isinstance(row,dict) else 'missing'
    ok=set(needs)==set(SUITES) and all(x=='success' for x in states.values())
    return {'scope':'FRESH_PUBLIC_RESEARCH_CI_CONCLUSIONS','status':'PASS' if ok else 'NOT_PASS','stageAcceptance':'NOT_ACCEPTED','productAcceptance':'NOT_RUN','V3Android':'BLOCKED','M06NumericalEngine':'NOT_VERIFIED','TC_CALC':'NOT_RUN','sourceCommit':TARGETS['V4'],'jobs':states,'unexpectedJobs':sorted(set(needs)-set(SUITES)),'note':'Workflow conclusions only; actual V3 execution, numerical M06 engine and authenticated archive audit are separate.'}
def main():
    r=summarize(json.loads(os.environ['NEEDS']))
    r['labCommit']=os.environ['GITHUB_SHA'];r['runId']=int(os.environ['GITHUB_RUN_ID'])
    out=Path(os.environ['RUNNER_TEMP'])/'lab-full-research';out.mkdir(exist_ok=False)
    write(out/'conclusions.json',r)
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f:
        f.write('## Public research CI conclusions\n\n| Suite | Result |\n| --- | --- |\n')
        for key,value in r['jobs'].items():f.write('| '+key+' | '+value+' |\n')
        f.write('\nV3 Android: BLOCKED. M06 numerical engine: NOT_VERIFIED. Not product acceptance.\n')
    return 0 if r['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
