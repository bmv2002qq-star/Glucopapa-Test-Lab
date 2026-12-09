import unittest
from runner.full_public_gate import GROUPS,summarize
class FullPublicGate(unittest.TestCase):
    def setUp(self):self.needs={k:{'result':'success'} for k in GROUPS}
    def test_pass_scope(self):
        r=summarize(self.needs)
        self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['stageAcceptance'],'NOT_ACCEPTED')
        self.assertEqual(r['productAcceptance'],'NOT_RUN')
        self.assertEqual(r['V3Android'],'BLOCKED')
        self.assertEqual(r['M06NumericalEngine'],'NOT_VERIFIED')
        self.assertEqual(r['finalWorkIsolation'],'PARTIAL')
    def test_each_group_failure(self):
        for k in GROUPS:
            for status in ('failure','cancelled','skipped'):
                with self.subTest(group=k,status=status):
                    self.assertEqual(summarize(dict(self.needs,**{k:{'result':status}}))['status'],'NOT_PASS')
    def test_missing_group(self):
        for k in GROUPS:
            with self.subTest(group=k):
                self.assertEqual(summarize({a:b for a,b in self.needs.items() if a!=k})['status'],'NOT_PASS')
    def test_extra_group(self):
        self.assertEqual(summarize(dict(self.needs,unexpected={'result':'success'}))['status'],'NOT_PASS')
    def test_unknown_state(self):
        with self.assertRaises(ValueError):summarize(dict(self.needs,**{GROUPS[0]:{'result':'PASS'}}))
    def test_invalid_input(self):
        with self.assertRaises(ValueError):summarize([])
