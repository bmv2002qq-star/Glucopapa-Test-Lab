"""Re-execute pinned public research-only numerical fixtures, with LAB negative controls.
No patient inputs, treatment output, Android installation or changes to the target repository.
"""
import argparse,os,re,subprocess,tempfile
from pathlib import Path
from .core import TARGETS
from .__main__ import write
from .v3_apk_identity import sha_file

MATH_SHA='1e56d7b058d28b65abd256b8458e3885b674c1d588fa43cd7d1cbb9c7ef2b308'
def run(args,cwd,timeout=180):
    return subprocess.run([str(x) for x in args],cwd=cwd,text=True,capture_output=True,timeout=timeout,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
def need(ok,msg):
    if not ok:raise ValueError(msg)
def success(args,cwd,timeout=180):
    p=run(args,cwd,timeout)
    need(p.returncode==0,'Command failed: '+str(args[0])+' '+(p.stderr or p.stdout)[-500:])
    return p.stdout
def fetch_math(jar,work,download=run):
    # Both endpoints serve the same Maven Central artifact. Never accept a changed digest.
    relative='/maven2/org/apache/commons/commons-math3/3.6.1/commons-math3-3.6.1.jar'
    for host in ('https://repo.maven.apache.org','https://repo1.maven.org'):
        if jar.exists():jar.unlink()
        p=download(['curl','--proto','=https','--fail','--silent','--show-error','--connect-timeout','15','--max-time','60','--retry','1',host+relative,'-o',jar],work,150)
        if p.returncode:continue
        need(jar.is_file() and sha_file(jar)==MATH_SHA,'Pinned dependency mismatch')
        return host
    raise ValueError('Maven Central unavailable from both endpoints')
def source_check(source):
    need(success(['git','rev-parse','HEAD'],source).strip()==TARGETS['V4'],'Wrong pinned target')
    need(not success(['git','status','--porcelain','--untracked-files=all'],source).strip(),'Source checkout not clean')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    r={'scope':'PINNED_PUBLIC_RESEARCH_NUMERIC_HOST','scenarioId':'S09','status':'BLOCKED','sourceCommit':TARGETS['V4'],'synthetic':True,'androidStatus':'NOT_RUN','productAcceptance':'NOT_RUN','checks':[]}
    source=a.source.resolve()
    def record(ident,details):
        r['checks'].append(dict(id=ident,status='PASS',**details));write(out/'checkpoint.json',r)
    try:
        source_check(source)
        with tempfile.TemporaryDirectory(prefix='lab-s09-') as d:
            work=Path(d);jar=work/'commons.jar'
            r['dependencyEndpoint']=fetch_math(jar,work)
            r['dependencySha256']=MATH_SHA
            for name,module,oracle,main,batch,input_name,pattern,error_pattern in [
                ('cob','m04','aggregate_oracle.py','FixtureCobTest','CobBatchReferenceTest','inputs.tsv',r'PASS TC-COB: 104 batch/model results, 364 independent scalar comparisons, max [^;]+; 104 partial-inventory refusals',r'AssertionError: Numerical mismatch in synthetic batch'),
                ('iob','m05','batch_oracle.py','FixtureIobTest','IobBatchReferenceTest','batch.tsv',r'PASS TC-IOB: 48 batch results, 96 independent comparisons, max [^,]+, 96 partial-history refusals',r'AssertionError: [-+0-9.eE]+ vs [-+0-9.eE]+')]:
                base=source/'modules'/module/'research';numeric=base/'numeric'
                # Run pinned upstream dependency fences and tests as a separate LAB run.
                args=['bash',numeric/'run.sh']+([jar] if name=='cob' else [])
                log=success(args,source,240);(out/(name+'-upstream.log')).write_text(log,encoding='utf-8')
                need(re.search(pattern,log) is not None,'Expected numerical denominator missing: '+name)
                record(name+'_upstream_reexecution',{'summary':re.search(pattern,log).group(0)})
                # Independently inject one wrong expected scalar; do not modify product or oracle sources.
                classes=work/(name+'-classes');classes.mkdir()
                files=sorted(numeric.glob('*.java'))
                if name=='iob':files += [base/'java'/x for x in ('SyntheticHistory.java','SyntheticHistoryAdmission.java')]
                cp=str(classes)+(':'+str(jar) if name=='cob' else '')
                success(['javac','-cp',cp,'-d',classes,*files],source)
                fixture=work/(name+'-oracle');success(['python3','-B',numeric/oracle,fixture],source,240)
                expected=fixture/'expected.tsv';original=expected.read_text(encoding='utf-8')
                lines=original.splitlines();need(bool(lines),'Missing expected rows')
                fields=lines[0].split('\t');need(len(fields)>=3,'Unexpected reference layout')
                fields[1]=str(float(fields[1])+1.0)
                lines[0]='\t'.join(fields);negative=fixture/'negative.tsv'
                negative.write_text('\n'.join(lines)+'\n',encoding='utf-8')
                classname='org.glukopapa.v4.lite.research.'+name+'numeric.'+batch
                cmd=['java','-cp',cp,classname,fixture/input_name]
                positive=success(cmd+[expected],source)
                need(re.search(pattern,positive) is not None,'Unmodified oracle comparison failed')
                record(name+'_positive_control',{'summary':re.search(pattern,positive).group(0),'referenceSha256':sha_file(expected)})
                failed=run(cmd+[negative],source)
                need(failed.returncode!=0 and re.search(error_pattern,failed.stderr) is not None,'Wrong oracle not rejected by numerical assertion: '+name)
                record(name+'_negative_control',{'expectedProductComparison':'FAIL','observedProductComparison':'FAIL','modifiedReferenceSha256':sha_file(negative)})
        source_check(source)
        r['status']='PASS'
    except Exception as e:
        r['status']='HARNESS_ERROR';r['reason']=type(e).__name__+': '+str(e)[:600]
    finally:write(out/'report.json',r)
    print(r['status'],r.get('reason',''),flush=True)
    return 0 if r['status']=='PASS' else 2
if __name__=='__main__':raise SystemExit(main())
