"""Disposable Android 16 launch probe for the public LAB fixture only.
Reuses the V3 admission/identity checks. Private V3 execution is NOT_RUN.
No clinical behavior, data import, raw UI capture, or release APK installation.
"""
import argparse,os,re,time,uuid
from pathlib import Path
from xml.etree import ElementTree as ET
from .android_s02 import command,preflight,require,Blocked,HarnessError
from .v3_apk_identity import verify,sha_file,tool
from .v3_admission import CAPABILITIES
from .__main__ import write

PACKAGE='org.glukopapa.testlab'
COMPONENT=PACKAGE+'/.MainActivity'
LABEL='Конфигурация'

def observe_label(adb,pkg,label,timeout=90):
    remote='/data/local/tmp/lab-v3-fixture-'+uuid.uuid4().hex+'.xml'
    deadline=time.monotonic()+timeout
    try:
        while time.monotonic()<deadline:
            try:
                adb('shell','rm','-f',remote)
                adb('shell','uiautomator','dump',remote)
                raw=adb('shell','cat',remote)
                if len(raw)>2_000_000:raise ValueError('Oversized hierarchy')
                root=ET.fromstring(raw)
                if root.tag!='hierarchy':raise ValueError('Invalid hierarchy root')
                if any(n.get('package')==pkg and label in (n.get('text'),n.get('content-desc')) for n in root.iter('node')):
                    return True
            except (ET.ParseError,HarnessError):pass
            time.sleep(.4)
        return False
    finally:
        adb('shell','rm','-f',remote)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apk',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    r={'scope':'PUBLIC_V3_LAUNCH_HARNESS_FIXTURE','status':'BLOCKED','productExecuted':False,'productStatus':'NOT_RUN','fixtureExecuted':False,'synthetic':True,'checks':[]}
    def record(ident,expected,actual):
        r['checks'].append({'id':ident,'status':'PASS' if expected==actual else 'FAIL','expected':expected,'actual':actual})
        write(a.out/'checkpoint.json',r)
        if expected!=actual:raise AssertionError('Unexpected fixture observation: '+ident)
    try:
        require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted','Dedicated hosted CI required')
        cert=tool('apksigner','verify','--print-certs',str(a.apk))
        pins=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})\s*$',cert,re.M)
        require(len(pins)==1,'Expected one fixture signer')
        source='a'*40;pin=pins[0].lower();digest=sha_file(a.apk)
        m={'schemaVersion':1,'target':'V3','sourceCommit':source,'purpose':'disposable-test-only','syntheticOnly':True,'androidApi':36,'apkSha256':digest,'certificateSha256':pin,'capabilities':list(CAPABILITIES)}
        identity=verify(a.apk,m,source,pin,PACKAGE)
        r['fixtureIdentity']=identity
        record('verified_test_only',True,identity['testOnly'])
        devices=command('adb','devices').splitlines()[1:]
        serial=devices[0].split()[0] if len(devices)==1 else ''
        adb=lambda *x:command('adb','-s',serial,*x)
        r['device']=preflight(serial,adb)
        record('dedicated_api36',36,r['device']['api'])
        preflight(serial,adb)
        record('unchanged_before_install',digest,sha_file(a.apk))
        r['fixtureExecuted']=True
        record('fixture_installed',True,'Success' in adb('install','-t',str(a.apk)).splitlines())
        adb('shell','input','keyevent','82')
        record('fixture_started',True,'Status: ok' in adb('shell','am','start','-W','-n',COMPONENT))
        record('exact_fixture_label',True,observe_label(adb,PACKAGE,LABEL))
        adb('shell','am','force-stop',PACKAGE)
        record('fixture_restarted',True,'Status: ok' in adb('shell','am','start','-W','-n',COMPONENT))
        record('label_after_restart',True,observe_label(adb,PACKAGE,LABEL))
        record('only_fixture_package','package:'+PACKAGE,adb('shell','pm','list','packages','-3'))
        r['status']='PASS'
    except Blocked as e:r['status']='BLOCKED';r['reason']=str(e)
    except AssertionError as e:r['status']='FAIL';r['reason']=str(e)
    except Exception as e:r['status']='HARNESS_ERROR';r['reason']=type(e).__name__
    finally:write(a.out/'report.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    return {'PASS':0,'FAIL':1,'HARNESS_ERROR':2,'BLOCKED':3}[r['status']]
if __name__=='__main__':raise SystemExit(main())
