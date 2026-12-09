import hashlib,io,json,unittest,zipfile
from runner.ci_report_fetch import verify_archive,retrieve
from runner.research_gate import summarize,SUITES
from runner.full_public_gate import summarize as full_summary,GROUPS
from runner.local_ci import REPO,WORKFLOW,TITLE
class ReportFetch(unittest.TestCase):
    def setUp(self):
        self.r=summarize({k:{'result':'success'} for k in SUITES})
        self.r.update(runId=123,labCommit='a'*40)
        self.run={'id':123,'head_sha':'a'*40,'conclusion':'success','display_title':TITLE+'abc','event':'workflow_dispatch','head_branch':'main','head_repository':{'full_name':REPO},'path':'.github/workflows/'+WORKFLOW,'status':'completed'}
        self.request={'state':'COMPLETED','runId':123,'requestId':'abc','conclusion':'success'}
    def archive(self,name='conclusions.json'):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr(name,json.dumps(self.r))
        data=b.getvalue()
        return data,'sha256:'+hashlib.sha256(data).hexdigest()
    def verify(self):return verify_archive(*self.archive(),self.run)
    def test_valid(self):self.assertEqual(self.verify(),self.r)
    def test_digest(self):
        with self.assertRaises(ValueError):verify_archive(self.archive()[0],'sha256:'+'0'*64,self.run)
    def test_wrong_run(self):
        self.r['runId']=124
        with self.assertRaises(ValueError):self.verify()
    def test_wrong_commit(self):
        self.r['labCommit']='b'*40
        with self.assertRaises(ValueError):self.verify()
    def test_product_promotion(self):
        self.r['V3Android']='PASS'
        with self.assertRaises(ValueError):self.verify()
    def test_unexpected_archive_path(self):
        with self.assertRaises(ValueError):verify_archive(*self.archive('../conclusions.json'),self.run)
    def test_conclusion_mismatch(self):
        self.run['conclusion']='failure'
        with self.assertRaises(ValueError):self.verify()
    def test_api_binding(self):
        data,digest=self.archive()
        a={'id':456,'name':'lab-full-research-conclusions','digest':digest,'size_in_bytes':len(data),'expired':False}
        meta=dict(a,workflow_run={'id':123,'head_sha':'a'*40})
        def fake(*args):
            path=args[-1]
            return json.dumps({'total_count':1,'artifacts':[a]} if '/artifacts?' in path else meta if '/artifacts/' in path else self.run)
        self.assertEqual(retrieve(self.request,REPO,WORKFLOW,TITLE,fake,lambda *a:data)['report'],self.r)
        meta['workflow_run']['id']=124
        with self.assertRaises(ValueError):retrieve(self.request,REPO,WORKFLOW,TITLE,fake,lambda *a:self.fail('unexpected download'))

    def test_full_public_archive(self):
        self.r=full_summary({k:{'result':'success'} for k in GROUPS})
        self.r.update(runId=123,labCommit='a'*40)
        data,digest=self.archive()
        self.assertEqual(verify_archive(data,digest,self.run,'full-public.yml'),self.r)
        with self.assertRaises(ValueError):verify_archive(data,digest,self.run)
    def test_full_public_work_promotion(self):
        self.r=full_summary({k:{'result':'success'} for k in GROUPS})
        self.r.update(runId=123,labCommit='a'*40,finalWorkIsolation='PASS')
        with self.assertRaises(ValueError):verify_archive(*self.archive(),self.run,'full-public.yml')
