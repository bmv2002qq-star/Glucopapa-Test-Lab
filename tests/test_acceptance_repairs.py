import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from runner.local_ci import Session,NotSubmitted,offline,WORKFLOW,gh
from runner.ci_ledger import Ledger
from runner.ci_backup import backup

class Repairs(unittest.TestCase):
    def test_definite_failure_restart_and_second_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'ledger.db'
            def no_start(*args):raise NotSubmitted('not started')
            first=Session(True,no_start,ledger=Ledger(path)).dispatch()
            self.assertEqual(first['state'],'NOT_SUBMITTED')
            s=Session(True,lambda *args:'',ledger=Ledger(path))
            self.assertIsNone(s.status()['activeWorkflow'])
            self.assertEqual(s.refresh(),first)
            self.assertEqual(s.dispatch()['state'],'SUBMITTED')
            self.assertEqual(backup(path,Path(tmp)/'copy.db')['active'],1)
    def test_unknown_remains_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'ledger.db'
            def fail(*args):raise TimeoutError()
            self.assertEqual(Session(True,fail,ledger=Ledger(path)).dispatch()['state'],'SUBMIT_UNKNOWN')
            with self.assertRaises(ValueError):Session(True,lambda *a:'',ledger=Ledger(path)).dispatch()
    def test_oserror_is_definite(self):
        with patch('runner.local_ci.subprocess.run',side_effect=FileNotFoundError()):
            with self.assertRaises(NotSubmitted):gh('workflow','run')
    def test_offline_exact_scope(self):
        report=offline(['S02','S09'])
        self.assertFalse(report['productExecuted'])
        s02,s09=report['results']
        self.assertEqual(s02['fixtureStatus'],'PASS')
        self.assertEqual(len(s02['checks']),10)
        self.assertEqual(s02['productStatus'],'BLOCKED')
        self.assertEqual(s09['fixtureStatus'],'NOT_RUN')
    def test_invalid_selections(self):
        for x in ([],['S02','S02'],['../'],['S11'],[1],None):
            with self.subTest(x=x),self.assertRaises(ValueError):offline(x)
