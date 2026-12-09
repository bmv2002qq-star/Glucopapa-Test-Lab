"""Dev20: isolated CGM Android smoke, extracted from Dev18 android_edges.py.
Only synthetic inputs; no clinical decisions. Grouped checks are not full scenario acceptance.
"""
import argparse, re, shutil, time, threading, os, json, uuid
from pathlib import Path
from xml.etree import ElementTree as ET
from .android_s02 import CORE,JOURNAL,ACT,JACT,PKGS,UI,Blocked,HarnessError,command,preflight,require,sha_file,verify_apks,PATH
from .core import VERSION,TARGETS
from .__main__ import load,write
from adapters.http_service import Feed,serve

FRESH='Локальная веб-служба вернула свежую запись. Источник не подтверждён, в журнал не записано.'
REJECT='Локальная веб-служба недоступна или ответ отклонён.'
BUTTON='Проверить веб-службу xDrip (V1/V2)'
EMPTY='Нет записей за этот день.'
PHASES=(('initial','normal',FRESH),('loss','unavailable',REJECT),('empty','empty','Локальная веб-служба ответила, но записей нет.'),('stale','stale','Локальная веб-служба вернула старую запись. Источник не подтверждён.'),('malformed','invalid_json',REJECT),('duplicate','duplicate',REJECT),('conflict','conflict',REJECT),('recovery','normal',FRESH))
CHECKS={i:(CORE,l) for i,m,l in PHASES}|{'journal_empty':(JOURNAL,EMPTY)}
EXITS={'PASS':0,'FAIL':1,'HARNESS_ERROR':2,'BLOCKED':3}

def fixture(stamp):return {'synthetic':True,'unit':'mg/dL','points':[{'timestamp':stamp,'mgdl':126}]}

class RecordedFeed(Feed):
    def __init__(self,stamp):super().__init__(fixture(stamp));self.records=[];self.guard=threading.Lock()
    def response(self,path):
        with self.guard:
            code,body=super().response(path)
            self.records.append({'path':path,'mode':self.mode,'stamp':self.fixture['points'][0]['timestamp'],'http':code,'body':body.decode('ascii')})
            return code,body
    def configure(self,mode,stamp):
        with self.guard:
            self.set_mode(mode)
            with self.lock:self.fixture['points'][0]['timestamp']=stamp
            return len(self.records)
    def snapshot(self):
        with self.guard:return list(self.records)

def read_evidence(out,name,pkg,label):
    if not isinstance(name,str) or not re.fullmatch(r'ui-\d{2,5}\.xml',name):raise ValueError('Invalid UI evidence path')
    p=Path(out)/name
    if p.is_symlink() or not p.is_file() or p.stat().st_size>2_000_000:raise ValueError('Invalid UI evidence file')
    root=ET.fromstring(p.read_bytes())
    if root.tag!='hierarchy' or not any(n.get('package')==pkg and label in (n.get('text'),n.get('content-desc')) for n in root.iter('node')):
        raise ValueError('Missing exact UI observation')
    return sha_file(p)

