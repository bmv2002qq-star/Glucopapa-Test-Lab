"""Re-audit pinned authenticated CI artifact archives. Never promote smoke to full acceptance."""
import argparse, hashlib, importlib, json, re, subprocess, tempfile, zipfile
from pathlib import Path, PurePosixPath
from .core import TARGETS
from .__main__ import load,write
from .audit_s02 import audit
from .ci_independent import validate_negative

REPO='bmv2002qq-star/Glucopapa-Test-Lab'
COUNTS={'s02':4,'negative':4,'cgm':9,'journal':12,'isolation':6,'polling':5,'injection':17,'voided':16,'plan':19,'revoke':12,'replay':13,'separation':4,'totals':12,'wire':4,'versions':17,'foreign_signature':8,'users':6}
MODULES={'cgm':'android_edges','journal':'android_journal','polling':'android_polling','injection':'android_injection','voided':'android_voided','plan':'android_plan','revoke':'android_revoke','replay':'android_replay','totals':'android_totals','wire':'android_wire','versions':'android_versions'}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def api(path):
    return json.loads(subprocess.check_output(['gh','api',path],timeout=45))
def unpack(data,dest):
    import io,stat
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries=z.infolist();seen=set()
        require(len(entries)<=300 and sum(x.file_size for x in entries)<=20_000_000,'Oversized archive')
        for x in entries:
            p=PurePosixPath(x.filename)
            require(not p.is_absolute() and '..' not in p.parts and '\\' not in x.filename and x.filename not in seen and not stat.S_ISLNK(x.external_attr>>16),'Unsafe archive entry')
            seen.add(x.filename)
            if x.is_dir():continue
            target=dest.joinpath(*p.parts);target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as f:f.write(z.read(x))
def fetch(item,dest):
    ident=item['id'];run=item['run'];digest=item['sha256']
    require(type(ident) is int and type(run) is int and bool(re.fullmatch(r'[a-f0-9]{64}',digest)),'Invalid artifact pin')
    meta=api(f'repos/{REPO}/actions/artifacts/{ident}')
    require(meta['id']==ident and meta['name']==item['name'] and meta['workflow_run']['id']==run and meta['expired'] is False and meta['digest']=='sha256:'+digest,'Artifact metadata mismatch')
    ci=api(f'repos/{REPO}/actions/runs/{run}')
    require(ci['id']==run and ci['status']=='completed' and ci['conclusion']=='success' and ci['head_repository']['full_name']==REPO,'Run is not successful owned CI')
    data=subprocess.check_output(['gh','api',f'repos/{REPO}/actions/artifacts/{ident}/zip'],timeout=90)
    require(len(data)<=20_000_000 and hashlib.sha256(data).hexdigest()==digest,'Archive digest mismatch')
    unpack(data,dest)
    return ci['head_sha']
def check_isolation(root):
    r=load(root/'report.json');rows=r['checks']
    require(r['scope']=='ANDROID_LAB_ISOLATION_SMOKE' and r['scenarioId']=='S10' and r['status']=='PASS' and r['productAcceptance']=='NOT_RUN' and r['synthetic'] is True and r['sourceCommit']==TARGETS['V4'] and r['device']['api']==36,'Isolation scope mismatch')
    ids=['clean_avd','exact_apk_identity','wrong_signature_pin','wrong_apk_hash','occupied_avd','no_cleanup_mutation']
    require([x['id'] for x in rows]==ids and all(x['status']=='PASS' and x['actual']==x['expected'] for x in rows),'Isolation checks mismatch')
    require(load(root/'empty-device.json')==r['device'],'Device mismatch')
    identity=load(root/'apk-identity.json')
    require(sorted(identity)==['core','m01','m02','m03'],'Incomplete identity')
    for role,i in identity.items():
        require(i['package']=='org.glukopapa.v4.lite.'+role and i['versionCode']==5 and all(re.fullmatch(r'[a-f0-9]{64}',i[k]) for k in ('apkSha256','certificateSha256')),'Invalid APK identity')
    for name,key,field,reason in [('wrong-cert.json','Pin','certificateSha256','Signer mismatch: core'),('wrong-hash.json','Hash','apkSha256','APK hash mismatch: core')]:
        e=load(root/name)
        require(e['verified'+key]==identity['core'][field] and e['expected'+key]!=e['verified'+key] and e['rejection']==reason,'Rejection evidence mismatch')
    e=load(root/'occupied-device.json')
    require(e['before']==e['after']=='package:org.glukopapa.v4.lite.core' and e['rejection']=='Existing third-party packages: refusing to touch device','Occupied device mismatch')
    return len(rows)
