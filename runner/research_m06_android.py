"""Re-execute pinned M06 standalone Android fixture; never run a calculation engine."""
import argparse,os,re,tempfile
from pathlib import Path
from .android_s02 import command,preflight,require,Blocked,sha_file
from .research_numeric import source_check,success
from .core import TARGETS
from .__main__ import write

PKG='org.glukopapa.v4.lite.research.m06'
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False);source=a.source.resolve()
    r={'scope':'PINNED_M06_ANDROID_INPUT_CONTRACT','sourceCommit':TARGETS['V4'],'synthetic':True,'status':'BLOCKED','productAcceptance':'NOT_RUN','numericalEngine':'NOT_VERIFIED','TC_CALC':'NOT_RUN','fixtureExecuted':False,'checks':[]}
    def record(ident,**details):
        r['checks'].append(dict(id=ident,status='PASS',**details));write(out/'checkpoint.json',r)
    try:
        require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted','Dedicated hosted CI required')
        source_check(source)
        with tempfile.TemporaryDirectory(prefix='lab-m06-android-') as td:
            folder=Path(td)
            apk=folder/'m06-fixture.apk'
            log=success(['bash','tests/work-apk/m06-fixture/build.sh',folder],source,300)
            (out/'build.log').write_text(log,encoding='utf-8')
            require('PASS isolated M06 APK manifest and DEX contain no data or network transport' in log,'Missing build fence')
            bt=Path(os.environ['ANDROID_SDK_ROOT'])/'build-tools/34.0.0'
            sig=command(str(bt/'apksigner'),'verify','--print-certs',str(apk))
            certs=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})\s*$',sig,re.M)
            require(len(certs)==1,'Expected one fixture signer')
            badging=command(str(bt/'aapt'),'dump','badging',str(apk))
            require("package: name='"+PKG+"' versionCode='6'" in badging,'Unexpected package/version')
            manifest=command(str(bt/'aapt'),'dump','xmltree',str(apk),'AndroidManifest.xml')
            require(bool(re.search(r'android:testOnly.*0xffffffff',manifest)),'testOnly required')
            require(not re.search(r'E: (provider|receiver|service|queries|uses-permission)',manifest),'Unexpected manifest surface')
            require('uses-permission' not in command(str(bt/'aapt'),'dump','permissions',str(apk)),'Unexpected permission')
            r['apkIdentity']={'package':PKG,'versionCode':6,'apkSha256':sha_file(apk),'certificateSha256':certs[0].lower(),'testOnly':True}
            record('isolated_apk_identity',buildLogSha256=sha_file(out/'build.log'))
            devices=command('adb','devices').splitlines()[1:];serial=devices[0].split()[0] if len(devices)==1 else ''
            adb=lambda *x:command('adb','-s',serial,*x)
            r['device']=preflight(serial,adb);record('disposable_device',api=36)
            source_check(source);preflight(serial,adb)
            require(sha_file(apk)==r['apkIdentity']['apkSha256'],'APK changed before probe')
            # Pinned upstream probe installs and removes only its own isolated fixture.
            # It asserts exact status/reason/version labels for 14 fixed cases and two denied launches.
            r['fixtureExecuted']=True
            from .research_numeric import run
            p=run(['python3','-B','tests/work-apk/m06-fixture/probe.py',folder],source,900)
            (out/'probe.log').write_text(p.stdout+'\n'+p.stderr,encoding='utf-8')
            require(p.returncode==0,'Pinned M06 probe did not complete successfully')
            require('PASS external VIEW URI and external MAIN payload refused; only the launcher opens fixed scenarios' in p.stdout,'Missing external launch refusal evidence')
            require('PASS standalone Android 16 M06 renders isolated fixture scenarios' in p.stdout and 'associated versioned report without a numeric result' in p.stdout,'Missing input contract evidence')
            require('PASS Android launcher executed shared COB/IOB producers and M06 provenance, coverage and unit gates' in p.stdout,'Missing shared producer and input boundary evidence')
            record('shared_producer_input_gate',logSha256=sha_file(out/'probe.log'),numericalResult='NOT_AVAILABLE')
            record('external_input_refusals',count=2,logSha256=sha_file(out/'probe.log'))
            record('fixed_input_scenarios',count=14,logSha256=sha_file(out/'probe.log'),numericalResult='NOT_AVAILABLE')
            require(not adb('shell','pm','list','packages','-3'),'Unexpected package after fixture cleanup')
            require(not adb('reverse','--list'),'Unexpected reverse tunnel')
            record('clean_fixture_environment')
        source_check(source);r['status']='PASS'
    except Blocked as e:r['reason']=str(e)
    except Exception as e:r['status']='HARNESS_ERROR';r['reason']=type(e).__name__+': '+str(e)[:400]
    finally:write(out/'report.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    return {'PASS':0,'BLOCKED':3,'HARNESS_ERROR':2}[r['status']]
if __name__=='__main__':raise SystemExit(main())
