"""Authenticated archive re-audit of LAB 0.3 partial evidence. Not product acceptance."""
import argparse,re,tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from .evidence_summary import fetch,require
from .__main__ import load,write
from .core import TARGETS
from .android_s02 import sha_file
from .research_numeric_android import SPECS

SCOPES={'sdk':'PUBLIC_APK_SDK_IDENTITY_CONTRACT','launch':'PUBLIC_V3_LAUNCH_HARNESS_FIXTURE','numeric_host':'PINNED_PUBLIC_RESEARCH_NUMERIC_HOST','m06_host':'PINNED_M06_SYNTHETIC_INPUT_CONTRACT_HOST','m04':'INDEPENDENT_ANDROID_RESEARCH_NUMERIC_UI','m05':'INDEPENDENT_ANDROID_RESEARCH_NUMERIC_UI','m06_android':'PINNED_M06_ANDROID_INPUT_CONTRACT'}
IDS={'sdk':['actual_sdk_parser','wrong_real_signer','wrong_package','wrong_digest','changed_bytes'],'launch':['verified_test_only','dedicated_api36','unchanged_before_install','fixture_installed','fixture_started','exact_fixture_label','fixture_restarted','label_after_restart','only_fixture_package'],'numeric_host':['cob_upstream_reexecution','cob_positive_control','cob_negative_control','iob_upstream_reexecution','iob_positive_control','iob_negative_control'],'m06_host':['contract','meal','cob','cgm','settings'],'m06_android':['isolated_apk_identity','disposable_device','external_input_refusals','fixed_input_scenarios','clean_fixture_environment']}
def hex64(x):return isinstance(x,str) and bool(re.fullmatch(r'[a-f0-9]{64}',x))
def identity(i,pkg,version=None):
    require(i['package']==pkg and i['testOnly'] is True and hex64(i['apkSha256']) and hex64(i['certificateSha256']) and (version is None or i['versionCode']==version),'Invalid fixture APK identity')
def filehash(root,name,expected):
    require(bool(re.fullmatch(r'[a-zA-Z0-9_.-]+',name)) and name not in ('.','..') and hex64(expected) and sha_file(root/name)==expected,'Evidence digest mismatch')
    return root/name
def hierarchy(root,row,pkg):
    require(bool(re.fullmatch(r'ui-\d+\.xml',row['evidence'])),'Unexpected UI evidence name')
    t=ET.parse(filehash(root,row['evidence'],row['sha256'])).getroot()
    require(t.tag=='hierarchy','Invalid UI evidence')
    return [n for n in t.iter('node') if n.get('package')==pkg]
