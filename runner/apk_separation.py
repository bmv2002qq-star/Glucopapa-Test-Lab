"""S10 static separation audit of the exact disposable technical V4 kit, not a production release."""
import argparse, os, re, tempfile, zipfile
from pathlib import Path
from .ci_independent import build_kit,pinned_source,discard_generated_bytecode
from .android_s02 import command,require,verify_apks,sha_file,Blocked,PKGS
from .core import TARGETS,VERSION
from .__main__ import write

FORBIDDEN=(b'Lorg/glukopapa/lab/',b'Lorg/glucopapa/lab/',b'Lorg/glukopapa/testlab/',b'Lcom/eveningoutpost/dexdrip/',b'GP_LAB_DISPOSABLE_',b'FixtureLabMeal',b'FixtureLabPlan',b'FixtureLabRecordedShot')
ASSET=re.compile(r'(^|/)(fixture|synthetic|testdata|demo|scenarios|lab)([._/-]|$)',re.I)
DEX=re.compile(r'classes[0-9]*\.dex')

def inspect(apk,role,bt):
    aapt=bt/'aapt'
    badging=command(str(aapt),'dump','badging',str(apk))
    manifest=command(str(aapt),'dump','xmltree',str(apk),'AndroidManifest.xml')
    require("package: name='"+PKGS[role]+"'" in badging,'Package identity mismatch')
    require('E: instrumentation' not in manifest,'Instrumentation declaration')
    require('application-debuggable' not in badging,'Debuggable application')
    with zipfile.ZipFile(apk) as z:
        names=z.namelist()
        require(len(names)==len(set(names)),'Repeated ZIP entries')
        dex=[n for n in names if DEX.fullmatch(n)]
        require(bool(dex),'No runtime DEX')
        assets=[n for n in names if n.startswith(('assets/','res/raw/'))]
        bad_assets=[n for n in assets if ASSET.search(n) or n.lower().endswith(('.apk','.dex','.jar','.class','.db','.sqlite','.sqlite3'))]
        matches=[]
        for name in dex:
            data=z.read(name)
            matches.extend({'dex':name,'marker':m.decode()} for m in FORBIDDEN if m in data)
        require(not bad_assets and not matches,'Lab/simulator marker or embedded fixture detected')
    return {'role':role,'package':PKGS[role],'apkSha256':sha_file(apk),'dexEntries':dex,'assetNames':assets,'forbiddenAssetMatches':bad_assets,'forbiddenDexMatches':matches,'instrumentation':False,'debuggable':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    r={'scope':'STATIC_TECHNICAL_KIT_SEPARATION','scenarioId':'S10','labVersion':VERSION,'status':'BLOCKED','productAcceptance':'NOT_RUN','productExecuted':False,'synthetic':True,'sourceCommit':None,'checks':[],'limitations':'Known marker scan of fresh disposable technical APKs; not a production APK audit or proof of absence of all possible test code.'}
    try:
        require(os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted','GitHub-hosted CI required')
        source=a.source.resolve();r['sourceCommit']=pinned_source(source)
        sdk=Path(os.environ['ANDROID_SDK_ROOT']);java=Path(os.environ['JAVA_HOME']);bt=sdk/'build-tools/34.0.0'
        with tempfile.TemporaryDirectory(prefix='lab-separation-') as td:
            kit,_,manifest=build_kit(source,Path(td),sdk,java)
            discard_generated_bytecode(source);pinned_source(source)
            identity=verify_apks(manifest,kit,run=lambda t,*x:command(str(bt/t),*x))
            write(out/'apk-identity.json',identity)
            for role in PKGS:
                observed=inspect(kit/(role+'.apk'),role,bt)
                require(observed['apkSha256']==identity[role]['apkSha256'],'Different APK')
                filename=role+'-inspection.json';write(out/filename,observed)
                r['checks'].append({'id':role+'_separation','status':'PASS','evidence':filename,'expected':'No listed lab or fixture markers, debug or instrumentation','actual':'No listed lab or fixture markers, debug or instrumentation'})
                write(out/'checkpoint.json',r)
        r['status']='PASS'
    except Blocked as e:r['status']='BLOCKED';r['reason']=str(e)
    except Exception as e:r['status']='HARNESS_ERROR';r['reason']=type(e).__name__+': '+str(e)[:300]
    finally:write(out/'report.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    return {'PASS':0,'BLOCKED':3,'HARNESS_ERROR':2}[r['status']]
if __name__=='__main__':raise SystemExit(main())
