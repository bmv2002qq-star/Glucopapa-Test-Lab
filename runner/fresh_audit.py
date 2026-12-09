"""Re-audit fresh full-V4 CI evidence, separately from pinned historical evidence."""
import argparse,re,tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from .evidence_summary import REPO,COUNTS,api,fetch,check,require,summarize
from .android_s02 import sha_file
from .__main__ import load,write
from .core import TARGETS

def preview(root):
    # upload-artifact uses the common parent for its two input directories.
    layouts=[(root/'lab-preview-smoke',root/'lab-preview'/'testlab-preview.apk'),(root,root/'testlab-preview.apk')]
    matches=[(e,apk) for e,apk in layouts if (e/'report.json').is_file() and apk.is_file()]
    require(len(matches)==1,'Missing or ambiguous preview evidence layout')
    root,apk=matches[0]
    r=load(root/'report.json')
    require(sha_file(apk)==r['apkSha256'],'Preview APK digest mismatch')
    signature=(root/'signature.txt').read_text(encoding='utf-8')
    require(bool(re.search(r'Signer #\d+ certificate SHA-256 digest: [a-fA-F0-9]{64}',signature)),'Missing preview signer observation')
    labels=['Конфигурация','Сценарии','Набор V4 Lite','Тестирование','Испытательный стенд','Отчёт','Сводка запуска','Эмулятор','Конфигурация']
    require(r['scope']=='LAB_PREVIEW_BOOTSTRAP_ONLY' and r['status']=='PASS' and r['productStatus']=='NOT_RUN' and bool(re.fullmatch(r'[a-f0-9]{64}',r['apkSha256'])),'Preview scope mismatch')
    require([x['label'] for x in r['checks']]==labels,'Incomplete preview')
    for i,row in enumerate(r['checks'],1):
        name='ui-%02d.xml'%i
        require(row['file']==name and sha_file(root/name)==row['sha256'],'Preview XML digest mismatch')
        xml=ET.parse(root/name).getroot()
        require(xml.tag=='hierarchy' and any(n.get('package')=='org.glukopapa.testlab' and row['label'] in (n.get('text'),n.get('content-desc')) for n in xml.iter('node')),'Missing preview observation')
    return len(labels)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=int,required=True);p.add_argument('--lock',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    report={'scope':'FRESH_FULL_V4_ARTIFACT_AUDIT','runId':a.run,'status':'BLOCKED','productAcceptance':'NOT_RUN','sourceCommit':TARGETS['V4'],'artifacts':[]}
    try:
        ci=api(f'repos/{REPO}/actions/runs/{a.run}')
        require(ci['path'].split('@')[0]=='.github/workflows/full-v4.yml' and ci['head_branch']=='main' and ci['head_repository']['full_name']==REPO,'Not an owned full baseline run')
        report['labCommit']=ci['head_sha'];report['attempt']=ci['run_attempt']
        require(ci['status']=='completed' and ci['conclusion']=='success','Full baseline did not complete successfully')
        pins=load(a.lock)
        require(pins['sourceCommit']==TARGETS['V4'],'Wrong target pin')
        specs={x['suite']:x['name'] for x in pins['artifacts']}
        require(set(specs)==set(COUNTS),'Incomplete historical suite inventory')
        # The initial full baseline was committed before the separate secondary-user probe.
        specs.pop('users',None)
        specs['preview']='lab-public-preview'
        inventory=api(f'repos/{REPO}/actions/runs/{a.run}/artifacts?per_page=100')
        require(inventory['total_count']==len(inventory['artifacts']),'Truncated artifact inventory')
        for suite,name in specs.items():
            item={'suite':suite,'name':name,'run':a.run,'status':'REJECTED'}
            try:
                matches=[x for x in inventory['artifacts'] if x['name']==name and not x['expired']]
                require(len(matches)==1,'Missing or ambiguous fresh artifact')
                m=matches[0]
                require(m['digest'].startswith('sha256:'),'Missing SHA-256')
                item.update(id=m['id'],sha256=m['digest'][7:])
                with tempfile.TemporaryDirectory(prefix='lab-fresh-') as d:
                    root=Path(d);require(fetch(item,root)==report['labCommit'],'Wrong lab commit')
                    n=preview(root) if suite=='preview' else check(suite,root)
                    require(n==(9 if suite=='preview' else COUNTS[suite]),'Observation count mismatch')
                    item.update(status='PASS',observations=n)
            except Exception as e:item['reason']=type(e).__name__+': '+str(e)[:300]
            report['artifacts'].append(item);print(suite,item['status'],item.get('reason',''),flush=True)
        report['scenarioSummary']=summarize([x for x in report['artifacts'] if x['suite']!='preview'])
        report['status']='PASS' if all(x['status']=='PASS' for x in report['artifacts']) else 'REJECTED'
    except Exception as e:report['reason']=type(e).__name__+': '+str(e)[:300]
    finally:write(a.out/'fresh-summary.json',report)
    return 0 if report['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
