"""Loopback-only UI launcher for one public, pinned-scope CI workflow.
Uses the operator's existing gh CLI authentication; never exposes credentials or accepts shell commands.
No Android device connection, private V3, or unattended dispatch.
"""
import argparse,hmac,json,secrets,subprocess,threading,re
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from .ci_report_fetch import retrieve, binary_gh, WORKFLOWS,CURRENT,strict_json
from .ci_ledger import Ledger,TERMINAL
from .core import VERSION,generate,check_series,parse_anchor
from .__main__ import load
REPO='bmv2002qq-star/Glucopapa-Test-Lab'
V4_REPO='bmv2002qq-star/Glucopapa-V4-lite'
WORKFLOW='full-research.yml'
TITLE='LAB request '
SCOPE='PUBLIC_RESEARCH_CI_LAUNCHER'
class NotSubmitted(RuntimeError):
    """Definite local process start failure; no request left this process."""

def gh(*args):
    try:p=subprocess.run(['gh',*args],capture_output=True,text=True,timeout=40,check=False)
    except OSError as exc:raise NotSubmitted('GitHub CLI could not start') from exc
    if p.returncode:raise RuntimeError('GitHub CLI request failed')
    return p.stdout
class Session:
    def __init__(self,enabled=False,run=gh,download=binary_gh,workflow=WORKFLOW,ledger=None):
        if workflow not in WORKFLOWS:raise ValueError('Unapproved workflow')
        self.workflow=workflow;self.ledger=ledger
        self.enabled=enabled;self.run=run;self.download=download;self.token=secrets.token_urlsafe(32);self.lock=threading.Lock();self.request=None
    def reload(self):
        if self.ledger:self.request=self.ledger.latest(self.workflow)
    def persist(self,old):
        if self.ledger:self.request=self.ledger.update(self.workflow,old,self.request)
    def status(self):
        with self.lock:
            self.reload()
            active=self.ledger.active_workflow() if self.ledger else None
            return {'scope':SCOPE,'dispatchEnabled':self.enabled and active in (None,self.workflow) and not (self.ledger and self.ledger.is_snapshot()),'snapshot':bool(self.ledger and self.ledger.is_snapshot()),'activeWorkflow':active,'history':self.ledger.history() if self.ledger else [],'workflow':self.workflow,'csrf':self.token,'request':dict(self.request) if self.request else None,'V3Android':'BLOCKED','productAcceptance':'NOT_RUN'}
    def dispatch(self):
        with self.lock:
            self.reload()
            if not self.enabled or (self.ledger and self.ledger.is_snapshot()):raise ValueError('Dispatch disabled')
            if self.request and self.request['state'] not in TERMINAL:raise ValueError('Existing request unresolved; refresh before any new launch')
            if self.run is gh:
                # Read-only checks before reservation: a missing executable, lost auth or inaccessible workflow cannot lock the ledger.
                try:
                    self.run('auth','status','--hostname','github.com')
                    self.run('workflow','view',self.workflow,'--repo',REPO,'--ref','main','--yaml')
                except Exception as exc:raise ValueError('GitHub CLI preflight failed; no dispatch attempted') from exc
            pin=None
            if self.workflow==CURRENT:
                try:pin=strict_json(self.run('api',f'repos/{V4_REPO}/commits/integration%2Fv4-lite'))['sha']
                except Exception as exc:raise ValueError('Latest V4 revision unavailable; no dispatch attempted') from exc
                if not isinstance(pin,str) or not re.fullmatch(r'[a-f0-9]{40}',pin):raise ValueError('Invalid latest revision')
            request_id=secrets.token_hex(16)
            self.request=self.ledger.reserve(self.workflow,request_id,pin) if self.ledger else {'requestId':request_id,'state':'SUBMIT_UNKNOWN','runId':None,'conclusion':None}
            if self.workflow==CURRENT:self.request['sourceCommit']=pin
            old=dict(self.request)
            try:
                self.run('workflow','run',self.workflow,'--repo',REPO,'--ref','main','-f','request_id='+request_id,*(['-f','target_sha='+pin] if pin else []))
                self.request['state']='SUBMITTED'
            except NotSubmitted:self.request['state']='NOT_SUBMITTED'
            except Exception:pass # Do not retry a potentially accepted dispatch.
            self.persist(old)
            return dict(self.request)
    def refresh(self):
        with self.lock:
            self.reload()
            if not self.request:return None
            if self.ledger and self.ledger.is_snapshot():return dict(self.request)
            if self.request['state'] in TERMINAL:return dict(self.request)
            path=f'repos/{REPO}/actions/workflows/{self.workflow}/runs?event=workflow_dispatch&branch=main&per_page=30'
            payload=json.loads(self.run('api',path))
            matches=[x for x in payload['workflow_runs'] if x.get('display_title')==TITLE+self.request['requestId'] and x.get('event')=='workflow_dispatch' and x.get('head_branch')=='main' and x.get('head_repository',{}).get('full_name')==REPO and x.get('path')=='.github/workflows/'+self.workflow]
            if len(matches)>1:raise ValueError('Ambiguous CI run')
            if not matches:return dict(self.request)
            x=matches[0];ident=x.get('id')
            if type(ident) is not int or ident<=0:raise ValueError('Invalid run ID')
            if self.request['runId'] not in (None,ident):raise ValueError('Run identity changed')
            state=x.get('status')
            if state not in ('queued','in_progress','completed','waiting','requested','pending'):raise ValueError('Unknown CI state')
            old=dict(self.request)
            self.request.update(runId=ident,state='COMPLETED' if state=='completed' else state.upper(),conclusion=x.get('conclusion') if state=='completed' else None)
            self.persist(old)
            return dict(self.request)
    def report(self):
        with self.lock:
            self.reload()
            if self.ledger and self.request and self.request['state']=='COMPLETED':
                cached=self.ledger.saved_report(self.request,self.workflow)
                if cached is not None:return cached
            if self.ledger and self.ledger.is_snapshot():raise ValueError('No saved report in snapshot')
            return retrieve(self.request,REPO,self.workflow,TITLE,self.run,self.download,save=self.ledger.save_report if self.ledger else None)
    def historical_report(self,request_id):
        if not self.ledger:raise ValueError('No local ledger')
        return self.ledger.report_by_id(request_id)
