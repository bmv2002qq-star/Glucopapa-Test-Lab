"""S02: explicit disposable API36 only. No physical devices, no real CGM, no dose operations."""
import argparse, datetime, hashlib, json, pathlib, re, shutil, subprocess, time, uuid
from xml.etree import ElementTree as ET
from adapters.http_service import Feed, serve
from .core import TARGETS, VERSION, digest
from .__main__ import load, write

PKGS={r:'org.glukopapa.v4.lite.'+r for r in ('core','m01','m02','m03')}
CORE=PKGS['core']; JOURNAL=PKGS['m01']
ACT=CORE+'/org.glukopapa.v4.lite.working.WorkCoreActivity'
JACT=JOURNAL+'/.WorkJournalActivity'
PATH='/sgv.json?count=1'
class Blocked(Exception): pass
class HarnessError(Exception): pass

def command(*args):
    try: r=subprocess.run(args,capture_output=True,text=True,timeout=45,check=False)
    except (OSError,subprocess.TimeoutExpired) as e: raise HarnessError(str(e)) from e
    if r.returncode: raise HarnessError(f'{args[0]} failed ({r.returncode}): {r.stderr[:300]}')
    return r.stdout.strip()

def require(condition, message):
    if not condition: raise Blocked(message)

def preflight(serial, adb, host=command):
    require(bool(re.fullmatch(r'emulator-\d{4,5}',serial)), 'Explicit emulator serial required')
    devices=[x.split() for x in host('adb','devices').splitlines()[1:] if x.strip()]
    require(devices==[[serial,'device']], 'Exactly one online emulator and no other device required')
    require(adb('shell','getprop','ro.kernel.qemu')=='1','Not an emulator')
    require(adb('shell','getprop','ro.build.version.sdk')=='36','API 36 required')
    require(adb('shell','getprop','sys.boot_completed')=='1','Android not booted')
    name=adb('emu','avd','name').splitlines()[0]
    require(bool(re.fullmatch(r'GP_LAB_DISPOSABLE_[A-Za-z0-9_-]+',name)), 'Dedicated AVD name GP_LAB_DISPOSABLE_* required')
    require(not adb('shell','pm','list','packages','-3'), 'Existing third-party packages: refusing to touch device')
    users=adb('shell','pm','list','users')
    require(re.findall(r'UserInfo\{(\d+):',users)==['0'],'Exactly one Android user required')
    require(not adb('reverse','--list'), 'Existing reverse mappings: refusing')
    return {'serial':serial,'avd':name,'api':36}

def sha_file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def verify_apks(manifest, directory, run=command):
    require(manifest.get('declaredSourceCommit')==TARGETS['V4'],'Expected pinned V4 commit')
    require(manifest.get('purpose')=='disposable-test-only','Test-only APK manifest required')
    require(set(manifest.get('components',{}))==set(PKGS),'Exactly four APK roles required')
    result={}
    for role,pkg in PKGS.items():
        p=directory/(role+'.apk'); item=manifest['components'][role]
        require(p.is_file(),f'Missing {role}.apk')
        actual=sha_file(p)
        require(actual==item.get('apkSha256'),f'APK hash mismatch: {role}')
        cert=run('apksigner','verify','--print-certs',str(p))
        signers=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})\s*$',cert,re.M)
        require(len(signers)==1 and signers[0].lower()==item.get('certificateSha256'),f'Signer mismatch: {role}')
        badging=run('aapt','dump','badging',str(p))
        m=re.search(r"^package: name='([^']+)' versionCode='(\d+)'",badging,re.M)
        require(m is not None and m[1]==pkg and int(m[2])==item.get('versionCode'),f'Package/version mismatch: {role}')
        result[role]={'package':pkg,'apkSha256':actual,'certificateSha256':signers[0].lower(),'versionCode':int(m[2])}
    return result

