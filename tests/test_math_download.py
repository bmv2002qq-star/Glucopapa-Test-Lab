import tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from runner.research_numeric import fetch_math
from runner.v3_apk_identity import sha_file
class MathDownload(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.work=Path(t.name);self.jar=self.work/'commons.jar'
        self.payload=b'fake test payload'
        self.jar.write_bytes(self.payload);self.pin=sha_file(self.jar);self.jar.unlink()
    def test_fallback(self):
        calls=[]
        def download(args,cwd,timeout):
            calls.append(args[-3]);self.jar.write_bytes(self.payload if len(calls)==2 else b'partial')
            return SimpleNamespace(returncode=0 if len(calls)==2 else 22)
        with patch('runner.research_numeric.MATH_SHA',self.pin):
            self.assertEqual(fetch_math(self.jar,self.work,download),'https://repo1.maven.org')
        self.assertEqual(len(calls),2)
    def test_wrong_digest_never_fallback(self):
        calls=[]
        def download(*a):
            calls.append(1);self.jar.write_bytes(b'wrong');return SimpleNamespace(returncode=0)
        with patch('runner.research_numeric.MATH_SHA',self.pin):
            with self.assertRaisesRegex(ValueError,'Pinned dependency mismatch'):fetch_math(self.jar,self.work,download)
        self.assertEqual(len(calls),1)
    def test_both_unavailable(self):
        with self.assertRaisesRegex(ValueError,'Maven Central unavailable'):fetch_math(self.jar,self.work,lambda *a:SimpleNamespace(returncode=22))
