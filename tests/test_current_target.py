import hashlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from runner.local_ci import Session,REPO,V4_REPO,CURRENT
from runner.ci_ledger import Ledger
from runner.current_gate import GROUPS,summarize
from runner.ci_report_fetch import verify_archive
from runner.ci_backup import backup
PIN='a'*40
class Current(unittest.TestCase):
    def test_latest_is_pinned_and_persisted(self):
        calls=[]
        def gh(*args):
            calls.append(args)
            if args[0]=='api':return json.dumps({'sha':PIN})
            return ''
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'ci.db'
            s=Session(True,gh,workflow=CURRENT,ledger=Ledger(db))
            r=s.dispatch()
            self.assertEqual(r['sourceCommit'],PIN)
            self.assertEqual(calls[0],('api',f'repos/{V4_REPO}/commits/integration%2Fv4-lite'))
            self.assertEqual(calls[1],('workflow','run',CURRENT,'--repo',REPO,'--ref','main','-f','request_id='+r['requestId'],'-f','target_sha='+PIN))
            self.assertEqual(Ledger(db).latest(CURRENT),r)
            self.assertEqual(backup(db,Path(tmp)/'copy.db')['active'],1)
    def test_invalid_pin_no_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Session(True,lambda *a:'{"sha":"main"}',workflow=CURRENT,ledger=Ledger(Path(tmp)/'ci.db'))
            with self.assertRaises(ValueError):s.dispatch()
            self.assertIsNone(s.ledger.active_workflow())
    def test_archive_exact_target(self):
        r=summarize({k:{'result':'success'} for k in GROUPS},PIN)
        r.update(runId=4,labCommit='b'*40)
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr('conclusions.json',json.dumps(r))
        raw=b.getvalue();d='sha256:'+hashlib.sha256(raw).hexdigest()
        meta={'id':4,'head_sha':'b'*40,'conclusion':'success','sourceCommit':PIN}
        self.assertEqual(verify_archive(raw,d,meta,CURRENT),r)
        with self.assertRaises(ValueError):verify_archive(raw,d,dict(meta,sourceCommit='c'*40),CURRENT)
        with self.assertRaises(ValueError):verify_archive(raw,d,dict(meta,sourceCommit=None),CURRENT)
    def test_nonpass_remains_nonpass(self):
        states={k:{'result':'success'} for k in GROUPS};states['revoke']['result']='failure'
        self.assertEqual(summarize(states,PIN)['status'],'NOT_PASS')
