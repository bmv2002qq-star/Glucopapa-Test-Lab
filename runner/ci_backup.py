"""Create a new consistent local CI database snapshot; no live restore or overwrite."""
import argparse,os,sqlite3
from pathlib import Path
from contextlib import closing
from .ci_ledger import Ledger,TERMINAL
from .ci_report_fetch import verify_archive

def inspect(path):
    path=Path(path).resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as c:
        c.row_factory=sqlite3.Row
        if c.execute('PRAGMA integrity_check').fetchall()[0][0]!='ok':raise ValueError('Integrity check failed')
        if c.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Foreign key check failed')
        requests={r['request_id']:(Ledger.unpack(r),r['workflow']) for r in c.execute('SELECT * FROM requests')}
        if sum(r['state'] not in TERMINAL for r,_ in requests.values())>1:raise ValueError('Multiple active requests')
        count=0
        for a in c.execute('SELECT * FROM reports'):
            r,workflow=requests[a['request_id']]
            if r['state']!='COMPLETED' or type(a['artifact_id']) is not int or a['artifact_id']<=0:raise ValueError('Invalid saved report')
            verify_archive(a['archive'],a['digest'],{'id':r['runId'],'head_sha':a['lab_commit'],'conclusion':r['conclusion'],'sourceCommit':r.get('sourceCommit')},workflow)
            count+=1
        return {'requests':len(requests),'reports':count,'active':sum(r['state'] not in TERMINAL for r,_ in requests.values())}

def backup(source,destination):
    source=Path(source).resolve(strict=True);destination=Path(destination).absolute()
    if not source.is_file():raise ValueError('Source database missing')
    # Exclusive reservation prevents replacing the live database or an existing snapshot.
    fd=os.open(destination,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    try:
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(destination)) as dst:
            src.backup(dst)
            with dst:dst.execute('CREATE TABLE IF NOT EXISTS lab_snapshot(marker INTEGER PRIMARY KEY CHECK(marker=1))')
            with dst:dst.execute('INSERT OR IGNORE INTO lab_snapshot VALUES(1)')
        return inspect(destination)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=Path.home()/'.glucopapa-test-lab'/'ci.sqlite3')
    g=p.add_mutually_exclusive_group(required=True);g.add_argument('--out',type=Path);g.add_argument('--verify',type=Path)
    a=p.parse_args();result=backup(a.source,a.out) if a.out else inspect(a.verify)
    print(result)
if __name__=='__main__':main()
