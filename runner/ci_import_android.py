"""Android 16 system document picker round trip using invented CI reports only."""
import argparse,os,re,tempfile,time,uuid,zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from .android_s02 import command,preflight,require,Blocked,sha_file
from .v3_apk_identity import verify,tool
from .v3_admission import CAPABILITIES
from .research_gate import SUITES,summarize
from .__main__ import write

PKG='org.glukopapa.testlab'
PICKERS={'com.android.documentsui','com.google.android.documentsui'}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apk',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    r={'scope':'LAB_ANDROID_CI_IMPORT_SYNTHETIC','status':'BLOCKED','productStatus':'NOT_RUN','fixtureExecuted':False,'checks':[]}
    try:
        require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted','Dedicated hosted CI required')
        require(a.apk.is_file(),'Public preview APK required')
        with zipfile.ZipFile(a.apk) as z:require(z.read('assets/index.html')==Path('app/index.html').read_bytes(),'Preview asset mismatch')
        sig=tool('apksigner','verify','--print-certs',str(a.apk))
        certs=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})\s*$',sig,re.M)
        require(len(certs)==1,'Expected one signer')
        source='a'*40;pin=certs[0].lower()
        m={'schemaVersion':1,'target':'V3','sourceCommit':source,'purpose':'disposable-test-only','syntheticOnly':True,'androidApi':36,'apkSha256':sha_file(a.apk),'certificateSha256':pin,'capabilities':list(CAPABILITIES)}
        r['apkIdentity']=verify(a.apk,m,source,pin,PKG)
        devices=command('adb','devices').splitlines()[1:];serial=devices[0].split()[0] if len(devices)==1 else ''
        adb=lambda *x:command('adb','-s',serial,*x)
        r['device']=preflight(serial,adb)
        require(r['device']['avd']=='GP_LAB_DISPOSABLE_CI_IMPORT','Wrong dedicated AVD')
        preflight(serial,adb)
        require(sha_file(a.apk)==r['apkIdentity']['apkSha256'],'APK changed before installation')
        require('Success' in adb('install','-t',str(a.apk)).splitlines(),'Preview installation failed')
        r['fixtureExecuted']=True
        adb('shell','input','keyevent','82')
        require('Status: ok' in adb('shell','am','start','-W','-n',PKG+'/.MainActivity'),'Preview launch failed')
        remote='/data/local/tmp/lab-ci-import-'+uuid.uuid4().hex+'.xml'
        dims=re.findall(r'(\d+)x(\d+)',adb('shell','wm','size'));require(bool(dims),'Display dimensions unavailable')
        w,h=map(int,dims[-1])
        last=[None]
        def snapshot():
            adb('shell','rm','-f',remote)
            adb('shell','uiautomator','dump',remote)
            raw=adb('shell','cat',remote)
            require(len(raw)<=2_000_000,'Oversized hierarchy')
            root=ET.fromstring(raw);require(root.tag=='hierarchy','Wrong hierarchy')
            last[0]=raw;return root
        def record(ident,raw,**extra):
            name='ui-%02d.xml'%(len(r['checks'])+1);(out/name).write_text(raw,encoding='utf-8')
            r['checks'].append(dict(id=ident,status='PASS',evidence=name,sha256=sha_file(out/name),**extra));write(out/'checkpoint.json',r)
        def tap(n):
            b=re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]',n.get('bounds',''))
            require(b is not None,'Missing bounds')
            x1,y1,x2,y2=map(int,b.groups());require(x2>x1 and y2>y1,'Empty bounds')
            adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
        def seek(packages,labels,click=False,scroll=None,timeout=45,optional=False):
            end=time.monotonic()+timeout
            while time.monotonic()<end:
                try:root=snapshot()
                except Exception:time.sleep(.5);continue
                for n in root.iter('node'):
                    if n.get('package') in packages and any((n.get(k) or '').casefold() in {x.casefold() for x in labels} for k in ('text','content-desc')):
                        if click:
                            b=re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]',n.get('bounds',''))
                            if not b or n.get('enabled')!='true':continue
                            x1,y1,x2,y2=map(int,b.groups())
                            if x2<=x1 or y2<=y1 or (PKG in packages and labels not in (['Отчёт'],['Тестирование'],['Эмулятор'],['Сценарии']) and (y1+y2)//2>h*9//10):continue
                        if click:tap(n)
                        return last[0]
                if scroll:
                    y1,y2=(h*3//4,h//3) if scroll=='down' else (h//3,h*3//4)
                    adb('shell','input','swipe',str(max(8,w//40) if PKG in packages else w//2),str(y1),str(max(8,w//40) if PKG in packages else w//2),str(y2),'450')
                time.sleep(.4)
            if optional:return None
            if last[0]:(out/'last-ui.xml').write_text(last[0],encoding='utf-8')
            raise Blocked('Expected UI label not observed: '+str(labels))
        def app(label,click=False,scroll=None):return seek({PKG},[label],click,scroll)
        def picker_file(name):
            # The DocumentsUI provider may start in Recent or retain Downloads.
            raw=seek(PICKERS,[name],True,timeout=7,optional=True)
            if raw:return raw
            seek(PICKERS,['Show roots','Open navigation drawer','Show navigation drawer'],True,timeout=20)
            seek(PICKERS,['Downloads'],True,timeout=20)
            return seek(PICKERS,[name],True,scroll='down',timeout=40)
        app('Конфигурация')
        app('Тестирование',True)
        app('Android: локальное ядро S02 подключено · V4 не подключена',scroll='down')
        app('Проверить выбранные наборы',True,scroll='down')
        record('native_fixture_summary',app('Офлайн: 1 PASS / 0 FAIL / 8 NOT_RUN. V4: НЕ ЗАПУСКАЛАСЬ.',scroll='down'))
        app('Отчёт',True)
        app('Отчёт внешнего CI',scroll='down')
        with tempfile.TemporaryDirectory(prefix='lab-ci-report-') as td:
            folder=Path(td)
            valid=summarize({key:{'result':'success'} for key in SUITES})
            valid.update(labCommit='a'*40,runId=12345)
            bad=dict(valid,V3Android='PASS')
            for name,data in [('lab_ci_fixture_valid.json',valid),('lab_ci_fixture_bad.json',bad)]:
                path=folder/name;write(path,data)
                # Only our uniquely named synthetic files, on the already verified disposable emulator.
                adb('push',str(path),'/sdcard/Download/'+name)
                adb('shell','am','broadcast','-a','android.intent.action.MEDIA_SCANNER_SCAN_FILE','-d','file:///sdcard/Download/'+name)
            app('Выбрать JSON CI',True,scroll='down')
            record('picker_valid_selection',picker_file('lab_ci_fixture_valid.json'))
            record('valid_claim_visible',app('Импортированный отчёт · PASS · подлинность НЕ проверена',scroll='down'))
            # WebView can expose all dynamically created detail rows as one accessibility node.
            labels=['Run ID: 12345','SHA LAB: '+'a'*40,'SHA V4: '+valid['sourceCommit'],'V3 Android: BLOCKED','M06 численный движок: NOT_VERIFIED','Приёмка продукта: NOT_RUN']+[key+' · success' for key in SUITES]
            raw=last[0];root=ET.fromstring(raw)
            observed=[n.get(k,'') for n in root.iter('node') if n.get('package')==PKG for k in ('text','content-desc')]
            require(''.join(labels) in observed or all(x in observed for x in labels),'Exact grouped CI report values not observed')
            for ident,label in [('v3_still_blocked',labels[3]),('m06_no_engine',labels[4]),('product_not_run',labels[5])]:
                record(ident,raw,expected=label,groupedEvidence=True)
            app('Выбрать JSON CI',True,scroll='up')
            record('picker_invalid_selection',picker_file('lab_ci_fixture_bad.json'))
            record('invalid_claim_rejected',app('Отчёт отклонён: неверный формат или область.',scroll='down'))
            app('Очистить',True,scroll='down')
            record('clear_import',app('Отчёт не загружен.',scroll='down'))
            require(adb('shell','pm','list','packages','-3')=='package:'+PKG,'Unexpected installed package')
            require(not adb('reverse','--list'),'Unexpected reverse tunnel')
        r['status']='PASS'
    except Blocked as e:r['reason']=str(e)
    except Exception as e:r['status']='HARNESS_ERROR';r['reason']=type(e).__name__+': '+str(e)[:500]
    finally:write(out/'report.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    return {'PASS':0,'BLOCKED':3,'HARNESS_ERROR':2}[r['status']]
if __name__=='__main__':raise SystemExit(main())
