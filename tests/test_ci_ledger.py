import json,tempfile,unittest
from pathlib import Path
from runner.ci_ledger import Ledger
from runner.local_ci import Session,REPO,WORKFLOW,TITLE
class LedgerTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.path=Path(t.name)/'requests.sqlite'
        self.calls=[];self.rows=[]
    def gh(self,*a):
        self.calls.append(a)
        if a[0]=='api':return json.dumps({'workflow_runs':self.rows})
        return ''
    def session(self,workflow=WORKFLOW):
        return Session(True,self.gh,workflow=workflow,ledger=Ledger(self.path))
    def complete(self,r,workflow=WORKFLOW):
        self.rows.append({'display_title':TITLE+r['requestId'],'event':'workflow_dispatch','head_branch':'main','head_repository':{'full_name':REPO},'path':'.github/workflows/'+workflow,'id':123,'status':'completed','conclusion':'success'})
    def test_restart_blocks_duplicate(self):
        r=self.session().dispatch()
        s=self.session()
        self.assertEqual(s.status()['request'],r)
        with self.assertRaises(ValueError):s.dispatch()
        self.assertEqual(len(self.calls),1)
    def test_unknown_submission_persisted_before_command(self):
        def uncertain(*a):
            self.assertEqual(Ledger(self.path).latest(WORKFLOW)['state'],'SUBMIT_UNKNOWN')
            raise RuntimeError('timeout')
        r=Session(True,uncertain,ledger=Ledger(self.path)).dispatch()
        self.assertEqual(r['state'],'SUBMIT_UNKNOWN')
        with self.assertRaises(ValueError):self.session().dispatch()
    def test_mode_switch_blocked(self):
        self.session().dispatch()
        s=self.session('full-public.yml')
        self.assertFalse(s.status()['dispatchEnabled'])
        self.assertEqual(s.status()['activeWorkflow'],WORKFLOW)
        with self.assertRaises(ValueError):s.dispatch()
    def test_completion_and_history(self):
        r=self.session().dispatch();self.complete(r)
        s=self.session();self.assertEqual(s.refresh()['state'],'COMPLETED')
        self.assertEqual(self.session().status()['request']['runId'],123)
        second=self.session('full-public.yml').dispatch()
        history=self.session().status()['history']
        self.assertEqual([x['requestId'] for x in history],[second['requestId'],r['requestId']])
    def test_atomic_reservation(self):
        a=Ledger(self.path);b=Ledger(self.path)
        a.reserve(WORKFLOW,'a'*32)
        with self.assertRaises(ValueError):b.reserve('full-public.yml','b'*32)
    def test_stale_update_no_regression(self):
        a=Ledger(self.path);old=a.reserve(WORKFLOW,'a'*32)
        terminal=dict(old,state='COMPLETED',runId=123,conclusion='success')
        a.update(WORKFLOW,old,terminal)
        self.assertEqual(a.update(WORKFLOW,old,dict(old,state='SUBMITTED')),terminal)
