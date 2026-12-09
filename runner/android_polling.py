"""Independent V4 opt-in polling smoke; synthetic loopback and disposable API36 only."""
import argparse, datetime, re, shutil, time
from pathlib import Path
from xml.etree import ElementTree as ET
from .android_s02 import CORE,JOURNAL,ACT,JACT,PKGS,UI,Blocked,HarnessError,command,preflight,require,sha_file,verify_apks,PATH
from .android_edges import RecordedFeed,read_evidence
from .core import VERSION,TARGETS
from .__main__ import load,write
from adapters.http_service import serve

EXITS={'PASS':0,'FAIL':1,'HARNESS_ERROR':2,'BLOCKED':3}
CONFLICT='Несовпадающие показания с одинаковым временем. Просмотр отклонён.'
INITIAL='Проверка ещё не выполнена.'
EMPTY='Нет записей за этот день.'
WARNING='Источник не подтверждён. Только просмотр, без записи или расчёта доз.'

class PollFeed(RecordedFeed):
    def configure_value(self,value,stamp):
        with self.guard:
            with self.lock:
                self.fixture['points'][0].update(mgdl=value,timestamp=stamp)
            return len(self.records)

def label(value,stamp):
    clock=datetime.datetime.fromtimestamp(stamp/1000,datetime.timezone.utc).strftime('%H:%M:%S')
    return f'Веб-служба: {value} mg/dL · {clock} UTC\n'+WARNING

def expected(r):
    stamps=r['stamps']
    return [('initial_live',CORE,label(126,stamps[0])) if stamps else None,
            ('changed_live',CORE,label(132,stamps[1])) if len(stamps)>1 else None,
            ('conflict',CORE,CONFLICT),('stopped',CORE,INITIAL),('journal_empty',JOURNAL,EMPTY)]

def validate(r,out,manifest,exitcode):
    status=r['status']
    if EXITS[status]!=exitcode or r['scope']!='ANDROID_POLLING_SMOKE' or r['synthetic'] is not True or r['plannedProductSha']!=TARGETS['V4'] or r['productAcceptance']!='NOT_RUN':raise ValueError('Scope/exit mismatch')
    rows=r['assertions'];want=expected(r);names=[]
    if len(rows)>len(want):raise ValueError('Unexpected observations')
    for row,exp in zip(rows,want):
        if exp is None or (row['id'],row['package'],row['actual'],row['expected'],row['status'])!=(*exp,exp[2],'PASS'):raise ValueError('Unexpected observation')
        name=row['evidence']
        if read_evidence(out,name,exp[1],exp[2])!=row['sha256']:raise ValueError('Evidence hash mismatch')
        names.append(name)
    if len(names)!=len(set(names)):raise ValueError('Reused evidence')
    if status=='PASS':
        if len(rows)!=5 or r['productExecuted'] is not True or len(r['stamps'])!=2 or r['stamps'][0]>=r['stamps'][1]:raise ValueError('Incomplete polling proof')
        if r['apkIdentity']!={k:dict(manifest['components'][k],package=p) for k,p in PKGS.items()}:raise ValueError('APK mismatch')
        records=load(Path(out)/'http.json')
        if records!=r['httpEvidence'] or len(records)<3 or not all(x['path']==PATH and x['http']==200 for x in records):raise ValueError('HTTP mismatch')
        import json
        samples=[(json.loads(x['body'])[0]['sgv'],json.loads(x['body'])[0]['date']) for x in records]
        first,second=r['stamps']; need=[(126,first),(132,second),(133,second)]
        pos=0
        for sample in samples:
            if pos<len(need) and sample==need[pos]:pos+=1
        if pos!=len(need):raise ValueError('Missing ordered transport changes')
        stop=r['stopEvidence']
        if stop['after']!=stop['before'] or stop['after']!=len(records) or stop['waitSeconds']<17:raise ValueError('Polling did not stay stopped')
    return status

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--serial',required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--apks',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--execute-disposable',action='store_true');a=p.parse_args(argv)
    a.out.mkdir(parents=True,exist_ok=False);r={'scope':'ANDROID_POLLING_SMOKE','labVersion':VERSION,'synthetic':True,'plannedProductSha':TARGETS['V4'],'productAcceptance':'NOT_RUN','status':'BLOCKED','productExecuted':False,'assertions':[],'stamps':[],'httpEvidence':[],'apkIdentity':None,'device':None}
    adb=lambda *x:command('adb','-s',a.serial,*x)
    try:
        require(bool(shutil.which('adb')),'ADB not available');r['device']=preflight(a.serial,adb);manifest=load(a.manifest);r['apkIdentity']=verify_apks(manifest,a.apks);require(a.execute_disposable,'Execution not requested');preflight(a.serial,adb)
        for role in PKGS:
            apk=a.apks/(role+'.apk');require(sha_file(apk)==r['apkIdentity'][role]['apkSha256'],'APK changed after verification')
            if adb('install',str(apk)).splitlines()[-1]!='Success':raise HarnessError('Install failed')
        r['productExecuted']=True;ui=UI(adb,a.out)
        def tap(pkg,text):return ui.find(pkg,text,True)
        def observe(ident,pkg,text):
            name=ui.find(pkg,text,scroll=True)
            r['assertions'].append({'id':ident,'package':pkg,'expected':text,'actual':text,'status':'PASS','evidence':name,'sha256':read_evidence(a.out,name,pkg,text)})
            write(a.out/'checkpoint.json',r)
        ui.launch(ACT)
        for text in ('Создать локальный профиль','Разрешить журнал'):tap(CORE,text)
        tap(CORE,'Состояние источника xDrip')
        tap(CORE,'Время: местное · ревизия 0');ui.find(CORE,'Время: UTC · ревизия 1')
        stamp=int(time.time())*1000-10000;feed=PollFeed(stamp)
        with serve(feed):
            adb('reverse','tcp:17580','tcp:17580')
            try:
                stamp=int(time.time())*1000-10000;feed.configure_value(126,stamp);r['stamps'].append(stamp)
                tap(CORE,'Включить просмотр как в V2')
                observe('initial_live',CORE,label(126,stamp))
                next_stamp=max(stamp+1000,int(time.time())*1000-1000)
                feed.configure_value(132,next_stamp);r['stamps'].append(next_stamp)
                observe('changed_live',CORE,label(132,next_stamp))
                feed.configure_value(133,next_stamp);observe('conflict',CORE,CONFLICT)
                tap(CORE,'Остановить просмотр V2');observe('stopped',CORE,INITIAL)
                before=len(feed.snapshot());start=time.monotonic();time.sleep(17);after=len(feed.snapshot())
                r['stopEvidence']={'before':before,'after':after,'waitSeconds':time.monotonic()-start}
                r['httpEvidence']=feed.snapshot();write(a.out/'http.json',r['httpEvidence'])
                if before!=after:raise HarnessError('Requests after stop')
                ui.launch(JACT);observe('journal_empty',JOURNAL,EMPTY)
            finally:adb('reverse','--remove','tcp:17580')
        r['status']='PASS';validate(r,a.out,manifest,0)
    except Blocked as e:r['status']='BLOCKED';r['reason']=str(e)
    except (HarnessError,OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,ET.ParseError) as e:r['status']='HARNESS_ERROR';r['reason']=str(e)
    finally:write(a.out/'report.json',r)
    print(r['status'],r.get('reason',''));return EXITS[r['status']]
if __name__=='__main__':raise SystemExit(main())
