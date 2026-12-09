import argparse, json, sys, html, shutil
from pathlib import Path
from .core import VERSION,TARGETS,validate,parse_anchor,generate,check_series,digest

def load(p):
    def pairs(items):
        result={}
        for k,v in items:
            if k in result: raise ValueError('duplicate JSON key: '+k)
            result[k]=v
        return result
    return json.loads(Path(p).read_text(encoding='utf-8'),object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('invalid constant: '+x)))
def write(p,obj): p.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
def main(argv=None):
    ap=argparse.ArgumentParser(description='GlucoPapa Test Lab — offline fixture verification only')
    ap.add_argument('--scenario',required=True); ap.add_argument('--reference',required=True); ap.add_argument('--anchor',required=True); ap.add_argument('--out',required=True); a=ap.parse_args(argv)
    try:
        s=validate(load(a.scenario)); ref=load(a.reference); f=generate(s,parse_anchor(a.anchor)); checks=check_series(f,ref)
        status='FAIL' if any(c['status']=='FAIL' for c in checks) else 'PASS'
        report={'labVersion':VERSION,'scope':'OFFLINE_FIXTURE_ONLY','scenarioId':s['scenarioId'],'scenarioVersion':s['version'],'seed':s['seed'],'scenarioSha256':digest(s),'referenceSha256':digest(ref),'fixtureSha256':digest(f),'plannedProductSha':TARGETS[s['applicableTarget']],'observedProductSha':None,'apkSha256':None,'androidApi':None,'fixtureStatus':status,'productStatus':'BLOCKED','productExecuted':False,'blocker':'Offline fixture command does not execute Android; use runner.android_s02 with verified disposable APKs and emulator','adbAvailable':bool(shutil.which('adb')),'checks':checks,'productAssertions':[{'expected':x,'actual':None,'status':'NOT_RUN','evidence':None} for x in s['expected']]}
        out=Path(a.out); out.mkdir(parents=True,exist_ok=False); write(out/'fixture.json',f); write(out/'report.json',report)
        rows=''.join('<tr>'+''.join('<td>'+html.escape(str(c[k]))+'</td>' for k in ('id','expected','actual','status'))+'</tr>' for c in checks)
        (out/'report.html').write_text('<!doctype html><html lang="ru"><meta charset="utf-8"><title>Test Lab offline</title><style>body{font:16px system-ui;margin:2em}td,th{padding:.5em;border:1px solid #ccc}table{border-collapse:collapse}</style><h1>GlucoPapa Test Lab — офлайн</h1><p>Данные: '+status+' | Android: BLOCKED (не запускался)</p><table><tr><th>Проверка</th><th>Ожидание</th><th>Факт</th><th>Статус</th></tr>'+rows+'</table><pre>'+html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre></html>',encoding='utf-8')
        print(f'fixture={status}; product=BLOCKED; report={out}'); return 1 if status=='FAIL' else 0
    except (ValueError, TypeError, KeyError, OSError) as e:
        print('HARNESS_ERROR: '+str(e),file=sys.stderr); return 2
if __name__=='__main__': sys.exit(main())