def check_separation(root):
    from .apk_separation import FORBIDDEN,ASSET,DEX
    r=load(root/'report.json');rows=r['checks'];identity=load(root/'apk-identity.json')
    require(r['scope']=='STATIC_TECHNICAL_KIT_SEPARATION' and r['scenarioId']=='S10' and r['status']=='PASS' and r['sourceCommit']==TARGETS['V4'] and r['productAcceptance']=='NOT_RUN' and r['productExecuted'] is False and r['synthetic'] is True,'Separation scope mismatch')
    roles=['core','m01','m02','m03']
    require(sorted(identity)==roles and [x['id'] for x in rows]==[role+'_separation' for role in roles],'Missing role evidence')
    for role,row in zip(roles,rows):
        require(row['status']=='PASS' and row['expected']==row['actual'] and row['evidence']==role+'-inspection.json','Inspection row mismatch')
        e=load(root/row['evidence']);i=identity[role]
        require(e['role']==role and e['package']==i['package']=='org.glukopapa.v4.lite.'+role and e['apkSha256']==i['apkSha256'] and bool(re.fullmatch(r'[a-f0-9]{64}',e['apkSha256'])),'APK identity mismatch')
        require(e['debuggable'] is False and e['instrumentation'] is False and not e['forbiddenDexMatches'] and not e['forbiddenAssetMatches'],'Prohibited marker present')
        require(bool(e['dexEntries']) and all(DEX.fullmatch(x) for x in e['dexEntries']),'Invalid DEX inventory')
        require(not any(ASSET.search(x) or x.lower().endswith(('.apk','.dex','.jar','.class','.db','.sqlite','.sqlite3')) for x in e['assetNames']),'Prohibited asset')
    return len(rows)
