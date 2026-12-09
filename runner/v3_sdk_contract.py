"""Exercise V3 admission parser against actual Android SDK output using LAB's own public APK.
No V3 APK, private data, ADB, or device access.
"""
import argparse,re,tempfile
from pathlib import Path
from .v3_apk_identity import verify,sha_file,tool
from .v3_admission import CAPABILITIES
from .__main__ import write

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apk',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    report={'scope':'PUBLIC_APK_SDK_IDENTITY_CONTRACT','productStatus':'NOT_RUN','productExecuted':False,'status':'HARNESS_ERROR','checks':[]}
    try:
        cert=tool('apksigner','verify','--print-certs',str(a.apk))
        pins=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})\s*$',cert,re.M)
        if len(pins)!=1:raise ValueError('Unexpected public fixture signer count')
        pin=pins[0].lower();source='a'*40;pkg='org.glukopapa.testlab'
        manifest={'schemaVersion':1,'target':'V3','sourceCommit':source,'purpose':'disposable-test-only','syntheticOnly':True,'androidApi':36,'apkSha256':sha_file(a.apk),'certificateSha256':pin,'capabilities':list(CAPABILITIES)}
        report['fixtureIdentity']=verify(a.apk,manifest,source,pin,pkg)
        report['checks'].append({'id':'actual_sdk_parser','status':'PASS'})
        def negative(ident,apk,m,src,signer,package,expected):
            try:verify(apk,m,src,signer,package)
            except ValueError as e:
                if str(e)!=expected:raise
                report['checks'].append({'id':ident,'status':'PASS','rejection':str(e)})
            else:raise AssertionError('Unexpected acceptance: '+ident)
        other='0'*64 if pin!='0'*64 else '1'*64
        negative('wrong_real_signer',a.apk,dict(manifest,certificateSha256=other),source,other,pkg,'APK signer mismatch')
        negative('wrong_package',a.apk,manifest,source,pin,'org.example.other','APK package mismatch')
        negative('wrong_digest',a.apk,dict(manifest,apkSha256='0'*64),source,pin,pkg,'APK hash mismatch')
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'changed.apk';path.write_bytes(a.apk.read_bytes()+b'tampered')
            negative('changed_bytes',path,manifest,source,pin,pkg,'APK hash mismatch')
        report['status']='PASS'
    except Exception as e:report['reason']=type(e).__name__+': '+str(e)[:500]
    finally:write(a.out/'report.json',report)
    print(report['status'],report.get('reason',''),flush=True)
    return 0 if report['status']=='PASS' else 2
if __name__=='__main__':raise SystemExit(main())
