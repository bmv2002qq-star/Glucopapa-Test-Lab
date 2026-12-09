import tempfile,unittest
from pathlib import Path
from runner.v3_apk_identity import verify,sha_file
from runner.v3_admission import CAPABILITIES
class V3ApkIdentity(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.apk=Path(self.temp.name)/'fabricated.apk';self.apk.write_bytes(b'unit test placeholder, not an APK')
        self.source='a'*40;self.signer='b'*64;self.pkg='org.example.fixture'
        self.m={'schemaVersion':1,'target':'V3','sourceCommit':self.source,'purpose':'disposable-test-only','syntheticOnly':True,'androidApi':36,'apkSha256':sha_file(self.apk),'certificateSha256':self.signer,'capabilities':list(CAPABILITIES)}
        self.sig='Signer #1 certificate SHA-256 digest: '+self.signer
        self.bad="package: name='org.example.fixture' versionCode='1'"
        self.tree='E: manifest\n  E: application (line=5)\n    A: android:testOnly(0x01010272)=(type 0x12)0xffffffff\n    E: activity (line=6)'
    def runtool(self,*a):
        if a[0]=='apksigner':return self.sig
        if a[2]=='badging':return self.bad
        if a[2]=='xmltree':return self.tree
        raise AssertionError(a)
    def check(self):return verify(self.apk,self.m,self.source,self.signer,self.pkg,self.runtool)
    def reject(self):
        with self.assertRaises(ValueError):self.check()
    def test_valid_static_identity(self):self.assertTrue(self.check()['testOnly'])
    def test_wrong_hash(self):self.m['apkSha256']='f'*64;self.reject()
    def test_wrong_signer(self):self.sig=self.sig.replace(self.signer,'d'*64);self.reject()
    def test_multi_signer(self):self.sig+='\nSigner #2 certificate SHA-256 digest: '+'d'*64;self.reject()
    def test_missing_signer(self):self.sig='';self.reject()
    def test_wrong_package(self):self.bad=self.bad.replace(self.pkg,'org.example.other');self.reject()
    def test_missing_version(self):self.bad="package: name='org.example.fixture'";self.reject()
    def test_missing_test_only(self):self.tree=self.tree.replace('android:testOnly','android:other');self.reject()
    def test_false_test_only(self):self.tree=self.tree.replace('0xffffffff','0x0');self.reject()
    def test_child_attribute_is_not_application(self):self.tree='E: manifest\n  E: application (line=5)\n    E: activity (line=6)\n      A: android:testOnly(0x01010272)=(type 0x12)0xffffffff';self.reject()
    def test_symlink(self):
        p=self.apk.with_name('link.apk');p.symlink_to(self.apk);self.apk=p;self.reject()
    def test_changed_apk(self):
        original=self.runtool
        def mutate(*a):
            self.apk.write_bytes(b'changed')
            return original(*a)
        self.runtool=mutate;self.reject()
