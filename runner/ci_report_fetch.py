"""Retrieve only the correlated public research conclusion archive. No arbitrary URL or file writes."""
import hashlib,io,json,re,subprocess,zipfile
from .research_gate import SUITES,summarize
from .full_public_gate import GROUPS,summarize as summarize_full
from .current_gate import GROUPS as CURRENT_GROUPS,summarize as summarize_current
CURRENT='current-v4.yml'
NAME='lab-full-research-conclusions'
WORKFLOWS={'full-research.yml':(NAME,SUITES,summarize),'full-public.yml':('lab-full-public-conclusions',GROUPS,summarize_full),CURRENT:('lab-current-v4-conclusions',CURRENT_GROUPS,summarize_current)}
def binary_gh(*args):
    p=subprocess.run(['gh',*args],capture_output=True,timeout=60,check=False)
    if p.returncode:raise RuntimeError('GitHub archive request failed')
    return p.stdout
def need(ok,msg):
    if not ok:raise ValueError(msg)
def strict_json(raw):
    def pairs(items):
        result={}
        for k,v in items:
            need(k not in result,'Duplicate JSON key')
            result[k]=v
        return result
    def constant(x):raise ValueError('Nonfinite JSON value')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=constant)
def verify_archive(data,digest,run,workflow='full-research.yml'):
    need(workflow in WORKFLOWS,'Unapproved workflow')
    _,groups,gate=WORKFLOWS[workflow]
    need(isinstance(data,bytes) and 0<len(data)<=131072 and re.fullmatch(r'sha256:[0-9a-f]{64}',digest or '') is not None,'Invalid archive identity')
    need('sha256:'+hashlib.sha256(data).hexdigest()==digest,'Archive digest mismatch')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        members=z.infolist()
        need(len(members)==1 and members[0].filename=='conclusions.json' and 0<members[0].file_size<=32768,'Unexpected archive inventory')
        r=strict_json(z.read(members[0]))
    need(isinstance(r,dict) and isinstance(r.get('jobs'),dict),'Invalid conclusion object')
    need(set(r['jobs'])==set(groups) and all(v in ('success','failure','cancelled','skipped','missing') for v in r['jobs'].values()),'Invalid conclusion jobs')
    inputs={k:{'result':v} for k,v in r['jobs'].items()}
    expected=gate(inputs,run.get('sourceCommit')) if workflow==CURRENT else gate(inputs)
    need(all(r.get(k)==v for k,v in expected.items()),'Scope or status mismatch')
    need(type(r.get('runId')) is int and r['runId']==run['id'] and r.get('labCommit')==run['head_sha'] and re.fullmatch(r'[0-9a-f]{40}',run['head_sha']) is not None,'Run identity mismatch')
    need((r['status']=='PASS' and run['conclusion']=='success') or (r['status']=='NOT_PASS' and run['conclusion']=='failure'),'Run conclusion mismatch')
    return r
def retrieve(request,repo,workflow,title,run,download=binary_gh,save=None):
    need(request and request['state']=='COMPLETED' and type(request['runId']) is int and request['runId']>0,'Completed correlated run required')
    need(workflow in WORKFLOWS,'Unapproved workflow')
    name,_,_=WORKFLOWS[workflow]
    ident=request['runId']
    x=strict_json(run('api',f'repos/{repo}/actions/runs/{ident}'))
    need(x['id']==ident and x['display_title']==title+request['requestId'] and x['event']=='workflow_dispatch' and x['head_branch']=='main' and x['head_repository']['full_name']==repo and x['path']=='.github/workflows/'+workflow and x['status']=='completed' and x['conclusion']==request['conclusion'],'Unexpected run metadata')
    page=strict_json(run('api',f'repos/{repo}/actions/runs/{ident}/artifacts?per_page=100'))
    need(type(page['total_count']) is int and page['total_count']==len(page['artifacts'])<=100,'Incomplete artifact listing')
    rows=[a for a in page['artifacts'] if a.get('name')==name]
    need(len(rows)==1,'Expected one conclusion archive')
    a=rows[0]
    need(a.get('expired') is False and type(a['id']) is int and a['id']>0 and type(a['size_in_bytes']) is int and 0<a['size_in_bytes']<=131072,'Invalid artifact metadata')
    meta=strict_json(run('api',f'repos/{repo}/actions/artifacts/{a["id"]}'))
    need(all(meta.get(k)==a.get(k) for k in ('id','name','digest','size_in_bytes','expired')) and meta['workflow_run']['id']==ident and meta['workflow_run']['head_sha']==x['head_sha'],'Artifact run mismatch')
    data=download('api',f'repos/{repo}/actions/artifacts/{a["id"]}/zip')
    r=verify_archive(data,a['digest'],dict(x,sourceCommit=request.get('sourceCommit')),workflow)
    if save is not None:save(request,workflow,a['id'],a['digest'],x['head_sha'],data)
    return {'provenance':'GITHUB_API_ARCHIVE_DIGEST_VERIFIED','artifactId':a['id'],'archiveDigest':a['digest'],'report':r}
