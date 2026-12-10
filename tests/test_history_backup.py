import tempfile,unittest,sqlite3
from pathlib import Path
from runner.ci_backup import backup,inspect
from runner.ci_ledger import Ledger
from runner.local_ci import Session,WORKFLOW
from test_saved_reports import SavedReports

class HistoryBackup(SavedReports):
    def test_history_reports_across_modes(self):
        self.save()
        self.ledger.reserve('full-public.yml','c'*32)
        history=self.ledger.history()
        self.assertEqual([x['hasReport'] for x in history],[False,True])
        s=Session(ledger=self.ledger,workflow='full-public.yml',run=lambda *a:self.fail('unexpected network'))
        self.assertEqual(s.historical_report(self.req['requestId'])['report'],self.r)
        with self.assertRaises(ValueError):s.historical_report('c'*32)
    def test_unknown_id_refused(self):
        with self.assertRaises(ValueError):self.ledger.report_by_id('../file')
        with self.assertRaises(ValueError):self.ledger.report_by_id('c'*32)
    def test_snapshot_active_and_report(self):
        self.save();self.ledger.reserve('full-public.yml','c'*32)
        dest=self.path.with_name('copy.sqlite3')
        self.assertEqual(backup(self.path,dest),{'requests':2,'reports':1,'active':1})
        copy=Ledger(dest)
        self.assertEqual(copy.report_by_id(self.req['requestId'])['report'],self.r)
        with self.assertRaises(ValueError):copy.reserve(WORKFLOW,'d'*32)
    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):backup(self.path,self.path)
        self.assertEqual(inspect(self.path)['requests'],1)
    def test_corrupt_archive_refuses_snapshot(self):
        self.save()
        with self.ledger.transaction() as c:c.execute("UPDATE reports SET archive=?",(b'bad',))
        dest=self.path.with_name('copy.sqlite3')
        with self.assertRaises(ValueError):backup(self.path,dest)
        self.assertFalse(dest.exists())
