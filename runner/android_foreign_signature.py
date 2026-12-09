"""S10: verify actual CORE rejects a separately signed M01 on a disposable API36 emulator."""
import argparse, hashlib, os, re, secrets, subprocess, tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from .android_s02 import CORE,JOURNAL,ACT,JACT,UI,Blocked,command,preflight,require,sha_file,verify_apks
from .ci_independent import build_kit,pinned_source,discard_generated_bytecode
from .core import TARGETS,VERSION
from .__main__ import write

def signer(apk,bt):
    text=command(str(bt/'apksigner'),'verify','--print-certs',str(apk))
    pins=re.findall(r'Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})',text)
    require(len(pins)==1,'Expected one APK signer')
    return pins[0].lower()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    r={'scope':'ANDROID_FOREIGN_SIGNATURE_SMOKE','scenarioId':'S10','labVersion':VERSION,'status':'BLOCKED','productAcceptance':'NOT_RUN','productExecuted':False,'synthetic':True,'sourceCommit':None,'checks':[]}
    try:
        require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted','GitHub-hosted CI required')
        source=a.source.resolve();r['sourceCommit']=pinned_source(source)
        sdk=Path(os.environ['ANDROID_SDK_ROOT']);java=Path(os.environ['JAVA_HOME']);bt=sdk/'build-tools/34.0.0'
        devices=command('adb','devices').splitlines()[1:];serial=devices[0].split()[0] if len(devices)==1 else ''
        adb=lambda *x:command('adb','-s',serial,*x)
        r['device']=preflight(serial,adb)
        ui=UI(adb,out)
        def observe(ident,pkg,label,disabled=False):
            name=ui.find(pkg,label);root=ET.parse(out/name).getroot()
            require(any(n.get('package')==pkg and label in (n.get('text'),n.get('content-desc')) and (not disabled or n.get('enabled')=='false') for n in root.iter('node')),'Missing exact state')
            r['checks'].append({'id':ident,'package':pkg,'label':label,'disabled':disabled,'evidence':name,'sha256':sha_file(out/name),'status':'PASS'});write(out/'checkpoint.json',r)
        def tap(pkg,label):ui.find(pkg,label,click=True)
        def launch(act):ui.launch(act)
        def install(apk,stage):
            proc=subprocess.run(['adb','-s',serial,'install',str(apk)],capture_output=True,text=True,timeout=90)
            result={'stage':stage,'returncode':proc.returncode,'stdout':proc.stdout.strip()[-1500:],'stderr':proc.stderr.strip()[-1500:],'apkSha256':sha_file(apk)}
            r.setdefault('installEvidence',[]).append(result);write(out/'install-evidence.json',r['installEvidence'])
            require(proc.returncode==0 and any(line.strip()=='Success' for line in proc.stdout.splitlines()),'Install not confirmed: '+stage+'; '+(proc.stderr or proc.stdout).strip()[-400:])
        with tempfile.TemporaryDirectory(prefix='lab-s10-signature-') as td:
            work=Path(td);kit,_,manifest=build_kit(source,work,sdk,java);discard_generated_bytecode(source);pinned_source(source)
            identity=verify_apks(manifest,kit,run=lambda t,*x:command(str(bt/t),*x));write(out/'apk-identity.json',identity)
            # A fifth disposable signer; never export its key or password.
            password=secrets.token_urlsafe(24);env=dict(os.environ,GP4_FOREIGN_PASS=password)
            key=work/'foreign.p12';foreign=work/'foreign-m01.apk'
            subprocess.run([str(java/'bin/keytool'),'-genkeypair','-alias','foreign','-keyalg','RSA','-keysize','2048','-validity','2','-dname','CN=Disposable Lab Foreign M01','-storetype','PKCS12','-keystore',str(key),'-storepass:env','GP4_FOREIGN_PASS'],env=env,check=True,capture_output=True,timeout=40)
            subprocess.run([str(bt/'apksigner'),'sign','--ks',str(key),'--ks-key-alias','foreign','--ks-pass','env:GP4_FOREIGN_PASS','--key-pass','env:GP4_FOREIGN_PASS','--out',str(foreign),str(kit/'m01.apk')],env=env,check=True,capture_output=True,timeout=45)
            alignment=subprocess.run([str(bt/'zipalign'),'-c','-v','4',str(foreign)],capture_output=True,text=True,timeout=45)
            write(out/'alignment.json',{'returncode':alignment.returncode,'stdout':alignment.stdout[-1200:],'stderr':alignment.stderr[-1200:]})
            require(alignment.returncode==0,'Foreign APK alignment check failed')
            foreign_pin=signer(foreign,bt);expected=identity['m01']['certificateSha256']
            require(foreign_pin!=expected,'Foreign signer matches trusted signer')
            badging=command(str(bt/'aapt'),'dump','badging',str(foreign))
            require("package: name='"+JOURNAL+"' versionCode='5'" in badging,'Foreign APK changed package or version')
            write(out/'foreign-identity.json',{'package':JOURNAL,'versionCode':5,'expectedSigner':expected,'actualSigner':foreign_pin,'apkSha256':sha_file(foreign)})
            preflight(serial,adb);adb('shell','input','keyevent','82')
            install(kit/'core.apk','trusted_core');install(foreign,'foreign_journal');r['productExecuted']=True
            launch(JACT);observe('foreign_denied',JOURNAL,'Нет доступа к журналу.')
            launch(ACT);tap(CORE,'Создать локальный профиль');observe('initial_disabled',CORE,'Доступ к журналу отключён.')
            tap(CORE,'Разрешить журнал');observe('foreign_signature_rejected',CORE,'Установите журнал с доверенной подписью.')
            observe('open_disabled',CORE,'Открыть журнал',True)
            launch(JACT);observe('foreign_still_denied',JOURNAL,'Нет доступа к журналу.')
            # Only the intentionally installed foreign test package, on this disposable AVD.
            require(adb('uninstall',JOURNAL).splitlines()[-1]=='Success','Foreign removal failed')
            install(kit/'m01.apk','trusted_journal')
            adb('shell','am','force-stop',CORE);launch(ACT);observe('trusted_still_disabled',CORE,'Доступ к журналу отключён.')
            tap(CORE,'Разрешить журнал');observe('trusted_grant',CORE,'Доступ к журналу разрешён.')
            tap(CORE,'Открыть журнал');observe('trusted_empty',JOURNAL,'Нет записей за этот день.')
        r['status']='PASS'
    except Blocked as e:r['status']='BLOCKED';r['reason']=str(e)
    except Exception as e:r['status']='HARNESS_ERROR';r['reason']=type(e).__name__+': '+str(e)[:300]
    finally:write(out/'report.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    return {'PASS':0,'BLOCKED':3,'HARNESS_ERROR':2}[r['status']]
if __name__=='__main__':raise SystemExit(main())
