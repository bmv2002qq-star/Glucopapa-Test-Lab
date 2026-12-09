"""Read-only private V3 test APK identity gate. No ADB, install, execution or network."""
import argparse,hashlib,re,subprocess
from pathlib import Path
from .__main__ import load,write
from .v3_admission import validate_manifest

def sha_file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def tool(*args):
    p=subprocess.run(args,check=True,text=True,capture_output=True,timeout=90)
    return p.stdout

def verify(apk,m,source,signer,package,run=tool):
    validate_manifest(m,source,signer)
    if not isinstance(package,str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+',package):
        raise ValueError('Explicit approved package required')
    if apk.is_symlink() or not apk.is_file() or not 0<apk.stat().st_size<=256*1024*1024:raise ValueError('Invalid local APK input')
    actual=sha_file(apk)
    if actual!=m['apkSha256']:raise ValueError('APK hash mismatch')
    sig=run('apksigner','verify','--print-certs',str(apk))
    certs=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})\s*$',sig,re.M)
    if len(certs)!=1 or certs[0].lower()!=signer:raise ValueError('APK signer mismatch')
    badging=run('aapt','dump','badging',str(apk))
    match=re.search(r"^package: name='([^']+)' versionCode='(\d+)'",badging,re.M)
    if not match or match[1]!=package:raise ValueError('APK package mismatch')
    tree=run('aapt','dump','xmltree',str(apk),'AndroidManifest.xml')
    # Refuse production APKs. Require the application attribute, not a substring elsewhere.
    lines=tree.splitlines()
    app=[i for i,x in enumerate(lines) if re.fullmatch(r'\s*E: application(?: \([^\n]*\))?\s*',x)]
    if len(app)!=1:raise ValueError('Ambiguous application manifest')
    start=app[0];indent=len(lines[start])-len(lines[start].lstrip())
    attrs=[]
    for line in lines[start+1:]:
        if not line.strip():continue
        n=len(line)-len(line.lstrip())
        if n<=indent or line.lstrip().startswith('E:'):break
        attrs.append(line.strip())
    flags=[x for x in attrs if re.match(r'A: android:testOnly(?:\([^)]*\))?=',x)]
    if len(flags)!=1 or not re.fullmatch(r'A: android:testOnly(?:\([^)]*\))?=\(type 0x12\)0xffffffff',flags[0]):
        raise ValueError('Explicit testOnly application required')
    if sha_file(apk)!=actual:raise ValueError('APK changed during verification')
    return {'apkSha256':actual,'certificateSha256':certs[0].lower(),'package':package,'versionCode':int(match[2]),'testOnly':True}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apk',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--expected-source',required=True);p.add_argument('--expected-signer',required=True);p.add_argument('--expected-package',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    r={'scope':'V3_LOCAL_APK_IDENTITY_ONLY','target':'V3','status':'BLOCKED','productExecuted':False,'productStatus':'NOT_RUN','identityStatus':'NOT_RUN'}
    try:
        if a.manifest.is_symlink() or not a.manifest.is_file() or a.manifest.stat().st_size>16384:raise ValueError('Invalid manifest input')
        r['identity']=verify(a.apk,load(a.manifest),a.expected_source,a.expected_signer,a.expected_package)
        r['identityStatus']='PASS'
        r['reason']='Static identity verified; private build provenance and synthetic profile isolation still unverified. No Android execution.'
    except (ValueError,TypeError,KeyError) as e:r['identityStatus']='FAIL';r['reason']=str(e)
    except (OSError,subprocess.SubprocessError) as e:r['status']='HARNESS_ERROR';r['reason']=type(e).__name__
    write(a.out/'report.json',r)
    return 2 if r['status']=='HARNESS_ERROR' else 3
if __name__=='__main__':raise SystemExit(main())
