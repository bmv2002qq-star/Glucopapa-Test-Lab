import json,unittest
from runner.local_ci import Session,REPO,WORKFLOW,TITLE
class LocalCI(unittest.TestCase):
    def test_default_disabled(self):
        s=Session(run=lambda *a:self.fail('unexpected command'))
        with self.assertRaises(ValueError):s.dispatch()
    def test_fixed_command_and_duplicate_refusal(self):
        calls=[];s=Session(True,lambda *a:calls.append(a))
        r=s.dispatch()
        self.assertEqual(calls,[('workflow','run',WORKFLOW,'--repo',REPO,'--ref','main','-f','request_id='+r['requestId'])])
        self.assertEqual(r['state'],'SUBMITTED')
        with self.assertRaises(ValueError):s.dispatch()
    def test_uncertain_dispatch_never_retries(self):
        calls=[]
        def bad(*a):calls.append(a);raise RuntimeError()
        s=Session(True,bad);self.assertEqual(s.dispatch()['state'],'SUBMIT_UNKNOWN')
        with self.assertRaises(ValueError):s.dispatch()
        self.assertEqual(len(calls),1)
    def test_match_only_exact_dispatch(self):
        rows=[]
        def run(*a):return json.dumps({'workflow_runs':rows})
        s=Session(True,run);r=s.dispatch()
        template={'display_title':TITLE+r['requestId'],'event':'workflow_dispatch','head_branch':'main','head_repository':{'full_name':REPO},'path':'.github/workflows/'+WORKFLOW,'id':123,'status':'completed','conclusion':'success'}
        rows.append(dict(template,display_title='unrelated'))
        self.assertIsNone(s.refresh()['runId'])
        rows.append(template)
        self.assertEqual(s.refresh()['state'],'COMPLETED')
        self.assertEqual(s.refresh()['runId'],123)
    def test_ambiguous_run(self):
        rows=[];s=Session(True,lambda *a:json.dumps({'workflow_runs':rows}));r=s.dispatch()
        x={'display_title':TITLE+r['requestId'],'event':'workflow_dispatch','head_branch':'main','head_repository':{'full_name':REPO},'path':'.github/workflows/'+WORKFLOW,'id':1,'status':'queued'}
        rows.extend([x,dict(x,id=2)])
        with self.assertRaises(ValueError):s.refresh()
    def test_scope_stays_blocked(self):
        s=Session();self.assertEqual(s.status()['V3Android'],'BLOCKED');self.assertEqual(s.status()['productAcceptance'],'NOT_RUN')

    def test_full_public_fixed_command(self):
        calls=[];s=Session(True,lambda *a:calls.append(a),workflow='full-public.yml')
        r=s.dispatch()
        self.assertEqual(calls,[('workflow','run','full-public.yml','--repo',REPO,'--ref','main','-f','request_id='+r['requestId'])])
        self.assertEqual(s.status()['workflow'],'full-public.yml')
    def test_reject_arbitrary_workflow(self):
        with self.assertRaises(ValueError):Session(workflow='other.yml')
