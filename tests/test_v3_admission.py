import copy,unittest
from runner.v3_admission import inspect_manifest,validate_manifest,CAPABILITIES
class V3Admission(unittest.TestCase):
    def setUp(self):
        self.source='a'*40;self.signer='b'*64
        self.m={'schemaVersion':1,'target':'V3','sourceCommit':self.source,'purpose':'disposable-test-only','syntheticOnly':True,'androidApi':36,'apkSha256':'c'*64,'certificateSha256':self.signer,'capabilities':list(CAPABILITIES)}
    def reject(self,**kw):
        m=dict(self.m,**kw)
        with self.assertRaises((ValueError,TypeError)):validate_manifest(m,self.source,self.signer)
        r=inspect_manifest(m,self.source,self.signer)
        self.assertEqual(r['checks'][0]['status'],'FAIL');self.assertFalse(r['productExecuted'])
    def test_valid_metadata_is_not_product_pass(self):
        r=inspect_manifest(self.m,self.source,self.signer)
        self.assertEqual(r['checks'][0]['status'],'PASS')
        self.assertEqual(r['status'],'BLOCKED');self.assertEqual(r['productStatus'],'NOT_RUN');self.assertFalse(r['productExecuted'])
    def test_wrong_source(self):self.reject(sourceCommit='d'*40)
    def test_wrong_signer(self):self.reject(certificateSha256='d'*64)
    def test_real_data(self):self.reject(syntheticOnly=False)
    def test_wrong_android(self):self.reject(androidApi=35)
    def test_wrong_purpose(self):self.reject(purpose='production')
    def test_wrong_target(self):self.reject(target='V4')
    def test_bad_digest(self):self.reject(apkSha256='bad')
    def test_missing_capability(self):self.reject(capabilities=list(CAPABILITIES[:-1]))
    def test_duplicate_capability(self):self.reject(capabilities=list(CAPABILITIES)+[CAPABILITIES[0]])
    def test_unknown_metadata(self):self.reject(extra='forbidden')
    def test_missing_pin(self):
        with self.assertRaises(ValueError):validate_manifest(self.m,None,self.signer)
    def test_missing_signer(self):
        with self.assertRaises(ValueError):validate_manifest(self.m,self.source,None)
