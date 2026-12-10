"""Package the public browser launcher from a clean pinned Git tree, without local state."""
import argparse,hashlib,json,subprocess,zipfile
from pathlib import Path,PurePosixPath

ROOTS={'runner','app','docs','reference','scenarios','adapters'}
TOP={'README.md','LAB_view.cmd','LAB_run.cmd','START_RU.md'}
def git(*a):return subprocess.check_output(['git',*a])
def build(out):
    out=Path(out)
    if out.exists():raise FileExistsError(out)
    if git('status','--porcelain','--untracked-files=all').strip():raise ValueError('Clean checkout required')
    commit=git('rev-parse','HEAD').decode().strip()
    entries=git('ls-tree','-rz','HEAD').split(b'\0')
    files={}
    for entry in entries:
        if not entry:continue
        info,raw=entry.split(b'\t',1);mode,kind,oid=info.decode().split()
        name=raw.decode('utf-8');p=PurePosixPath(name)
        if p.parts[0] not in ROOTS and name not in TOP:continue
        if kind!='blob' or mode not in ('100644','100755') or p.is_absolute() or '..' in p.parts or '\\' in name:raise ValueError('Unsupported tracked entry')
        if p.suffix.lower() not in ('.py','.html','.md','.json','.cmd','.txt','.tsv','.csv','.js','.css','.yaml','.yml'):continue
        data=git('cat-file','blob',oid)
        if len(data)>2_000_000:raise ValueError('Oversized package member')
        files[name]=data
    required=TOP|{'app/index.html','runner/local_ci.py','runner/ci_ledger.py','runner/ci_backup.py','runner/ci_report_fetch.py'}
    if not required<=files.keys():raise ValueError('Missing launcher assets')
    manifest={'scope':'PUBLIC_LAB_BROWSER_LAUNCHER','labCommit':commit,'files':{k:hashlib.sha256(v).hexdigest() for k,v in sorted(files.items())}}
    files['package-manifest.json']=(json.dumps(manifest,indent=2)+'\n').encode()
    with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(files.items()):
            i=zipfile.ZipInfo(name,(2026,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(i,data)
    with zipfile.ZipFile(out) as z:
        if set(z.namelist())!=set(files) or z.testzip() is not None:raise ValueError('Package archive mismatch')
    print(commit,len(files),hashlib.sha256(out.read_bytes()).hexdigest())
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);build(p.parse_args().out)