def check(suite,root):
    r=load(root/'report.json');rows=r['checks']
    require(r['scope']==SCOPES[suite] and r['status']=='PASS','Scope/status mismatch')
    require(all(x['status']=='PASS' for x in rows),'Nonpassing check')
    require(len({x['id'] for x in rows})==len(rows),'Duplicate checks')
    if suite in IDS:require([x['id'] for x in rows]==IDS[suite],'Unexpected check inventory')
    if suite in ('sdk','launch'):
        require(r['productStatus']=='NOT_RUN' and r['productExecuted'] is False,'Fixture promoted to V3 result')
        identity(r['fixtureIdentity'],'org.glukopapa.testlab',18)
        if suite=='sdk':
            require([x['rejection'] for x in rows[1:]]==['APK signer mismatch','APK package mismatch','APK hash mismatch','APK hash mismatch'],'Negative identity controls mismatch')
        else:
            require(r['synthetic'] is True and r['fixtureExecuted'] is True and r['device']['api']==36,'Launch fixture scope')
            require(all(x['actual']==x['expected'] for x in rows),'Launch observation mismatch')
            require(rows[2]['actual']==r['fixtureIdentity']['apkSha256'] and rows[-1]['actual']=='package:org.glukopapa.testlab','Launch identity mismatch')
    else:
        require(r['sourceCommit']==TARGETS['V4'] and r['synthetic'] is True and r['productAcceptance']=='NOT_RUN','Product scope mismatch')
    if suite=='numeric_host':
        require(r['androidStatus']=='NOT_RUN','Host result promoted to Android')
        for name,start,pattern in [('cob',0,r'PASS TC-COB: 104 batch/model results, 364 independent scalar comparisons, max [^;]+; 104 partial-inventory refusals'),('iob',3,r'PASS TC-IOB: 48 batch results, 96 independent comparisons, max [^,]+, 96 partial-history refusals')]:
            u,p,n=rows[start:start+3];log=(root/(name+'-upstream.log')).read_text(encoding='utf-8')
            require(re.fullmatch(pattern,u['summary']) and u['summary'] in log and re.fullmatch(pattern,p['summary']),'Numerical denominator mismatch')
            require(n['expectedProductComparison']==n['observedProductComparison']=='FAIL' and hex64(p['referenceSha256']) and hex64(n['modifiedReferenceSha256']) and p['referenceSha256']!=n['modifiedReferenceSha256'],'Negative oracle mismatch')
    if suite=='m06_host':
        require(r['numericalEngine']=='NOT_VERIFIED' and r['TC_CALC']=='NOT_RUN' and r['androidStatus']=='NOT_RUN','M06 host promoted to calculation')
        for row in rows:
            require(row['evidence']==row['id']+'.log','Unexpected host log name');filehash(root,row['evidence'],row['sha256'])
    if suite in ('m04','m05'):
        pkg,activity,title,cases,old=SPECS[suite]
        require(r['module']==suite and r['scenarioId']=='S09' and r['fixtureExecuted'] is True and r['device']['api']==36,'Numeric Android scope mismatch')
        identity(r['apkIdentity'],pkg,1)
        expected=[('title',title),('synthetic_warning','Вымышленный эталон. Не использовать для лечения.'),('initial','Выберите испытание.'),('numeric_1',cases[0][1]),('numeric_2',cases[1][1]),('missing_history_clears_number','Результат недоступен: история не подтверждена.')]
        require([x['id'] for x in rows]==['isolated_apk_identity','disposable_device']+[x[0] for x in expected]+['only_fixture_installed'],'Unexpected numeric UI checks')
        filehash(root,'build.log',rows[0]['buildLogSha256'])
        require(rows[1]['api']==36 and rows[-1]['package']==pkg,'Device/package evidence mismatch')
        for row,(ident,label) in zip(rows[2:-1],expected):
            nodes=hierarchy(root,row,pkg)
            texts=[n.get(k,'') for n in nodes for k in ('text','content-desc')]
            require(row['expected']==row['actual']==label and label in texts,'Exact observed label mismatch')
            absent=list(old) if ident=='missing_history_clears_number' else []
            require(row['absent']==absent and not any(x in t for x in absent for t in texts),'Stale number retained')
        actions=r['actions'];buttons=[x[0] for x in cases]+['Неполная история']
        require(len(actions)==3,'Missing UI actions')
        for row,label in zip(actions,buttons):
            require(row['expectedButton']==label and row['observedButton'].casefold()==label.casefold(),'Wrong UI action')
            nodes=hierarchy(root,row,pkg)
            require(any(n.get('enabled')=='true' and n.get('clickable')=='true' and row['observedButton'] in (n.get('text'),n.get('content-desc')) for n in nodes),'Missing enabled button')
    if suite=='m06_android':
        require(r['numericalEngine']=='NOT_VERIFIED' and r['TC_CALC']=='NOT_RUN' and r['fixtureExecuted'] is True and r['device']['api']==36,'M06 scope mismatch')
        identity(r['apkIdentity'],'org.glukopapa.v4.lite.research.m06',6)
        filehash(root,'build.log',rows[0]['buildLogSha256'])
        require(rows[2]['count']==2 and rows[3]['count']==14 and rows[3]['numericalResult']=='NOT_AVAILABLE','M06 denominator mismatch')
        log=filehash(root,'probe.log',rows[2]['logSha256']).read_text(encoding='utf-8')
        filehash(root,'probe.log',rows[3]['logSha256'])
        require('PASS external VIEW URI and external MAIN payload refused' in log and 'associated versioned report without a numeric result' in log,'M06 probe evidence mismatch')
    return len(rows)

def main():
    p=argparse.ArgumentParser();p.add_argument('--lock',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    r={'scope':'LAB_0_3_PARTIAL_EVIDENCE_AUDIT','sourceCommit':TARGETS['V4'],'status':'REJECTED','productAcceptance':'NOT_RUN','V3Android':'BLOCKED','M06NumericalEngine':'NOT_VERIFIED','artifacts':[]}
    try:
        lock=load(a.lock);require(lock['sourceCommit']==TARGETS['V4'],'Wrong pin')
        suites=[x['suite'] for x in lock['artifacts']]
        require(len(suites)==len(set(suites)) and set(suites)<=set(SCOPES) and set(SCOPES)-{'m06_android'}<=set(suites),'Wrong artifact inventory')
        for x in lock['artifacts']:
            item=dict(x,status='REJECTED')
            try:
                with tempfile.TemporaryDirectory(prefix='lab-03-audit-') as d:
                    root=Path(d);item['labCommit']=fetch(x,root);item['checks']=check(x['suite'],root);item['status']='PASS'
            except Exception as e:item['reason']=type(e).__name__+': '+str(e)[:400]
            r['artifacts'].append(item);print(x['suite'],item['status'],item.get('reason',''),flush=True)
        r['status']='PASS' if all(x['status']=='PASS' for x in r['artifacts']) else 'REJECTED'
        r['M06Android']='PASS' if any(x['suite']=='m06_android' and x['status']=='PASS' for x in r['artifacts']) else 'NOT_AUDITED'
    except Exception as e:r['reason']=type(e).__name__+': '+str(e)[:400]
    finally:write(a.out/'summary.json',r)
    return 0 if r['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
