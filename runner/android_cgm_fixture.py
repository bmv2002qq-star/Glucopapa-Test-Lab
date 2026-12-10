"""Dedicated hosted emulator only: explicit two-APK TEST adapter round trip."""
import argparse,os,re,time,uuid,json
from pathlib import Path
from xml.etree import ElementTree as ET
from .android_s02 import command,preflight,require,Blocked,sha_file
from .__main__ import write
PKG='org.glukopapa.testlab'
PEER=PKG+'.cgmfixture'
def main():
    p=argparse.ArgumentParser();p.add_argument('--apks',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    r={'scope':'V4_SOURCE_CGM_FIXTURE_ADAPTER','productExecuted':False,'status':'BLOCKED','checks':[]}
    try:
        require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted','Dedicated hosted CI required')
        devices=command('adb','devices').splitlines()[1:];serial=devices[0].split()[0] if len(devices)==1 else ''
        adb=lambda *x:command('adb','-s',serial,*x)
        require(preflight(serial,adb)['avd']=='GP_LAB_DISPOSABLE_CGM_FIXTURE','Wrong emulator')
        names=['testlab-preview.apk','v4-cgm-fixture.apk']
        certs=[];r['apkSha256']={}
        for n in names:
            path=a.apks/n
            sig=command('apksigner','verify','--print-certs',str(path))
            m=re.findall(r'^Signer #\\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})\\s*$',sig,re.M)
            require(len(m)==1,'Expected one signer');certs.append(m[0].lower());r['apkSha256'][n]=sha_file(path)
        require(certs[0]==certs[1],'Mismatched signer')
        require('Success' in adb('install','-t',str(a.apks/names[0])).splitlines(),'LAB install')
        adb('shell','input','keyevent','82')
        require('Status: ok' in adb('shell','am','start','-W','-n',PKG+'/.MainActivity'),'LAB launch')
        remote='/data/local/tmp/lab-cgm-fixture-'+uuid.uuid4().hex+'.xml'
        dims=re.findall(r'(\\d+)x(\\d+)',adb('shell','wm','size'));w,h=map(int,dims[-1])
        def seek(label,click=False,scroll=False):
            end=time.monotonic()+50;raw=''
            while time.monotonic()<end:
                adb('shell','rm','-f',remote);adb('shell','uiautomator','dump',remote);raw=adb('shell','cat',remote)
                for n in ET.fromstring(raw).iter('node'):
                    if n.get('package')!=PKG or label not in (n.get('text'),n.get('content-desc')):continue
                    if click:
                        b=re.fullmatch(r'\\[(\\d+),(\\d+)\\]\\[(\\d+),(\\d+)\\]',n.get('bounds',''))
                        if not b or n.get('enabled')!='true':continue
                        x1,y1,x2,y2=map(int,b.groups())
                        if x2<=x1 or y2<=y1 or (label!='Тестирование' and (y1+y2)//2>h*9//10):continue
                        adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
                    return raw
                if scroll:adb('shell','input','swipe',str(max(8,w//40)),str(h*3//4),str(max(8,w//40)),str(h//3),'450')
                time.sleep(.3)
            (a.out/'last-ui.xml').write_text(raw,encoding='utf-8');raise Blocked('Expected UI: '+label)
        def record(name,raw):
            p=a.out/(name+'.xml');p.write_text(raw,encoding='utf-8');r['checks'].append({'id':name,'status':'PASS','evidence':p.name,'sha256':sha_file(p)})
        seek('Тестирование',True)
        seek('Проверить обмен CGM TEST',True,True)
        record('missing_peer_blocked',seek('BLOCKED: нет допущенного TEST-адаптера или ответ не подтверждён.',scroll=True))
        require('Success' in adb('install','-t',str(a.apks/names[1])).splitlines(),'Peer install')
        require(set(adb('shell','pm','list','packages','-3').splitlines())=={'package:'+PKG,'package:'+PEER},'Unexpected installed package')
        seek('Проверить обмен CGM TEST',True)
        record('actual_adapter_checks',seek('CGM TEST: PASS · 5/5 · рабочая V4 не запускалась.'))
        r['status']='PASS'
    except Blocked as e:r['reason']=str(e)
    except Exception as e:r['status']='HARNESS_ERROR';r['reason']=type(e).__name__+': '+str(e)[:500]
    finally:write(a.out/'report.json',r)
    print(r['status'],r.get('reason',''))
    return {'PASS':0,'BLOCKED':3,'HARNESS_ERROR':2}[r['status']]
if __name__=='__main__':raise SystemExit(main())