def check_foreign_signature(root):
    from xml.etree import ElementTree as ET
    from .android_s02 import CORE,JOURNAL,sha_file
    r=load(root/'report.json');identity=load(root/'apk-identity.json');f=load(root/'foreign-identity.json')
    require(r['scope']=='ANDROID_FOREIGN_SIGNATURE_SMOKE' and r['scenarioId']=='S10' and r['status']=='PASS' and r['sourceCommit']==TARGETS['V4'] and r['productAcceptance']=='NOT_RUN' and r['productExecuted'] is True and r['synthetic'] is True and r['device']['api']==36,'Foreign signature scope mismatch')
    require(sorted(identity)==['core','m01','m02','m03'],'Missing identity')
    require(f['package']==JOURNAL and f['versionCode']==5 and f['expectedSigner']==identity['m01']['certificateSha256'] and f['actualSigner']!=f['expectedSigner'] and f['apkSha256']!=identity['m01']['apkSha256'] and all(re.fullmatch(r'[a-f0-9]{64}',f[k]) for k in ('actualSigner','expectedSigner','apkSha256')),'Foreign identity mismatch')
    require(load(root/'alignment.json')['returncode']==0,'Alignment failed')
    installs=load(root/'install-evidence.json')
    require(installs==r['installEvidence'] and len(installs)==3,'Missing install evidence')
    for row,stage,digest in zip(installs,('trusted_core','foreign_journal','trusted_journal'),(identity['core']['apkSha256'],f['apkSha256'],identity['m01']['apkSha256'])):
        require(row['stage']==stage and row['apkSha256']==digest and row['returncode']==0 and 'Success' in row['stdout'].splitlines(),'Install evidence mismatch')
    checks=[
      ('foreign_denied',JOURNAL,'Нет доступа к журналу.',False),
      ('initial_disabled',CORE,'Доступ к журналу отключён.',False),
      ('foreign_signature_rejected',CORE,'Установите журнал с доверенной подписью.',False),
      ('open_disabled',CORE,'Открыть журнал',True),
      ('foreign_still_denied',JOURNAL,'Нет доступа к журналу.',False),
      ('trusted_still_disabled',CORE,'Доступ к журналу отключён.',False),
      ('trusted_grant',CORE,'Доступ к журналу разрешён.',False),
      ('trusted_empty',JOURNAL,'Нет записей за этот день.',False)]
    rows=r['checks'];require(len(rows)==len(checks),'Missing foreign signature checks')
    seen=set()
    for row,(ident,pkg,label,disabled) in zip(rows,checks):
        require((row['id'],row['package'],row['label'],row['disabled'],row['status'])==(ident,pkg,label,disabled,'PASS'),'Foreign check mismatch')
        name=row['evidence'];require(re.fullmatch(r'ui-\d+\.xml',name) and name not in seen,'Invalid evidence path');seen.add(name)
        path=root/name;require(sha_file(path)==row['sha256'],'UI digest mismatch')
        xml=ET.parse(path).getroot()
        require(xml.tag=='hierarchy' and any(n.get('package')==pkg and label in (n.get('text'),n.get('content-desc')) and (not disabled or n.get('enabled')=='false') for n in xml.iter('node')),'UI observation missing')
    return len(rows)
def check_users(root):
    r=load(root/'report.json')
    require(r['scope']=='ANDROID_SYNTHETIC_USER_ISOLATION' and r['scenarioId']=='S10' and r['status']=='PASS' and r['sourceCommit']==TARGETS['V4'] and r['productAcceptance']=='NOT_RUN' and r['productExecuted'] is False and r['synthetic'] is True and r['device']['api']==36,'Synthetic-user scope mismatch')
    new=r['syntheticUserId'];require(isinstance(new,str) and re.fullmatch(r'[1-9][0-9]*',new),'Invalid secondary user ID')
    both=sorted(['0',new])
    checks=[('only_owner_before',['0']),('synthetic_secondary_present',both),('preflight_rejects_multiple_users','Exactly one Android user required'),('no_user_mutation',both),('no_third_party_packages',''),('no_reverse_mappings','')]
    rows=r['checks'];require(len(rows)==len(checks),'Missing user guard checks')
    for row,(ident,value) in zip(rows,checks):
        require(row['id']==ident and row['status']=='PASS' and row['expected']==row['actual']==value,'User guard observation mismatch')
    require(load(root/'checkpoint.json')['checks']==rows,'User checkpoint mismatch')
    return len(rows)
def check(suite,root):
    if suite=='users':
        return check_users(root)
    if suite=='foreign_signature':
        return check_foreign_signature(root)
    if suite=='separation':
        return check_separation(root)
    if suite=='s02':
        return audit(root)['assertions']
    if suite=='isolation':
        return check_isolation(root)
    outer=load(root/'report.json');manifest=load(root/'apk-identity.json');child='s02' if suite=='negative' else suite
    run=root/child;r=load(run/'report.json')
    scope='INDEPENDENT_ANDROID_S02_NEGATIVE_CI' if suite=='negative' else 'INDEPENDENT_ANDROID_'+suite.upper()+'_CI'
    require(outer['scope']==scope and outer['status']=='PASS' and outer['sourceCommit']==TARGETS['V4']==manifest['declaredSourceCommit']==r['plannedProductSha'] and outer['buildVerified'] is True and outer['productExecuted'] is True and r['productExecuted'] is True and outer['device']==r['device'] and r['device']['api']==36 and outer['evidence']==child+'/report.json','Outer report mismatch')
    code=outer[child+'ExitCode']
    if suite=='negative':
        require(outer['productStatus']=='FAIL' and validate_negative(r,code,manifest,run)=='PASS','Negative control did not detect mismatch')
    else:
        require(outer['productStatus']=='NOT_RUN','Smoke was promoted to acceptance')
        mod=importlib.import_module('.'+MODULES[suite],__package__)
        validator=mod.verify_result if suite in ('journal','replay') else mod.validate
        require(validator(r,run,manifest,code)=='PASS','Child validator rejected report')
    return len(r['assertions'])
