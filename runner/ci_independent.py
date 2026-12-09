"""Build the pinned V4 disposable kit and run Lab's own S02 on GitHub-hosted API36.
Only report evidence is retained; no APK or private key leaves temporary storage.
"""
import argparse
import hashlib
import os
from pathlib import Path
import runpy
import secrets
import subprocess
import sys
import tempfile

from .android_s02 import Blocked, HarnessError, command, preflight, require, sha_file, verify_apks
from .core import TARGETS, VERSION
from .__main__ import load, write

ROLES = ('core', 'm01', 'm02', 'm03')


def pinned_source(source):
    sha = command('git', '-C', str(source), 'rev-parse', 'HEAD')
    require(sha == TARGETS['V4'], 'Pinned V4 checkout required')
    status = command('git', '-C', str(source), 'status', '--porcelain', '--untracked-files=all')
    if status:
        print("V4 checkout status:", status, flush=True)
    require(not status, 'Clean V4 checkout required')
    return sha


def discard_generated_bytecode(source):
    """Only remove untracked Python cache corresponding to a tracked source in this CI checkout."""
    import re
    status = command('git', '-C', str(source), 'status', '--porcelain', '--untracked-files=all')
    if not status:
        return
    print("Post-build V4 checkout status:", status, flush=True)
    paths = []
    for line in status.splitlines():
        m = re.fullmatch(r'\?\? ([A-Za-z0-9_./-]+/__pycache__/([A-Za-z0-9_-]+)\.cpython-\d+(?:\.opt-\d+)?\.pyc)', line)
        require(m is not None, 'Unexpected post-build V4 change: '+line)
        relative = Path(m.group(1))
        original = relative.parent.parent/(m.group(2)+'.py')
        require(command('git','-C',str(source),'ls-files','--',str(original))==str(original),'Cache has no tracked source')
        path=source/relative
        require(path.is_file() and not path.is_symlink() and not path.parent.is_symlink() and path.resolve().is_relative_to(source.resolve()),'Unsafe cache path')
        paths.append(path)
    for path in paths:
        path.unlink()
    pinned_source(source)


def make_manifest(kit, certificates, sha):
    require(sha == TARGETS['V4'], 'Wrong source commit')
    require(set(certificates) == set(ROLES), 'Four independent certificate pins required')
    return {'purpose': 'disposable-test-only', 'declaredSourceCommit': sha,
            'components': {role: {'versionCode': 5, 'certificateSha256': certificates[role],
                                  'apkSha256': sha_file(kit / (role + '.apk'))} for role in ROLES}}


def build_kit(source, work, sdk, java_home):
    # Reuse the pinned owner CLI PTY helper, not the upstream UI test or its PASS markers.
    base = runpy.run_path(str(source/'tests/work-apk/owner-signed-build-probe.py'))
    require(tuple(base['roles']) == ROLES, 'Unexpected upstream role set')
    keys = work/'keys'; keys.mkdir(mode=0o700)
    passwords = {r: secrets.token_urlsafe(24) for r in ROLES}
    certs = {}
    keytool = java_home/'bin/keytool'
    for role in ROLES:
        env = dict(os.environ, GP4_DISPOSABLE_KEY_PASS=passwords[role])
        ks = keys/(role+'.p12')
        subprocess.run([str(keytool), '-genkeypair', '-alias', 'glucopapa', '-keyalg', 'RSA', '-keysize', '2048', '-validity', '2', '-dname', 'CN=Disposable Lab V4 '+role, '-storetype', 'PKCS12', '-keystore', str(ks), '-storepass:env', 'GP4_DISPOSABLE_KEY_PASS'], env=env, check=True, timeout=30, capture_output=True)
        cert = subprocess.check_output([str(keytool), '-exportcert', '-alias', 'glucopapa', '-keystore', str(ks), '-storepass:env', 'GP4_DISPOSABLE_KEY_PASS'], env=env, timeout=20, stderr=subprocess.DEVNULL)
        certs[role] = hashlib.sha256(cert).hexdigest()
    require(len(set(certs.values())) == len(ROLES), 'Expected distinct disposable certificates')
    expected = work/'expected.json'
    write(expected, {'purpose': 'owner-approved-pins', 'declaredSourceCommit': TARGETS['V4'], 'components': {r:{'versionCode':5,'certificateSha256':certs[r]} for r in ROLES}})
    kit = work/'kit'
    mode = ['--functional-v2-fresh-install']
    code, msg = base['interactive'](['--expected', expected, '--out', kit, '--keys-dir', keys, *mode], passwords)
    if code != 0 or 'PASS local technical build' not in msg:
        raise HarnessError('Pinned owner CLI build failed; private signing output omitted')
    bt = sdk/'build-tools/34.0.0'
    proc = subprocess.run([sys.executable, str(source/'tools/verify-work-set.py'), 'verify', '--expected', str(expected), '--apks', str(kit), '--build-tools', str(bt), '--inventory', str(kit/'apk-inventory.json'), *mode], cwd=source, capture_output=True, text=True, timeout=100)
    if proc.returncode or 'exact identities and hashes of four technical APKs' not in proc.stdout:
        raise HarnessError('Pinned upstream APK inventory verification failed')
    require(set(p.name for p in kit.iterdir()) == {r+'.apk' for r in ROLES}|{'apk-inventory.json','SHA256SUMS'}, 'Unexpected build output')
    manifest = make_manifest(kit, certs, TARGETS['V4'])
    # Independent verification of package/version/hash/signature against the generated pins.
    verify_apks(manifest, kit, run=lambda tool,*args: command(str(bt/tool), *args))
    manifest_path = work/'lab-manifest.json'; write(manifest_path, manifest)
    return kit, manifest_path, manifest


