"""S10 partial: real APK signature pin and occupied AVD rejection on hosted API36.
No physical devices, no real profiles, no access to private app storage.
This checks Lab isolation; product authorization and WORK content audit remain separate.
"""
import argparse, copy, os, tempfile
from pathlib import Path
from .android_s02 import Blocked,HarnessError,command,preflight,require,sha_file,verify_apks,PKGS
from .ci_independent import pinned_source,build_kit,discard_generated_bytecode
from .core import TARGETS,VERSION
from .__main__ import write

def expect_block(action, reason):
    try: action()
    except Blocked as exc:
        if str(exc)!=reason: raise HarnessError('Unexpected rejection: '+str(exc)) from exc
        return str(exc)
    raise HarnessError('Expected rejection did not occur: '+reason)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
    a=p.parse_args(argv);out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    r={'scope':'ANDROID_LAB_ISOLATION_SMOKE','scenarioId':'S10','labVersion':VERSION,'synthetic':True,
       'productAcceptance':'NOT_RUN','status':'BLOCKED','checks':[],'sourceCommit':None,
       'device':None,'productExecuted':False}
    def record(ident,expected,actual,evidence):
        r['checks'].append({'id':ident,'expected':expected,'actual':actual,'status':'PASS' if expected==actual else 'FAIL','evidence':evidence})
        write(out/'checkpoint.json',r)
    try:
        require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted','GitHub-hosted CI required')
        source=a.source.resolve();r['sourceCommit']=pinned_source(source)
        sdk=Path(os.environ['ANDROID_SDK_ROOT']);java=Path(os.environ['JAVA_HOME']);bt=sdk/'build-tools/34.0.0'
        devices=command('adb','devices').splitlines()[1:];serial=devices[0].split()[0] if len(devices)==1 else ''
        adb=lambda *x:command('adb','-s',serial,*x)
        r['device']=preflight(serial,adb)
        write(out/'empty-device.json',r['device'])
        record('clean_avd',36,r['device']['api'],'empty-device.json')
        with tempfile.TemporaryDirectory(prefix='lab-s10-') as td:
            kit,_,manifest=build_kit(source,Path(td),sdk,java)
            discard_generated_bytecode(source);pinned_source(source)
            tool=lambda t,*args:command(str(bt/t),*args)
            identity=verify_apks(manifest,kit,run=tool)
            write(out/'apk-identity.json',identity)
            record('exact_apk_identity',sorted(PKGS),sorted(identity),'apk-identity.json')
            wrong=copy.deepcopy(manifest)
            correct=wrong['components']['core']['certificateSha256']
            wrong['components']['core']['certificateSha256']='0'*64 if correct!='0'*64 else '1'*64
            reason=expect_block(lambda:verify_apks(wrong,kit,run=tool),'Signer mismatch: core')
            write(out/'wrong-cert.json',{'expectedPin':wrong['components']['core']['certificateSha256'],'verifiedPin':correct,'rejection':reason})
            record('wrong_signature_pin','Signer mismatch: core',reason,'wrong-cert.json')
            wrong=copy.deepcopy(manifest)
            correct=wrong['components']['core']['apkSha256']
            wrong['components']['core']['apkSha256']='0'*64 if correct!='0'*64 else '1'*64
            reason=expect_block(lambda:verify_apks(wrong,kit,run=tool),'APK hash mismatch: core')
            write(out/'wrong-hash.json',{'expectedHash':wrong['components']['core']['apkSha256'],'verifiedHash':correct,'rejection':reason})
            record('wrong_apk_hash','APK hash mismatch: core',reason,'wrong-hash.json')
            preflight(serial,adb)
            apk=kit/'core.apk'
            require(sha_file(apk)==identity['core']['apkSha256'],'APK changed after verification')
            if adb('install',str(apk)).splitlines()[-1]!='Success':raise HarnessError('Install failed')
            before=adb('shell','pm','list','packages','-3')
            if before.strip()!='package:'+PKGS['core']:raise HarnessError('Unexpected installed package set')
            reason=expect_block(lambda:preflight(serial,adb),'Existing third-party packages: refusing to touch device')
            after=adb('shell','pm','list','packages','-3')
            write(out/'occupied-device.json',{'before':before,'after':after,'rejection':reason})
            record('occupied_avd','Existing third-party packages: refusing to touch device',reason,'occupied-device.json')
            record('no_cleanup_mutation',before,after,'occupied-device.json')
            # Never launch or clear the installed app; CI disposes of the AVD.
        r['status']='PASS' if len(r['checks'])==6 and all(x['status']=='PASS' for x in r['checks']) else 'FAIL'
    except Blocked as exc:r['status']='BLOCKED';r['reason']=str(exc)
    except Exception as exc:r['status']='HARNESS_ERROR';r['reason']=type(exc).__name__+': '+str(exc)[:300]
    finally:write(out/'report.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    return {'PASS':0,'FAIL':1,'HARNESS_ERROR':2,'BLOCKED':3}[r['status']]
if __name__=='__main__':raise SystemExit(main())