def summarize(results):
    status={x['suite']:x['status'] for x in results}
    specs=[
      ('S01',['s02','journal','revoke'],'Empty journal and fresh local profile',None),
      ('S02',['s02'],'Fresh CGM display and empty journal',None),
      ('S03',['cgm','polling'],'Loss, stale and recovery checks; stop polling',None),
      ('S04',['cgm','polling','wire'],'Duplicate, malformed, timestamp conflict and invalid SGV wire value; empty journal',None),
      ('S05',['journal','plan','replay'],'Meal confirmation, separate plan/fact, unknown nutrition and replay without duplicate',None),
      ('S06',['injection','voided'],'Known/unknown/voided meal linkage, receipt and restart',None),
      ('S07',['journal','replay','totals','versions'],'Correction, preserved identity, receipt, no duplicate, nutrient totals and accounting revisions',None),
      ('S08',['journal','injection','replay'],'Restart preserves amended meal, receipt and injection link',None),
      ('S10',['isolation','revoke','separation','foreign_signature','users'],'Wrong pin/hash, occupied emulator rejection, revoke, technical APK scan, foreign-signer rejection and secondary-user refusal','Final production WORK content and exclusion of every possible real profile not demonstrated')]
    rows=[]
    for ident,suites,coverage,gap in specs:
        states=[status.get(s,'NOT_RUN') for s in suites]
        result='PASS' if all(s=='PASS' for s in states) and gap is None else 'PARTIAL' if all(s=='PASS' for s in states) else 'BLOCKED' if any(s=='REJECTED' for s in states) else 'PARTIAL' if any(s=='PASS' for s in states) else 'NOT_RUN'
        rows.append({'scenarioId':ident,'status':result,'suites':suites,'coverage':coverage,'remaining':gap,'suiteStatuses':dict(zip(suites,states))})
    rows.append({'scenarioId':'S09','status':'NOT_RUN','suites':[],'coverage':'COB/IOB TEST deferred to 0.3','remaining':'Out of 0.2 scope','suiteStatuses':{}})
    return {'scope':'LAB_0_2_EVIDENCE_SUMMARY','sourceCommit':TARGETS['V4'],'status':'NOT_ACCEPTED','artifacts':results,'scenarios':rows,'note':'Structural re-audit of authenticated historical CI; no new Android execution. PARTIAL is not product PASS.'}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--lock',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    lock=load(a.lock);require(lock['schemaVersion']==1 and lock['sourceCommit']==TARGETS['V4'],'Wrong lock')
    rows=lock['artifacts'];suites=[x['suite'] for x in rows]
    require(len(suites)==len(set(suites)) and all(s in COUNTS for s in suites),'Invalid suite pins')
    results=[]
    for item in rows:
        s=item['suite'];result=dict(item,status='REJECTED')
        try:
            with tempfile.TemporaryDirectory(prefix='lab-evidence-') as td:
                root=Path(td);result['labCommit']=fetch(item,root)
                n=check(s,root);require(n==COUNTS[s],'Unexpected observation count')
                result.update(status='PASS',observations=n)
        except Exception as e:result['reason']=type(e).__name__+': '+str(e)[:300]
        results.append(result);print(s,result['status'],result.get('reason',''),flush=True)
    a.out.mkdir(parents=True,exist_ok=False);write(a.out/'summary.json',summarize(results))
    return 0 if all(x['status']=='PASS' for x in results) else 1
if __name__=='__main__':raise SystemExit(main())
