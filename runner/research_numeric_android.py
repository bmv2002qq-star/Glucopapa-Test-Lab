"""Independent S09 Android UI probe for isolated public numeric fixtures only."""
import argparse,os,re,tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from .android_s02 import command,preflight,require,Blocked,UI,sha_file
from .research_numeric import source_check,success
from .core import TARGETS
from .__main__ import write

SPECS={
 'm04':('org.glukopapa.v4.lite.research.cobnumeric','NumericCobActivity','М04 · численный тест COB',
 [('Проверить Gamma','Gamma: 2,2731 условных г'),('Проверить Loop','Loop: 3,8986 условных г')],
 ('2,2731','3,8986')),
 'm05':('org.glukopapa.v4.lite.research.iobnumeric','NumericIobActivity','М05 · численный тест IOB',
 [('Проверить эталон','IOB: 0,716882 условных единиц'),('Только базальная запись','IOB: 0,000000 условных единиц')],
 ('условных единиц',))
}
def button_label(root,pkg,expected):
    matches=[]
    for node in root.iter('node'):
        if node.get('package')!=pkg or node.get('clickable')!='true' or node.get('enabled')!='true':continue
        labels=[node.get(k,'') for k in ('text','content-desc')]
        actual=next((x for x in labels if x.casefold()==expected.casefold()),None)
        if actual is not None:matches.append(actual)
    require(len(matches)==1,'Expected exactly one enabled fixture button: '+expected)
    return matches[0]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--module',choices=SPECS,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False);source=a.source.resolve()
    pkg,activity,title,cases,old=SPECS[a.module]
    r={'scope':'INDEPENDENT_ANDROID_RESEARCH_NUMERIC_UI','scenarioId':'S09','module':a.module,'sourceCommit':TARGETS['V4'],'synthetic':True,'status':'BLOCKED','productAcceptance':'NOT_RUN','fixtureExecuted':False,'checks':[]}
    def record(ident,**details):
        r['checks'].append(dict(id=ident,status='PASS',**details));write(out/'checkpoint.json',r)
    try:
        require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted','Dedicated hosted CI required')
        source_check(source)
        with tempfile.TemporaryDirectory(prefix='lab-numeric-android-') as td:
            folder=Path(td);apk=folder/(a.module+'-numeric-fixture.apk')
            log=success(['bash','tests/work-apk/'+a.module+'-fixture/build.sh',folder,'numeric'],source,300)
            (out/'build.log').write_text(log,encoding='utf-8')
            require('PASS isolated '+a.module.upper()+' APK manifest and DEX contain no data or network transport' in log,'Missing build fence')
            bt=Path(os.environ['ANDROID_SDK_ROOT'])/'build-tools/34.0.0'
            cert=command(str(bt/'apksigner'),'verify','--print-certs',str(apk))
            signers=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})\s*$',cert,re.M)
            require(len(signers)==1,'Expected one signer')
            badging=command(str(bt/'aapt'),'dump','badging',str(apk))
            require("package: name='"+pkg+"' versionCode='1'" in badging,'Unexpected package/version')
            manifest=command(str(bt/'aapt'),'dump','xmltree',str(apk),'AndroidManifest.xml')
            require(bool(re.search(r'android:testOnly.*0xffffffff',manifest)),'testOnly required')
            require(not re.search(r'E: (provider|receiver|service|queries|uses-permission)',manifest),'Unexpected manifest surface')
            require('uses-permission' not in command(str(bt/'aapt'),'dump','permissions',str(apk)),'Unexpected permission')
            r['apkIdentity']={'package':pkg,'versionCode':1,'apkSha256':sha_file(apk),'certificateSha256':signers[0].lower(),'testOnly':True}
            record('isolated_apk_identity',buildLogSha256=sha_file(out/'build.log'))
            devices=command('adb','devices').splitlines()[1:];serial=devices[0].split()[0] if len(devices)==1 else ''
            adb=lambda *x:command('adb','-s',serial,*x)
            r['device']=preflight(serial,adb);record('disposable_device',api=36)
            source_check(source);preflight(serial,adb)
            require(sha_file(apk)==r['apkIdentity']['apkSha256'],'APK changed before install')
            require('Success' in adb('install','-t',str(apk)).splitlines(),'Fixture installation failed')
            r['fixtureExecuted']=True
            adb('shell','input','keyevent','82')
            ui=UI(adb,out);ui.launch(pkg+'/.'+activity)
            def observe(ident,label,absent=()):
                name=ui.find(pkg,label);root=ET.parse(out/name).getroot()
                texts=[v for n in root.iter('node') if n.get('package')==pkg for v in (n.get('text',''),n.get('content-desc',''))]
                require(label in texts and not any(x in v for x in absent for v in texts),'Unexpected fixture UI value')
                record(ident,expected=label,actual=label,absent=list(absent),evidence=name,sha256=sha_file(out/name))
                return name
            def press(expected,previous):
                actual=button_label(ET.parse(out/previous).getroot(),pkg,expected)
                name=ui.find(pkg,actual,click=True)
                r.setdefault('actions',[]).append({'expectedButton':expected,'observedButton':actual,'evidence':name,'sha256':sha_file(out/name)})
                write(out/'checkpoint.json',r)
            observe('title',title)
            observe('synthetic_warning','Вымышленный эталон. Не использовать для лечения.')
            previous=observe('initial','Выберите испытание.')
            for i,(button,value) in enumerate(cases):
                press(button,previous);previous=observe('numeric_'+str(i+1),value)
            press('Неполная история',previous)
            observe('missing_history_clears_number','Результат недоступен: история не подтверждена.',old)
            require(adb('shell','pm','list','packages','-3')=='package:'+pkg,'Unexpected installed package')
            record('only_fixture_installed',package=pkg)
            # Hosted AVD is discarded; do not uninstall or clear anything.
        source_check(source);r['status']='PASS'
    except Blocked as e:r['reason']=str(e)
    except Exception as e:r['status']='HARNESS_ERROR';r['reason']=type(e).__name__+': '+str(e)[:400]
    finally:write(out/'report.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    return {'PASS':0,'BLOCKED':3,'HARNESS_ERROR':2}[r['status']]
if __name__=='__main__':raise SystemExit(main())
