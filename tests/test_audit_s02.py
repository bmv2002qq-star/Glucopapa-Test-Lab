"""Fabricated evidence tests only; never count these as Android observations."""
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from runner.audit_s02 import audit
from runner.core import TARGETS,digest
from runner.__main__ import write,load
from runner.android_s02 import CORE,JOURNAL,PATH,HarnessError
from runner.ci_independent import validate_negative

class EvidenceGate(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); self.run=self.root/'s02'; self.run.mkdir()
        sha=TARGETS['V4']; roles=('core','m01','m02','m03')
        components={r:{'versionCode':5,'certificateSha256':'a'*64,'apkSha256':'b'*64} for r in roles}
        device={'serial':'emulator-5554','avd':'GP_LAB_DISPOSABLE_S02','api':36}
        write(self.root/'apk-identity.json',{'declaredSourceCommit':sha,'purpose':'disposable-test-only','components':components})
        write(self.root/'report.json',{'scope':'INDEPENDENT_ANDROID_S02_CI','status':'PASS','productStatus':'PASS','productExecuted':True,'buildVerified':True,'sourceCommit':sha,'evidence':'s02/report.json','s02ExitCode':0,'device':device})
        f={'synthetic':True,'unit':'mg/dL','points':[{'timestamp':1767225600000,'mgdl':126}]}
        write(self.run/'fixture.json',f)
        checks=[]
        for i,(name,pkg,label) in enumerate([
            ('source_unconfirmed',CORE,'Локальная веб-служба вернула свежую запись. Источник не подтверждён, в журнал не записано.'),
            ('exact_value_and_time',CORE,'Веб-служба: 126 mg/dL · 00:00:00 UTC\nИсточник не подтверждён. Только просмотр, без записи или расчёта доз.'),
            ('empty_journal',JOURNAL,'Нет записей за этот день.')],1):
            file='ui-%02d.xml'%i
            x=ET.Element('hierarchy'); ET.SubElement(x,'node',package=pkg,text=label)
            ET.ElementTree(x).write(self.run/file,encoding='utf-8')
            checks.append({'id':name,'expected':label,'actual':label,'status':'PASS','evidence':file})
        checks.append({'id':'latest_requests','expected':True,'actual':True,'status':'PASS','evidence':'requests.json'})
        write(self.run/'requests.json',[PATH,PATH])
        write(self.run/'report.json',{'scenarioId':'S02','scope':'ANDROID','plannedProductSha':sha,'productStatus':'PASS','productExecuted':True,'device':device,'fixtureSha256':digest(f),'assertions':checks,'requests':[PATH,PATH],'apkIdentity':{r:dict(components[r],package='org.glukopapa.v4.lite.'+r) for r in roles}})

    def test_structural_positive(self):
        result=audit(self.root); self.assertEqual(result['status'],'PASS'); self.assertEqual(result['negativeAndroidStatus'],'NOT_RUN')

    def test_wrong_source(self):
        p=self.root/'report.json'; r=load(p); r['sourceCommit']='0'*40; write(p,r)
        with self.assertRaisesRegex(ValueError,'source'): audit(self.root)

    def test_forged_ui(self):
        (self.run/'ui-02.xml').write_text('<hierarchy><node package="other" text="126"/></hierarchy>',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'UI evidence mismatch'): audit(self.root)

    def test_fixture_tampering(self):
        p=self.run/'fixture.json'; f=load(p); f['points'][0]['mgdl']=127; write(p,f)
        with self.assertRaisesRegex(ValueError,'digest'): audit(self.root)

    def test_missing_request(self):
        write(self.run/'requests.json',[PATH])
        with self.assertRaisesRegex(ValueError,'Request evidence mismatch'): audit(self.root)

    def test_path_escape(self):
        p=self.run/'report.json'; r=load(p); r['assertions'][0]['evidence']='../report.json'; write(p,r)
        with self.assertRaisesRegex(ValueError,'path'): audit(self.root)

    def test_unexecuted(self):
        p=self.root/'report.json'; r=load(p); r['productExecuted']=False; write(p,r)
        with self.assertRaisesRegex(ValueError,'did not pass'): audit(self.root)

    def negative_fixture(self):
        report=load(self.run/'report.json')
        report['negativeControl']=True
        report['productStatus']='FAIL'
        target=next(x for x in report['assertions'] if x['id']=='exact_value_and_time')
        target['expected']=target['actual'].replace('126 mg/dL','127 mg/dL',1)
        target['status']='FAIL'
        return report,load(self.root/'apk-identity.json')

    def test_negative_structural(self):
        r,m=self.negative_fixture()
        self.assertEqual(validate_negative(r,1,m,self.run),'PASS')

    def test_negative_harness_error(self):
        r,m=self.negative_fixture()
        r['productStatus']='HARNESS_ERROR'
        with self.assertRaises(HarnessError): validate_negative(r,2,m,self.run)

    def test_negative_unexecuted(self):
        r,m=self.negative_fixture()
        r['productExecuted']=False
        with self.assertRaises(HarnessError): validate_negative(r,1,m,self.run)

    def test_negative_wrong_reference(self):
        r,m=self.negative_fixture()
        r['assertions'][1]['expected']=r['assertions'][1]['actual']
        with self.assertRaises(HarnessError): validate_negative(r,1,m,self.run)

    def test_negative_forged_xml(self):
        r,m=self.negative_fixture()
        (self.run/'ui-02.xml').write_text('<hierarchy/>',encoding='utf-8')
        with self.assertRaises(HarnessError): validate_negative(r,1,m,self.run)

    def test_negative_additional_failure(self):
        r,m=self.negative_fixture()
        r['assertions'][0]['status']='FAIL'
        with self.assertRaises(HarnessError): validate_negative(r,1,m,self.run)

    def test_negative_wrong_apk(self):
        r,m=self.negative_fixture()
        r['apkIdentity']['core']['apkSha256']='0'*64
        with self.assertRaises(HarnessError): validate_negative(r,1,m,self.run)

    def test_negative_wrong_requests(self):
        r,m=self.negative_fixture()
        write(self.run/'requests.json',[PATH])
        with self.assertRaises(HarnessError): validate_negative(r,1,m,self.run)


class NativeReviewLocatorTests(unittest.TestCase):
    """Synthetic XML only; does not count as a product execution."""
    def test_exact_line_and_package(self):
        from runner.android_injection import observed_label as injection
        from runner.android_voided import observed_label as voided
        label='Код связанной еды: aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa'
        for fn,ident in ((injection,'valid_link'),(injection,'invalid_link'),(voided,'void_link')):
            with self.subTest(ident=ident):
                root=ET.Element('hierarchy')
                node=ET.SubElement(root,'node',package=CORE,text='Уже сделанная инъекция\n'+label)
                self.assertTrue(fn(root,CORE,label,ident))
                node.set('text','Уже сделанная инъекция\n'+label+'x')
                self.assertFalse(fn(root,CORE,label,ident))
                node.set('text','Уже сделанная инъекция\n'+label)
                node.set('package',JOURNAL)
                self.assertFalse(fn(root,CORE,label,ident))
                node.set('package',CORE)
                self.assertFalse(fn(root,CORE,label,'ordinary'))
                node.set('text',label)
                self.assertTrue(fn(root,CORE,label,'ordinary'))
