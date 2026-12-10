import hashlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from runner.ci_ledger import Ledger
from runner.local_ci import Session,WORKFLOW
from runner.research_gate import SUITES,summarize
class SavedReports(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.path=Path(t.name)/'ci.sqlite3';self.ledger=Ledger(self.path)
        old=self.ledger.reserve(WORKFLOW,'a'*32)
        self.req=self.ledger.update(WORKFLOW,old,dict(old,state='COMPLETED',runId=123,conclusion='success'))
        self.commit='b'*40
        self.r=summarize({k:{'result':'success'} for k in SUITES})
        self.r.update(runId=123,labCommit=self.commit)
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr('conclusions.json',json.dumps(self.r))
        self.data=b.getvalue();self.digest='sha256:'+hashlib.sha256(self.data).hexdigest()
    def save(self,artifact=456):
        self.ledger.save_report(self.req,WORKFLOW,artifact,self.digest,self.commit,self.data)
    def test_restart_offline(self):
        self.save()
        s=Session(ledger=Ledger(self.path),run=lambda *a:self.fail('network forbidden'))
        self.assertEqual(s.report()['report'],self.r)
        self.assertEqual(s.report()['provenance'],'LOCAL_ARCHIVE_DIGEST_RECHECKED')
    def test_identical_save(self):
        self.save();self.save()
        self.assertEqual(self.ledger.saved_report(self.req,WORKFLOW)['artifactId'],456)
    def test_different_artifact_refused(self):
        self.save()
        with self.assertRaises(ValueError):self.save(789)
    def test_corruption_detected(self):
        self.save()
        with self.ledger.transaction() as c:c.execute("UPDATE reports SET archive=?",(b'changed',))
        with self.assertRaises(ValueError):self.ledger.saved_report(self.req,WORKFLOW)
    def test_wrong_request_refused(self):
        with self.assertRaises(ValueError):self.ledger.save_report(dict(self.req,requestId='c'*32),WORKFLOW,456,self.digest,self.commit,self.data)
    def test_missing_returns_none(self):
        self.assertIsNone(self.ledger.saved_report(self.req,WORKFLOW))
    def test_digest_refused_before_save(self):
        with self.assertRaises(ValueError):self.ledger.save_report(self.req,WORKFLOW,456,'sha256:'+'0'*64,self.commit,self.data)
        self.assertIsNone(self.ledger.saved_report(self.req,WORKFLOW))