def offline(selected):
    # The shipped fixture corpus contains only S02. Never invent results for unimplemented scenarios.
    allowed={f'S{i:02}' for i in range(1,11)}
    if not isinstance(selected,list) or not 1<=len(selected)<=10 or any(not isinstance(x,str) or x not in allowed for x in selected) or len(set(selected))!=len(selected):raise ValueError('Invalid scenario selection')
    root=Path(__file__).resolve().parents[1]
    rows=[]
    for sid in sorted(selected):
        row={'id':sid,'selected':True,'fixtureStatus':'NOT_RUN','productStatus':'NOT_RUN','checks':[],'reason':'Нет отдельного офлайн-эталона; требуется Android CI.'}
        if sid=='S02':
            s=load(root/'scenarios/S02.json');ref=load(root/'reference/normal24.json');anchor='2026-01-01T00:00:00Z'
            fixture=generate(s,parse_anchor(anchor));checks=check_series(fixture,ref)
            row.update(fixtureStatus='PASS' if all(x['status']=='PASS' for x in checks) else 'FAIL',checks=checks,productStatus='BLOCKED',reason='Проверены только синтетические данные; Android не запускался.',seed=s['seed'],anchor=anchor)
        rows.append(row)
    return {'scope':'OFFLINE_FIXTURE_ONLY','productExecuted':False,'results':rows}

def handler(session,html,origin):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send(self,code,data,mime='application/json'):
            raw=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode()
            self.send_response(code);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(raw)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY')
            self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers();self.wfile.write(raw)
        def host_ok(self):return self.headers.get('Host')==origin.removeprefix('http://')
        def do_GET(self):
            if not self.host_ok():self.send(403,{'error':'Invalid host'});return
            if self.path=='/':self.send(200,html,'text/html; charset=utf-8')
            elif self.path=='/api/ci/status':self.send(200,session.status())
            elif self.path=='/api/status':self.send(200,{'scope':'OFFLINE_FIXTURE_ONLY','androidConnected':False,'labVersion':VERSION,'csrf':session.token})
            else:self.send(404,{'error':'Not found'})
        def do_POST(self):
            if not self.host_ok() or self.headers.get('Origin')!=origin or not hmac.compare_digest(self.headers.get('X-Lab-CSRF',''),session.token):
                self.send(403,{'error':'Request refused'});return
            if self.path not in ('/api/offline','/api/ci/dispatch','/api/ci/refresh','/api/ci/report','/api/ci/history-report'):self.send(404,{'error':'Not found'});return
            try:
                length=int(self.headers.get('Content-Length','-1'))
                if self.headers.get('Content-Type')!='application/json' or not 0<length<=128:raise ValueError('Invalid request')
                body=json.loads(self.rfile.read(length))
                if self.path=='/api/offline':
                    if not isinstance(body,dict) or set(body)!={'selected'}:raise ValueError('Invalid offline request')
                    self.send(200,offline(body['selected']));return
                if self.path=='/api/ci/history-report':
                    if not isinstance(body,dict) or set(body)!={'requestId'}:raise ValueError('Invalid historical request')
                    self.send(200,{'scope':SCOPE,'verifiedReport':session.historical_report(body['requestId'])});return
                if body!={}:raise ValueError('Invalid request')
                if self.path.endswith('/report'):
                    self.send(200,{'scope':SCOPE,'verifiedReport':session.report()});return
                result=session.dispatch() if self.path.endswith('/dispatch') else session.refresh()
                self.send(200,{'scope':SCOPE,'request':result})
            except ValueError:self.send(409,{'error':'Request refused or unresolved'})
            except Exception:self.send(502,{'error':'GitHub query failed; do not resubmit unresolved requests'})
    return Handler
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=8765);p.add_argument('--enable-dispatch',action='store_true');p.add_argument('--research-only',action='store_true');p.add_argument('--historical-baseline',action='store_true');p.add_argument('--state-db',type=Path,default=Path.home()/'.glucopapa-test-lab'/'ci.sqlite3');a=p.parse_args()
    if not 1024<=a.port<=65535:p.error('Port must be 1024–65535')
    origin=f'http://127.0.0.1:{a.port}';html=(Path(__file__).resolve().parents[1]/'app/index.html').read_bytes()
    server=ThreadingHTTPServer(('127.0.0.1',a.port),handler(Session(a.enable_dispatch,workflow=WORKFLOW if a.research_only else ('full-public.yml' if a.historical_baseline else CURRENT),ledger=Ledger(a.state_db)),html,origin))
    print(origin,'dispatch enabled' if a.enable_dispatch else 'read-only',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main()
