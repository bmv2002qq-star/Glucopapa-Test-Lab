"""V3 input admission contract. Offline metadata only; never installs or executes an APK."""
import argparse,re
from pathlib import Path
from .__main__ import load,write

HEX40=re.compile(r'[a-f0-9]{40}')
HEX64=re.compile(r'[a-f0-9]{64}')
CAPABILITIES=('synthetic_profile','isolated_android16','read_only_cgm','no_real_accounts')

def validate_manifest(m,expected_source,expected_signer):
    if not isinstance(m,dict) or set(m)!={'schemaVersion','target','sourceCommit','purpose','syntheticOnly','androidApi','apkSha256','certificateSha256','capabilities'}:
        raise ValueError('Unexpected or missing fields')
    if type(m['schemaVersion']) is not int or m['schemaVersion']!=1 or m['target']!='V3' or m['purpose']!='disposable-test-only':
        raise ValueError('Wrong manifest scope')
    if m['syntheticOnly'] is not True or type(m['androidApi']) is not int or m['androidApi']!=36:
        raise ValueError('Synthetic-only Android 16 required')
    for k,pat in (('sourceCommit',HEX40),('apkSha256',HEX64),('certificateSha256',HEX64)):
        if not isinstance(m[k],str) or not pat.fullmatch(m[k]):raise ValueError('Invalid '+k)
    if not isinstance(expected_source,str) or not HEX40.fullmatch(expected_source) or m['sourceCommit']!=expected_source:
        raise ValueError('Explicit owner-approved source pin required')
    if not isinstance(expected_signer,str) or not HEX64.fullmatch(expected_signer) or m['certificateSha256']!=expected_signer:
        raise ValueError('Explicit owner-approved signer pin required')
    if not isinstance(m['capabilities'],list) or sorted(m['capabilities'])!=sorted(CAPABILITIES):
        raise ValueError('Unsupported or incomplete capability declaration')
    return m

def inspect_manifest(m,expected_source,expected_signer):
    report={'scope':'V3_DECLARATION_ADMISSION_ONLY','target':'V3','status':'BLOCKED','productExecuted':False,'productStatus':'NOT_RUN','checks':[]}
    try:
        validate_manifest(m,expected_source,expected_signer)
        report['checks'].append({'id':'metadata_contract','status':'PASS'})
        report['reason']='Declaration only: APK hash and actual signature, private source/build provenance, synthetic profile and device isolation remain unverified'
    except (ValueError,TypeError,KeyError) as e:
        report['checks'].append({'id':'metadata_contract','status':'FAIL','reason':str(e)})
        report['reason']='Input declaration rejected'
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--expected-source',required=True);p.add_argument('--expected-signer',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    try:
        if a.manifest.is_symlink() or not a.manifest.is_file() or a.manifest.stat().st_size>16384:raise ValueError('Manifest file not allowed')
        report=inspect_manifest(load(a.manifest),a.expected_source,a.expected_signer)
    except (OSError,ValueError,TypeError) as e:
        report={'scope':'V3_DECLARATION_ADMISSION_ONLY','target':'V3','status':'HARNESS_ERROR','productExecuted':False,'productStatus':'NOT_RUN','reason':str(e)}
    write(a.out/'report.json',report)
    return 3 if report['status']=='BLOCKED' else 2
if __name__=='__main__':raise SystemExit(main())