def validate_result(observed, returncode, manifest):
    status = observed['productStatus']
    expected = {'PASS':0,'FAIL':1,'HARNESS_ERROR':2,'BLOCKED':3}.get(status)
    if expected != returncode or observed.get('scenarioId') != 'S02' or observed.get('scope') != 'ANDROID':
        raise HarnessError('Inconsistent independent S02 evidence')
    if status == 'PASS':
        checks = observed.get('assertions', [])
        required = {'source_unconfirmed','exact_value_and_time','empty_journal','latest_requests'}
        if (not observed.get('productExecuted') or len(checks) != len(required) or
            {x.get('id') for x in checks} != required or
            any(x.get('status') != 'PASS' or x.get('expected') != x.get('actual') or not x.get('evidence') for x in checks)):
            raise HarnessError('Incomplete independent S02 assertions')
        expected_identity = {r:dict(manifest['components'][r], package='org.glukopapa.v4.lite.'+r) for r in ROLES}
        if observed.get('apkIdentity') != expected_identity:
            raise HarnessError('Independent S02 used different APK identity')
    return status


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True); p.add_argument('--out', type=Path, required=True); p.add_argument('--suite', choices=('s02','journal','cgm','voided','polling'), default='s02')
    a = p.parse_args(argv); a.out = a.out.resolve(); a.out.mkdir(parents=True, exist_ok=False)
    report = {'scope':'INDEPENDENT_ANDROID_'+a.suite.upper()+'_CI', 'labVersion':VERSION, 'status':'BLOCKED', 'productStatus':'NOT_RUN', 'productExecuted':False, 'sourceCommit':None, 'buildVerified':False}
    try:
        require(os.environ.get('GITHUB_ACTIONS') == 'true' and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted', 'GitHub-hosted CI required')
        source = a.source.resolve(); report['sourceCommit'] = pinned_source(source)
        sdk = Path(os.environ.get('ANDROID_SDK_ROOT') or '/nonexistent'); java_home = Path(os.environ.get('JAVA_HOME') or '/nonexistent')
        bt = sdk/'build-tools/34.0.0'
        require(all((bt/t).is_file() for t in ('aapt','apksigner')) and (java_home/'bin/keytool').is_file(), 'SDK build tools and JDK required')
        devices = command('adb','devices').splitlines()[1:]; serial = devices[0].split()[0] if len(devices)==1 else ''
        adb = lambda *args: command('adb','-s',serial,*args)
        report['device'] = preflight(serial, adb)
        with tempfile.TemporaryDirectory(prefix='lab-independent-') as td:
            kit, manifest_path, manifest = build_kit(source, Path(td), sdk, java_home)
            report['buildVerified'] = True; write(a.out/'apk-identity.json',manifest)
            discard_generated_bytecode(source)
            pinned_source(source); preflight(serial,adb)
            env = dict(os.environ, PATH=str(bt)+os.pathsep+os.environ['PATH'], ANDROID_SERIAL=serial)
            module = {'s02':'runner.android_s02','journal':'runner.android_journal','cgm':'runner.android_edges','voided':'runner.android_edges','polling':'runner.android_polling'}[a.suite]
            extra = ['--suite',a.suite] if a.suite in ('cgm','voided') else []
            child = subprocess.run([sys.executable,'-m',module,*extra,'--serial',serial,'--manifest',str(manifest_path),'--apks',str(kit),'--out',str(a.out/a.suite),'--execute-disposable'],env=env,timeout=1500 if a.suite=='journal' else 900)
            observed = load(a.out/a.suite/'report.json')
            report[a.suite+'ExitCode'] = child.returncode
            if a.suite=='s02':
                report['status'] = validate_result(observed,child.returncode,manifest)
                report['productStatus'] = observed['productStatus']
            elif a.suite=='journal':
                from .android_journal import verify_result
                report['status'] = verify_result(observed,a.out/a.suite,manifest,child.returncode)
                report['coverage'] = observed['coverage']
                report['productStatus'] = 'NOT_RUN' # grouped smoke != full acceptance
            else:
                if a.suite=='polling':
                    from .android_polling import validate
                else:
                    from .android_edges import validate
                report['status'] = validate(observed,a.out/a.suite,manifest,child.returncode)
                report['productStatus'] = 'NOT_RUN'
                report['observations'] = len(observed['assertions'])
            report['productExecuted'] = observed['productExecuted']
            report['evidence'] = a.suite+'/report.json'
    except Blocked as e: report['reason'] = str(e)
    except (HarnessError,OSError,ValueError,TypeError,KeyError,IndexError,RuntimeError,AssertionError,subprocess.SubprocessError) as e:
        report['status']='HARNESS_ERROR'; report['reason']=type(e).__name__+': '+str(e)[:300]
    finally: write(a.out/'report.json',report)
    print(report['status'],report.get('reason',''))
    return {'PASS':0,'FAIL':1,'HARNESS_ERROR':2,'BLOCKED':3}[report['status']]

if __name__=='__main__': raise SystemExit(main())
