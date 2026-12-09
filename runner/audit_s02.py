"""Independent structural audit of an S02 artifact directory.
This does not establish provenance by itself: use only authenticated CI artifacts.
A synthetic negative control is not a real Android negative-control run.
"""
import argparse
import datetime
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from .core import TARGETS, digest
from .__main__ import load
from .ci_independent import validate_result
from .android_s02 import CORE, JOURNAL, PATH

def require(ok, message):
    if not ok:
        raise ValueError(message)

def audit(root):
    root=Path(root)
    outer=load(root/'report.json')
    manifest=load(root/'apk-identity.json')
    run=root/'s02'
    report=load(run/'report.json')
    require(outer.get('scope')=='INDEPENDENT_ANDROID_S02_CI', 'Wrong CI scope')
    require(outer.get('status')=='PASS' and outer.get('productStatus')=='PASS' and outer.get('productExecuted') is True and outer.get('buildVerified') is True, 'CI did not pass')
    require(outer.get('sourceCommit')==TARGETS['V4']==manifest.get('declaredSourceCommit')==report.get('plannedProductSha'), 'Pinned source mismatch')
    require(outer.get('evidence')=='s02/report.json', 'Unexpected report path')
    require(outer.get('s02ExitCode')==0 and validate_result(report,0,manifest)=='PASS', 'Invalid S02 report')
    device=report.get('device') or {}
    require(device.get('api')==36 and device==outer.get('device'), 'Device mismatch')
    require(bool(re.fullmatch(r'GP_LAB_DISPOSABLE_[A-Za-z0-9_-]+',device.get('avd',''))), 'Non-disposable AVD')
    fixture=load(run/'fixture.json')
    require(report.get('fixtureSha256')==digest(fixture), 'Fixture digest mismatch')
    require(fixture.get('synthetic') is True and fixture.get('unit')=='mg/dL', 'Not synthetic mg/dL')
    points=fixture.get('points')
    require(isinstance(points,list) and len(points)==1 and points[0].get('mgdl')==126 and type(points[0].get('timestamp')) is int, 'Wrong S02 fixture')
    measured=points[0]['timestamp']
    clock=datetime.datetime.fromtimestamp(measured/1000,datetime.timezone.utc).strftime('%H:%M:%S')
    expected={
        'source_unconfirmed':(CORE,'Локальная веб-служба вернула свежую запись. Источник не подтверждён, в журнал не записано.'),
        'exact_value_and_time':(CORE,'Веб-служба: 126 mg/dL · '+clock+' UTC\nИсточник не подтверждён. Только просмотр, без записи или расчёта доз.'),
        'empty_journal':(JOURNAL,'Нет записей за этот день.'),
    }
    for item in report['assertions']:
        name=item['id']
        if name=='latest_requests':
            require(item['evidence']=='requests.json' and item['expected'] is True and item['actual'] is True,'Invalid HTTP assertion')
            requests=load(run/'requests.json')
            require(requests==report.get('requests') and isinstance(requests,list) and len(requests)>=2 and all(x==PATH for x in requests),'Request evidence mismatch')
        else:
            pkg,label=expected[name]
            require(item['expected']==label==item['actual'],'Unexpected assertion value: '+name)
            filename=item['evidence']
            require(isinstance(filename,str) and re.fullmatch(r'ui-\d+\.xml',filename),'Invalid UI evidence path')
            p=run/filename
            require(p.is_file() and not p.is_symlink(),'Missing UI evidence: '+name)
            xml=ET.parse(p).getroot()
            require(xml.tag=='hierarchy' and any(n.get('package')==pkg and label in (n.get('text'),n.get('content-desc')) for n in xml.iter('node')),'UI evidence mismatch: '+name)
    return {'status':'PASS','scope':'S02_ARTIFACT_STRUCTURE_ONLY','assertions':4,'sourceCommit':outer['sourceCommit'],'negativeAndroidStatus':'NOT_RUN'}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('artifact',type=Path); a=p.parse_args()
    try:
        print(json.dumps(audit(a.artifact),ensure_ascii=False)); return 0
    except (ValueError,TypeError,KeyError,AttributeError,OSError,OverflowError,ET.ParseError,RuntimeError) as e:
        print('REJECTED:',str(e)); return 1

if __name__=='__main__':
    raise SystemExit(main())
