"""Independent HTTP fixture checks. Never connects to Android or a medical device."""
import argparse, hashlib, json, urllib.request, urllib.error
from pathlib import Path
from adapters.http_service import Feed, serve
from .core import VERSION, TARGETS
from .__main__ import load, write

ROOT=Path(__file__).resolve().parents[1]
ANCHOR=1767225600000  # 2026-01-01T00:00:00Z; deliberately fixed synthetic clock
PATH1='/sgv.json?count=1'
PATH288='/sgv.json?count=288'

def fixture():
    return {'synthetic':True,'unit':'mg/dL','anchorUtcMs':ANCHOR,'events':[],
            'points':[{'timestamp':ANCHOR-(288-i)*300000,'mgdl':126 if i==287 else 108} for i in range(288)]}

def observe(code, body):
    result={'http':code,'json':False,'count':None,'latest':None,'oldest':None,'uniqueDates':None,'descending':None,'allIntegerSgv':None,'duplicateKind':None}
    try: rows=json.loads(body)
    except (UnicodeError,ValueError): return result
    result['json']=True
    if not isinstance(rows,list): return result
    result['count']=len(rows)
    if not rows: return result
    if not all(isinstance(r,dict) and type(r.get('date')) is int and isinstance(r.get('sgv'),(int,float)) and r.get('type')=='sgv' for r in rows): return result
    dates=[r['date'] for r in rows]; groups={}
    for r in rows: groups.setdefault(r['date'],[]).append(r['sgv'])
    duplicate=[v for v in groups.values() if len(v)>1]
    result.update(latest=rows[0],oldest=rows[-1],uniqueDates=len(groups),descending=dates==sorted(dates,reverse=True),allIntegerSgv=all(type(r['sgv']) is int for r in rows),duplicateKind='conflict' if any(len(set(v))>1 for v in duplicate) else 'duplicate' if duplicate else 'none')
    return result

def fetch(port,path):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f'http://127.0.0.1:{port}{path}',timeout=3) as response: return response.status,response.read(262145)
    except urllib.error.HTTPError as e: return e.code,e.read(262145)

def run(out, reference=None):
    ref=load(ROOT/'reference/transport-v1.json') if reference is None else reference
    if not isinstance(ref,list) or not ref: raise ValueError('reference list required')
    ids=[x['id'] for x in ref]
    if len(set(ids))!=len(ids) or any(not isinstance(x,str) or not x.replace('-','').isalnum() for x in ids): raise ValueError('invalid case IDs')
    if any(set(x)!={'id','mode','path','expected'} or x['mode'] not in Feed.MODES or x['path'] not in (PATH1,PATH288,'/unsupported') or not isinstance(x['expected'],dict) or not x['expected'] for x in ref): raise ValueError('invalid reference case')
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    feed=Feed(fixture()); results=[]
    report={'scope':'LOCAL_HTTP_TRANSPORT_ONLY','labVersion':VERSION,'plannedProductSha':TARGETS['V4'],'productStatus':'NOT_RUN','productExecuted':False,'androidApi':None,'cases':results,'status':'HARNESS_ERROR'}
    from .core import digest
    report['referenceSha256']=digest(ref)
    try:
        with serve(feed,0) as port:
            for case in ref:
                feed.set_mode(case['mode']);code,body=fetch(port,case['path']);actual=observe(code,body)
                expected=case['expected']
                if not set(expected)<=set(actual): raise ValueError('unknown observation')
                name=case['id']+'.body';(out/name).write_bytes(body)
                checks=[{'key':k,'expected':v,'actual':actual[k],'status':'PASS' if type(v)==type(actual[k]) and v==actual[k] else 'FAIL'} for k,v in expected.items()]
                results.append({'id':case['id'],'mode':case['mode'],'path':case['path'],'http':code,'body':name,'bodySha256':hashlib.sha256(body).hexdigest(),'checks':checks,'status':'PASS' if all(c['status']=='PASS' for c in checks) else 'FAIL'})
        report['status']='PASS' if all(c['status']=='PASS' for c in results) else 'FAIL'
    except (OSError,ValueError,KeyError) as e: report['reason']=str(e)
    write(out/'report.json',report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);a=p.parse_args()
    report=run(a.out);print(report['status'],len(report['cases']),'HTTP cases; Android NOT_RUN')
    return {'PASS':0,'FAIL':1,'HARNESS_ERROR':2}[report['status']]
if __name__=='__main__': raise SystemExit(main())