def save(path,obj):
    path=Path(path);tmp=path.with_name('.'+path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with tmp.open('x',encoding='utf-8') as f:
            json.dump(obj,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)

def validate(report,out,manifest=None,returncode=None):
    status=report['status']
    if report['suite']!='cgm' or report['scope']!='ANDROID_EDGE_SMOKE' or report['labVersion']!=VERSION or report['plannedProductSha']!=TARGETS['V4'] or report['synthetic'] is not True or report['productAcceptance']!='NOT_RUN':raise ValueError('Edge scope mismatch')
    if status not in EXITS or returncode is not None and EXITS[status]!=returncode:raise ValueError('Exit/status mismatch')
    rows=report['assertions'];ids=[r['id'] for r in rows]
    if ids!=list(CHECKS)[:len(ids)]:raise ValueError('Unexpected observation order')
    names=[]
    for r in rows:
        pkg,label=CHECKS[r['id']]
        if r['package']!=pkg or r['expected']!=label or r['actual']!=label or r['status']!='PASS' or r['sha256']!=read_evidence(out,r['evidence'],pkg,label):raise ValueError('Observation mismatch')
        names.append(r['evidence'])
    if len(names)!=len(set(names)):raise ValueError('Reused UI evidence')
    records=report['httpEvidence'];phase_rows=[r for r in rows if r['id']!='journal_empty']
    if len(records)!=len(phase_rows):raise ValueError('Missing phase evidence')
    for (ident,mode,_),r in zip(PHASES,records):
        stamp=r['stamp']
        if type(stamp) is not int or stamp<946684800000 or r['path']!=PATH or r['mode']!=mode:raise ValueError('Wrong phase request')
        f=Feed(fixture(stamp));f.set_mode(mode);code,body=f.response(PATH)
        if r['http']!=code or r['body']!=body.decode('ascii'):raise ValueError('Unexpected phase response')
    if status=='PASS':
        if ids!=list(CHECKS) or report['productExecuted'] is not True or report['manifestProductSha']!=TARGETS['V4']:raise ValueError('Incomplete edge proof')
        if manifest is not None and report['apkIdentity']!={r:dict(manifest['components'][r],package=pkg) for r,pkg in PKGS.items()}:raise ValueError('APK identity mismatch')
    return status

class EdgeProbe:
    def __init__(self,adb,out,report):self.adb=adb;self.out=out;self.r=report;self.ui=UI(adb,out)
    def tap(self,pkg,label):return self.ui.find(pkg,label,click=True)
    def expect(self,pkg,label):return self.ui.find(pkg,label)
    def restart(self,pkg,act):self.adb('shell','am','force-stop',pkg);self.ui.launch(act)
    def observation(self,ident):
        pkg,label=CHECKS[ident];name=self.expect(pkg,label)
        return {'id':ident,'package':pkg,'expected':label,'actual':label,'status':'PASS','evidence':name,'sha256':read_evidence(self.out,name,pkg,label)}
    def observe(self,ident):
        self.r['assertions'].append(self.observation(ident))
        save(self.out/'checkpoint.json',self.r)
    def cgm(self):
        self.ui.launch(ACT)
        for label in ('Создать локальный профиль','Разрешить журнал'):self.tap(CORE,label)
        feed=RecordedFeed(int(time.time()*1000)-10000)
        with serve(feed):
            self.adb('reverse','tcp:17580','tcp:17580')
            try:
                for ident,mode,_ in PHASES:
                    self.restart(CORE,ACT);self.tap(CORE,'Состояние источника xDrip')
                    start=feed.configure(mode,int(time.time()*1000)-10000)
                    self.tap(CORE,BUTTON);row=self.observation(ident)
                    records=feed.snapshot()
                    if len(records)!=start+1 or records[-1]['path']!=PATH or records[-1]['mode']!=mode:raise HarnessError('Expected exactly one new diagnostic request')
                    self.r['assertions'].append(row);self.r['httpEvidence'].append(records[-1]);save(self.out/'checkpoint.json',self.r)
                self.ui.launch(JACT);self.observe('journal_empty')
            finally:self.adb('reverse','--remove','tcp:17580')

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--suite',choices=('cgm',),required=True);p.add_argument('--serial',required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--apks',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--execute-disposable',action='store_true');a=p.parse_args(argv)
    a.out.mkdir(parents=True,exist_ok=False);r={'suite':a.suite,'scope':'ANDROID_EDGE_SMOKE','labVersion':VERSION,'synthetic':True,'plannedProductSha':TARGETS['V4'],'manifestProductSha':None,'productAcceptance':'NOT_RUN','status':'BLOCKED','productExecuted':False,'assertions':[],'httpEvidence':[],'apkIdentity':None,'device':None,'cleanup':'Discard dedicated AVD; never resume device mutations'}
    adb=lambda *x:command('adb','-s',a.serial,*x)
    try:
        require(bool(shutil.which('adb')),'ADB not available');r['device']=preflight(a.serial,adb);manifest=load(a.manifest);r['apkIdentity']=verify_apks(manifest,a.apks);require(a.execute_disposable,'Execution not requested');preflight(a.serial,adb)
        for role in PKGS:
            apk=a.apks/(role+'.apk');require(sha_file(apk)==r['apkIdentity'][role]['apkSha256'],'APK changed after verification')
            if adb('install',str(apk)).splitlines()[-1]!='Success':raise HarnessError('Install failed')
        r['productExecuted']=True;r['manifestProductSha']=TARGETS['V4'];EdgeProbe(adb,a.out,r).cgm();r['status']='PASS';validate(r,a.out,manifest,0)
    except Blocked as e:r['status']='BLOCKED';r['reason']=str(e)
    except (HarnessError,OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,ET.ParseError) as e:r['status']='HARNESS_ERROR';r['reason']=str(e)
    finally:write(a.out/'report.json',r)
    print(r['status'],r.get('reason',''));return EXITS[r['status']]
if __name__=='__main__':raise SystemExit(main())
