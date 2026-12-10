"""Real loopback HTTP + SQLite lifecycle; GitHub is a deterministic synthetic stub."""
import hashlib,http.client,io,json,tempfile,threading,unittest,zipfile
from contextlib import contextmanager
from pathlib import Path
from http.server import ThreadingHTTPServer
from runner.local_ci import Session,handler,REPO,TITLE
from runner.ci_ledger import Ledger
from runner.ci_backup import backup
from runner.full_public_gate import GROUPS,summarize

WORKFLOW='full-public.yml'
class FakeGitHub:
    def __init__(self):
        self.calls=[];self.req=None;self.done=False
        self.commit='a'*40
        r=summarize({k:{'result':'success'} for k in GROUPS})
        r.update(runId=321,labCommit=self.commit)
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr('conclusions.json',json.dumps(r))
        self.data=b.getvalue()
        self.artifact={'id':654,'name':'lab-full-public-conclusions','digest':'sha256:'+hashlib.sha256(self.data).hexdigest(),'size_in_bytes':len(self.data),'expired':False}
    def run(self,*args):
        self.calls.append(args)
        if args[0]=='workflow':
            assert args[:7]==('workflow','run',WORKFLOW,'--repo',REPO,'--ref','main')
            self.req=args[-1].removeprefix('request_id=')
            return ''
        x={'display_title':TITLE+self.req,'event':'workflow_dispatch','head_branch':'main','head_repository':{'full_name':REPO},'path':'.github/workflows/'+WORKFLOW,'id':321,'status':'completed' if self.done else 'in_progress','conclusion':'success' if self.done else None,'head_sha':self.commit}
        p=args[-1]
        if '/runs?' in p:return json.dumps({'workflow_runs':[x]})
        if '/artifacts?' in p:return json.dumps({'total_count':1,'artifacts':[self.artifact]})
        if '/artifacts/654' in p:return json.dumps(dict(self.artifact,workflow_run={'id':321,'head_sha':self.commit}))
        if p.endswith('/runs/321'):return json.dumps(x)
        raise AssertionError(p)
    def download(self,*args):
        self.calls.append(args);assert args[-1].endswith('/artifacts/654/zip')
        return self.data

class Lifecycle(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.path=Path(t.name)/'ci.sqlite3'
        self.fake=FakeGitHub()
    def session(self,path=None,enabled=True):
        return Session(enabled,self.fake.run,self.fake.download,WORKFLOW,Ledger(path or self.path))
    @contextmanager
    def server(self,session):
        s=ThreadingHTTPServer(('127.0.0.1',0),None)
        origin='http://127.0.0.1:'+str(s.server_port)
        s.RequestHandlerClass=handler(session,b'<html>LAB</html>',origin)
        thread=threading.Thread(target=s.serve_forever,daemon=True);thread.start()
        def request(path,body=None,headers=None):
            c=http.client.HTTPConnection('127.0.0.1',s.server_port,timeout=5)
            try:
                h={'Origin':origin,'X-Lab-CSRF':session.token,'Content-Type':'application/json'}
                h.update(headers or {})
                c.request('GET' if body is None else 'POST',path,None if body is None else json.dumps(body),h)
                response=c.getresponse()
                data=response.read()
                return response.status,json.loads(data) if response.getheader('Content-Type')=='application/json' else data
            finally:c.close()
        try:yield request
        finally:s.shutdown();s.server_close();thread.join(timeout=5)
    def test_complete_restart_history_and_snapshot(self):
        with self.server(self.session()) as api:
            self.assertEqual(api('/')[0],200)
            self.assertTrue(api('/api/ci/status')[1]['dispatchEnabled'])
            code,r=api('/api/ci/dispatch',{});self.assertEqual(code,200)
            ident=r['request']['requestId']
            self.assertEqual(api('/api/ci/dispatch',{})[0],409)
            self.assertEqual(api('/api/ci/refresh',{})[1]['request']['state'],'IN_PROGRESS')
            self.assertEqual(api('/api/ci/report',{})[0],409)
        self.fake.done=True
        with self.server(self.session()) as api:
            self.assertEqual(api('/api/ci/status')[1]['request']['requestId'],ident)
            self.assertEqual(api('/api/ci/dispatch',{})[0],409)
            self.assertEqual(api('/api/ci/refresh',{})[1]['request']['state'],'COMPLETED')
            code,r=api('/api/ci/report',{});self.assertEqual(code,200)
            self.assertEqual(r['verifiedReport']['provenance'],'GITHUB_API_ARCHIVE_DIGEST_VERIFIED')
            self.assertEqual(r['verifiedReport']['report']['finalWorkIsolation'],'PARTIAL')
            self.assertTrue(api('/api/ci/status')[1]['history'][0]['hasReport'])
        calls=len(self.fake.calls)
        with self.server(self.session()) as api:
            self.assertEqual(api('/api/ci/history-report',{'requestId':ident})[1]['verifiedReport']['report']['runId'],321)
            self.assertEqual(api('/api/ci/report',{})[1]['verifiedReport']['provenance'],'LOCAL_ARCHIVE_DIGEST_RECHECKED')
        self.assertEqual(len(self.fake.calls),calls)
        dst=self.path.with_name('snapshot.sqlite3');backup(self.path,dst)
        with self.server(self.session(dst)) as api:
            self.assertFalse(api('/api/ci/status')[1]['dispatchEnabled'])
            self.assertTrue(api('/api/ci/status')[1]['snapshot'])
            self.assertEqual(api('/api/ci/dispatch',{})[0],409)
            self.assertEqual(api('/api/ci/history-report',{'requestId':ident})[0],200)
        self.assertEqual(len(self.fake.calls),calls)
    def test_http_refusals_no_dispatch(self):
        with self.server(self.session()) as api:
            self.assertEqual(api('/api/ci/status',headers={'Host':'evil.invalid'})[0],403)
            for headers in ({'Origin':'https://evil.invalid'},{'X-Lab-CSRF':'wrong'},{'Host':'evil.invalid'}):
                self.assertEqual(api('/api/ci/dispatch',{},headers)[0],403)
            self.assertEqual(api('/api/ci/dispatch',{'workflow':'other.yml'})[0],409)
            self.assertEqual(api('/api/ci/history-report',{'requestId':'../db'})[0],409)
            self.assertEqual(api('/api/ci/dispatch',{},headers={'Content-Type':'text/plain'})[0],409)
            self.assertEqual(api('/api/ci/unknown',{})[0],404)
        self.assertEqual(self.fake.calls,[])
    def test_read_only_refuses_dispatch(self):
        with self.server(self.session(enabled=False)) as api:
            self.assertFalse(api('/api/ci/status')[1]['dispatchEnabled'])
            self.assertEqual(api('/api/ci/dispatch',{})[0],409)
        self.assertEqual(self.fake.calls,[])