class UI:
    def __init__(self,adb,out): self.adb=adb; self.out=out; self.n=0; self.remote='/data/local/tmp/gp-lab-'+uuid.uuid4().hex+'.xml'
    def launch(self,component):
        if 'Status: ok' not in self.adb('shell','am','start','-W','-n',component): raise HarnessError('Activity launch unsuccessful')
    def find(self,pkg,label,click=False,scroll=False):
        end=time.monotonic()+35; last=None
        while time.monotonic()<end:
            self.adb('shell','rm','-f',self.remote)
            self.adb('shell','uiautomator','dump',self.remote)
            xml=self.adb('shell','cat',self.remote)
            try: root=ET.fromstring(xml)
            except ET.ParseError: raise HarnessError('Malformed UI hierarchy')
            last=xml
            for n in root.iter('node'):
                if n.get('package')==pkg and label in (n.get('text'),n.get('content-desc')):
                    self.n+=1; name=f'ui-{self.n:02d}.xml'; (self.out/name).write_text(xml,encoding='utf-8')
                    if click:
                        bounds=re.findall(r'\d+',n.get('bounds',''))
                        if len(bounds)!=4 or n.get('clickable')!='true' or n.get('enabled')!='true': raise HarnessError('Expected control not clickable')
                        x1,y1,x2,y2=map(int,bounds)
                        if x1>=x2 or y1>=y2: raise HarnessError('Empty bounds')
                        self.adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
                    return name
            if scroll:
                dims=re.findall(r'(\d+)x(\d+)',self.adb('shell','wm','size'))
                if not dims: raise HarnessError('Unknown screen size')
                w,h=map(int,dims[-1]); self.adb('shell','input','swipe',str(w//2),str(h*3//4),str(w//2),str(h//2),'320')
            time.sleep(.3)
        if last: (self.out/'last-ui.xml').write_text(last,encoding='utf-8')
        raise Blocked('Expected UI state not observed: '+label+'; investigate route or UI evidence')

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--serial',required=True);p.add_argument('--manifest',type=pathlib.Path);p.add_argument('--apks',type=pathlib.Path);p.add_argument('--out',required=True,type=pathlib.Path);p.add_argument('--execute-disposable',action='store_true');p.add_argument('--negative-control',action='store_true');a=p.parse_args(argv)
    a.out.mkdir(parents=True,exist_ok=False)
    report={'labVersion':VERSION,'scenarioId':'S02','scope':'ANDROID','plannedProductSha':TARGETS['V4'],'observedProductSha':None,'productStatus':'BLOCKED','productExecuted':False,'assertions':[],'apkIdentity':None,'device':None,'cleanup':'Discard dedicated AVD after run; no automatic uninstall'}
    report['negativeControl']=a.negative_control
    adb=lambda *x: command('adb','-s',a.serial,*x)
    mapped=False
    try:
        require(bool(shutil.which('adb')),'ADB not available')
        report['device']=preflight(a.serial,adb)
        require(a.manifest is not None and a.apks is not None,'Verified test APKs and pinned manifest required')
        report['manifestSha256']=sha_file(a.manifest)
        report['apkIdentity']=verify_apks(load(a.manifest),a.apks)
        require(a.execute_disposable,'Read-only preflight finished; execution not requested')
        # Recheck immediately before first device mutation. No -r, no uninstall, no data clearing.
        preflight(a.serial,adb)
        measured=int(time.time())*1000-10000
        fixture={'synthetic':True,'unit':'mg/dL','points':[{'timestamp':measured,'mgdl':126}]}
        feed=Feed(fixture); write(a.out/'fixture.json',fixture);report['fixtureSha256']=digest(fixture)
        def observe(id,expected,actual,evidence):
            report['assertions'].append({'id':id,'expected':expected,'actual':actual,'status':'PASS' if expected==actual else 'FAIL','evidence':evidence})
        with serve(feed):
            adb('reverse','tcp:17580','tcp:17580'); mapped=True
            try:
                for role in PKGS:
                    require(sha_file(a.apks/(role+'.apk'))==report['apkIdentity'][role]['apkSha256'],'APK changed after verification')
                    if adb('install',str(a.apks/(role+'.apk'))).splitlines()[-1]!='Success': raise HarnessError('Install failed')
                # Refresh the single sample after potentially slow APK installs.
                measured=int(time.time())*1000-10000
                with feed.lock: feed.fixture['points'][0]['timestamp']=measured
                write(a.out/'fixture.json',feed.fixture);report['fixtureSha256']=digest(feed.fixture)
                report['productExecuted']=True
                ui=UI(adb,a.out); ui.launch(ACT)
                for label in ('Создать локальный профиль','Разрешить журнал'): ui.find(CORE,label,True)
                ui.launch(JACT); ui.find(JOURNAL,'Нет записей за этот день.')
                ui.launch(ACT); ui.find(CORE,'Состояние источника xDrip',True)
                measured=int(time.time())*1000-10000
                with feed.lock: feed.fixture['points'][0]['timestamp']=measured
                write(a.out/'fixture.json',feed.fixture);report['fixtureSha256']=digest(feed.fixture)
                ui.find(CORE,'Проверить веб-службу xDrip (V1/V2)',True)
                label='Локальная веб-служба вернула свежую запись. Источник не подтверждён, в журнал не записано.'
                ev=ui.find(CORE,label);observe('source_unconfirmed',label,label,ev)
                if feed.requests!=[PATH]: raise Blocked('Unexpected diagnostic request pattern: '+str(feed.requests))
                ui.find(CORE,'Время: местное · ревизия 0',True); ui.find(CORE,'Время: UTC · ревизия 1')
                adb('shell','input','keyevent','KEYCODE_BACK'); ui.find(CORE,'Состояние источника xDrip',True)
                ui.find(CORE,'Время: UTC · ревизия 1')
                ui.find(CORE,'Включить просмотр как в V2',True)
                expected='Веб-служба: 126 mg/dL · '+datetime.datetime.fromtimestamp(measured/1000,datetime.timezone.utc).strftime('%H:%M:%S')+' UTC\nИсточник не подтверждён. Только просмотр, без записи или расчёта доз.'
                ev=ui.find(CORE,expected,scroll=True)
                root=ET.parse(a.out/ev).getroot()
                matches=[v for n in root.iter('node') if n.get('package')==CORE for v in (n.get('text'),n.get('content-desc')) if v==expected]
                if not matches: raise HarnessError('Observed UI evidence missing')
                actual=matches[0]
                comparison=expected.replace('126 mg/dL','127 mg/dL',1) if a.negative_control else expected
                observe('exact_value_and_time',comparison,actual,ev)
                ui.launch(JACT); label='Нет записей за этот день.';ev=ui.find(JOURNAL,label);observe('empty_journal',label,label,ev)
                report['requests']=list(feed.requests);write(a.out/'requests.json',report['requests'])
                observe('latest_requests',True,len(feed.requests)>=2 and all(x==PATH for x in feed.requests),'requests.json')
                report['productStatus']='PASS' if all(x['status']=='PASS' for x in report['assertions']) else 'FAIL'
            finally:
                if mapped:
                    adb('reverse','--remove','tcp:17580');mapped=False
    except Blocked as e: report['productStatus']='BLOCKED';report['reason']=str(e)
    except (HarnessError,OSError,ValueError,TypeError,KeyError,IndexError) as e: report['productStatus']='HARNESS_ERROR';report['reason']=str(e)
    finally:
        if mapped:
            report['productStatus']='HARNESS_ERROR'; report['reason']='Reverse cleanup failed; discard AVD before further use'
        for id in ('source_unconfirmed','exact_value_and_time','empty_journal','latest_requests'):
            if not any(x['id']==id for x in report['assertions']): report['assertions'].append({'id':id,'status':'NOT_RUN','actual':None,'evidence':None})
        write(a.out/'report.json',report)
    print(report['productStatus'],report.get('reason',''),a.out)
    return {'PASS':0,'FAIL':1,'HARNESS_ERROR':2,'BLOCKED':3}[report['productStatus']]
if __name__=='__main__': raise SystemExit(main())
