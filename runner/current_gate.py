"""Scoped current-V4 conclusions; no product or treatment acceptance."""
import json,os,re
from pathlib import Path
GROUPS=('journal','injection','revoke')
STATES=('success','failure','cancelled','skipped','missing')
def summarize(needs,source):
    if not isinstance(source,str) or not re.fullmatch(r'[a-f0-9]{40}',source):raise ValueError('Exact source required')
    if set(needs)!=set(GROUPS):raise ValueError('Unexpected current suite inventory')
    states={k:needs[k]['result'] for k in GROUPS}
    if any(v not in STATES for v in states.values()):raise ValueError('Invalid suite state')
    return {'scope':'CURRENT_V4_SCOPED_CI_CONCLUSIONS','sourceCommit':source,'status':'PASS' if all(v=='success' for v in states.values()) else 'NOT_PASS','stageAcceptance':'NOT_ACCEPTED','productAcceptance':'NOT_RUN','V3Android':'BLOCKED','M06NumericalEngine':'NOT_VERIFIED','TC_CALC':'NOT_RUN','finalWorkIsolation':'PARTIAL','jobs':states,'unexpectedJobs':[],'note':'Three existing independent Android API36 suites only; inspect their separate evidence archives.'}
def main():
    r=summarize(json.loads(os.environ['NEEDS']),os.environ['V4_PIN'])
    r.update(labCommit=os.environ['GITHUB_SHA'],runId=int(os.environ['GITHUB_RUN_ID']))
    out=Path(os.environ['RUNNER_TEMP'])/'lab-current-v4';out.mkdir()
    (out/'conclusions.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
    return 0 if r['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
