import unittest
from runner.research_gate import SUITES,summarize
class ResearchGate(unittest.TestCase):
    def setUp(self):self.needs={s:{'result':'success'} for s in SUITES}
    def test_public_pass_not_acceptance(self):
        r=summarize(self.needs);self.assertEqual(r['status'],'PASS');self.assertEqual(r['stageAcceptance'],'NOT_ACCEPTED');self.assertEqual(r['V3Android'],'BLOCKED');self.assertEqual(r['M06NumericalEngine'],'NOT_VERIFIED')
    def test_fail(self):
        self.needs[SUITES[0]]['result']='failure';self.assertEqual(summarize(self.needs)['status'],'NOT_PASS')
    def test_cancelled(self):
        self.needs[SUITES[0]]['result']='cancelled';self.assertEqual(summarize(self.needs)['status'],'NOT_PASS')
    def test_skipped(self):
        self.needs[SUITES[0]]['result']='skipped';self.assertEqual(summarize(self.needs)['status'],'NOT_PASS')
    def test_missing(self):
        del self.needs[SUITES[0]];self.assertEqual(summarize(self.needs)['status'],'NOT_PASS')
    def test_unexpected_job(self):
        self.needs['unexpected']={'result':'success'};self.assertEqual(summarize(self.needs)['status'],'NOT_PASS')
