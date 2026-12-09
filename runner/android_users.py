"""Check the disposable-device guard using a synthetic secondary Android user.
Never inspect or create a real account; no APK is installed and no existing user is removed.
"""
import argparse,os,re
from pathlib import Path
from .android_s02 import Blocked,command,preflight,require
from .core import VERSION,TARGETS
from .__main__ import write

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    r={'scope':'ANDROID_SYNTHETIC_USER_ISOLATION','scenarioId':'S10','labVersion':VERSION,'sourceCommit':TARGETS['V4'],'status':'BLOCKED','productAcceptance':'NOT_RUN','productExecuted':False,'synthetic':True,'checks':[]}
    def record(ident,expected,actual):
        r['checks'].append({'id':ident,'status':'PASS' if expected==actual else 'FAIL','expected':expected,'actual':actual})
        write(out/'checkpoint.json',r)
    try:
        require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted','GitHub-hosted CI required')
        devices=command('adb','devices').splitlines()[1:];serial=devices[0].split()[0] if len(devices)==1 else ''
        adb=lambda *x:command('adb','-s',serial,*x)
        r['device']=preflight(serial,adb)
        def users():return re.findall(r'UserInfo\{(\d+):',adb('shell','pm','list','users'))
        record('only_owner_before',['0'],users())
        require(r['checks'][-1]['status']=='PASS','Expected only owner')
        result=adb('shell','pm','create-user','LabSyntheticSecondary')
        m=re.search(r'Success: created user id (\d+)',result)
        require(m is not None and m[1]!='0','Synthetic secondary user creation unsupported')
        new=m[1];r['syntheticUserId']=new
        before=sorted(users());record('synthetic_secondary_present',sorted(['0',new]),before)
        require(r['checks'][-1]['status']=='PASS','Unexpected user set')
        try:preflight(serial,adb)
        except Blocked as e:rejection=str(e)
        else:rejection='not rejected'
        record('preflight_rejects_multiple_users','Exactly one Android user required',rejection)
        record('no_user_mutation',before,sorted(users()))
        record('no_third_party_packages','',adb('shell','pm','list','packages','-3'))
        record('no_reverse_mappings','',adb('reverse','--list'))
        r['status']='PASS' if all(x['status']=='PASS' for x in r['checks']) else 'FAIL'
        # Do not remove or switch users. The hosted emulator is discarded.
    except Blocked as e:r['status']='BLOCKED';r['reason']=str(e)
    except Exception as e:r['status']='HARNESS_ERROR';r['reason']=type(e).__name__+': '+str(e)[:300]
    finally:write(out/'report.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    return {'PASS':0,'FAIL':1,'BLOCKED':3,'HARNESS_ERROR':2}[r['status']]
if __name__=='__main__':raise SystemExit(main())
