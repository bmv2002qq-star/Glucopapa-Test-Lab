"""Re-run pinned M06 synthetic input contract tests, not a calculator or treatment engine."""
import argparse,tempfile
from pathlib import Path
from .research_numeric import source_check,success
from .core import TARGETS
from .__main__ import write
from .v3_apk_identity import sha_file

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False);source=a.source.resolve()
    r={'scope':'PINNED_M06_SYNTHETIC_INPUT_CONTRACT_HOST','sourceCommit':TARGETS['V4'],'synthetic':True,'status':'HARNESS_ERROR','numericalEngine':'NOT_VERIFIED','TC_CALC':'NOT_RUN','androidStatus':'NOT_RUN','productAcceptance':'NOT_RUN','checks':[]}
    def record(ident,log):
        name=ident+'.log';(out/name).write_text(log,encoding='utf-8')
        r['checks'].append({'id':ident,'status':'PASS','evidence':name,'sha256':sha_file(out/name)})
        write(out/'checkpoint.json',r)
    try:
        source_check(source)
        for ident,script in [('contract','run.sh'),('meal','run-meal-input.sh'),('cob','run-cob-input.sh')]:
            record(ident,success(['bash','tests/m06-research/'+script],source))
        with tempfile.TemporaryDirectory(prefix='lab-m06-') as td:
            for ident,clazz,extra in [('cgm','SyntheticCgmInput',['core/cgm/src/main/java/org/glukopapa/v4/lite/cgm/CgmIntake.java']),('settings','SyntheticSettingsInput',[])]:
                dest=Path(td)/ident;dest.mkdir()
                files=['contracts/src/main/java/org/glukopapa/v4/lite/contract/ResultStamp.java',*extra]+['modules/m06/research/java/'+x+'.java' for x in ('SyntheticInputGate','SyntheticCalcContract',clazz)]+['tests/m06-research/'+clazz+'Test.java']
                success(['javac','--release','17','-d',dest,*files],source)
                record(ident,success(['java','-cp',dest,'org.glukopapa.v4.lite.research.calc.'+clazz+'Test'],source))
        source_check(source)
        r['status']='PASS'
    except Exception as e:r['reason']=type(e).__name__+': '+str(e)[:500]
    finally:write(out/'report.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    return 0 if r['status']=='PASS' else 2
if __name__=='__main__':raise SystemExit(main())
