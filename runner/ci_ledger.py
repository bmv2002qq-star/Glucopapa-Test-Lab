"""Local CI request ledger; never stores credentials or patient data."""
import re,sqlite3
from pathlib import Path
from contextlib import contextmanager
from .ci_report_fetch import WORKFLOWS,verify_archive,CURRENT

TERMINAL={'COMPLETED','NOT_SUBMITTED'}
STATES={'NOT_SUBMITTED','SUBMIT_UNKNOWN','SUBMITTED','QUEUED','IN_PROGRESS','WAITING','REQUESTED','PENDING','COMPLETED'}
class Ledger:
    def __init__(self,path):
        self.path=Path(path).expanduser()
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.transaction() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS requests(
                seq INTEGER PRIMARY KEY,
                request_id TEXT NOT NULL UNIQUE,
                workflow TEXT NOT NULL,
                state TEXT NOT NULL,
                run_id INTEGER,
                conclusion TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            if 'source_commit' not in {row['name'] for row in c.execute('PRAGMA table_info(requests)')}:
                c.execute('ALTER TABLE requests ADD COLUMN source_commit TEXT')
            c.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_active_v2 ON requests((1)) WHERE state NOT IN ('COMPLETED','NOT_SUBMITTED')")
            c.execute("DROP INDEX IF EXISTS one_active")
            c.execute("""CREATE TABLE IF NOT EXISTS reports(
                request_id TEXT PRIMARY KEY REFERENCES requests(request_id),
                artifact_id INTEGER NOT NULL,
                digest TEXT NOT NULL,
                lab_commit TEXT NOT NULL,
                archive BLOB NOT NULL,
                saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    @contextmanager
    def transaction(self):
        c=sqlite3.connect(self.path,timeout=5)
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        try:
            c.execute('BEGIN IMMEDIATE')
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:c.close()
    @staticmethod
    def snapshot_marker(c):
        return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='lab_snapshot'").fetchone() is not None
    def is_snapshot(self):
        with self.transaction() as c:return self.snapshot_marker(c)
    @staticmethod
    def unpack(row):
        if row is None:return None
        r={'requestId':row['request_id'],'state':row['state'],'runId':row['run_id'],'conclusion':row['conclusion']}
        if not re.fullmatch(r'[a-f0-9]{32}',r['requestId']) or row['workflow'] not in WORKFLOWS or r['state'] not in STATES:raise ValueError('Invalid saved request')
        if r['runId'] is not None and (type(r['runId']) is not int or r['runId']<=0):raise ValueError('Invalid saved run ID')
        if r['state']=='COMPLETED' and (not r['runId'] or not r['conclusion']):raise ValueError('Incomplete saved terminal state')
        if r['state']!='COMPLETED' and r['conclusion'] is not None:raise ValueError('Invalid saved conclusion')
        if r['state']=='NOT_SUBMITTED' and r['runId'] is not None:raise ValueError('Rejected request cannot have a run ID')
        if row['workflow']==CURRENT:
            pin=row['source_commit']
            if not isinstance(pin,str) or not re.fullmatch(r'[a-f0-9]{40}',pin):raise ValueError('Missing saved target pin')
            r['sourceCommit']=pin
        return r
    def latest(self,workflow):
        with self.transaction() as c:
            return self.unpack(c.execute('SELECT * FROM requests WHERE workflow=? ORDER BY seq DESC LIMIT 1',(workflow,)).fetchone())
    def active_workflow(self):
        with self.transaction() as c:
            row=c.execute("SELECT * FROM requests WHERE state NOT IN ('COMPLETED','NOT_SUBMITTED')").fetchone()
            if row is None:return None
            self.unpack(row)
            return row['workflow']
    def reserve(self,workflow,request_id,source_commit=None):
        if workflow==CURRENT and (not isinstance(source_commit,str) or not re.fullmatch(r'[a-f0-9]{40}',source_commit)):raise ValueError('Exact target required')
        if workflow not in WORKFLOWS or not re.fullmatch(r'[a-f0-9]{32}',request_id):raise ValueError('Invalid request')
        with self.transaction() as c:
            if self.snapshot_marker(c):raise ValueError('Snapshot cannot dispatch')
            if c.execute("SELECT 1 FROM requests WHERE state NOT IN ('COMPLETED','NOT_SUBMITTED')").fetchone():raise ValueError('Unresolved persisted request')
            c.execute("INSERT INTO requests(request_id,workflow,state,source_commit) VALUES(?,?,'SUBMIT_UNKNOWN',?)",(request_id,workflow,source_commit))
            return self.unpack(c.execute('SELECT * FROM requests WHERE request_id=?',(request_id,)).fetchone())
    def update(self,workflow,old,new):
        if old['requestId']!=new['requestId'] or old.get('sourceCommit')!=new.get('sourceCommit') or new['state'] not in STATES:raise ValueError('Invalid transition')
        if old['runId'] is not None and old['runId']!=new['runId']:raise ValueError('Run identity changed')
        if new['state']=='NOT_SUBMITTED' and (old['state']!='SUBMIT_UNKNOWN' or old['runId'] is not None or new['runId'] is not None or new['conclusion'] is not None):raise ValueError('Invalid definite non-submission')
        with self.transaction() as c:
            if self.snapshot_marker(c):raise ValueError('Snapshot cannot update requests')
            row=c.execute('SELECT * FROM requests WHERE request_id=? AND workflow=?',(old['requestId'],workflow)).fetchone()
            current=self.unpack(row)
            if current!=old or current['state'] in TERMINAL:return current
            c.execute('UPDATE requests SET state=?,run_id=?,conclusion=?,updated_at=CURRENT_TIMESTAMP WHERE request_id=?',(new['state'],new['runId'],new['conclusion'],new['requestId']))
            return self.unpack(c.execute('SELECT * FROM requests WHERE request_id=?',(new['requestId'],)).fetchone())
    def history(self):
        with self.transaction() as c:
            rows=c.execute('SELECT requests.*, reports.request_id IS NOT NULL AS has_report FROM requests LEFT JOIN reports USING(request_id) ORDER BY seq DESC LIMIT 30').fetchall()
            return [dict(self.unpack(row),workflow=row['workflow'],createdAt=row['created_at'],updatedAt=row['updated_at'],hasReport=bool(row['has_report'])) for row in rows]

    def save_report(self,request,workflow,artifact,digest,commit,data):
        if type(artifact) is not int or artifact<=0:raise ValueError('Invalid artifact identity')
        verify_archive(data,digest,{'id':request['runId'],'head_sha':commit,'conclusion':request['conclusion'],'sourceCommit':request.get('sourceCommit')},workflow)
        with self.transaction() as c:
            row=c.execute('SELECT * FROM requests WHERE request_id=? AND workflow=?',(request['requestId'],workflow)).fetchone()
            if self.unpack(row)!=request or request['state']!='COMPLETED':raise ValueError('Report request changed')
            if self.snapshot_marker(c):raise ValueError('Snapshot cannot add reports')
            previous=c.execute('SELECT * FROM reports WHERE request_id=?',(request['requestId'],)).fetchone()
            if previous:
                if (previous['artifact_id'],previous['digest'],previous['lab_commit'],previous['archive'])!=(artifact,digest,commit,data):raise ValueError('Saved report differs; no overwrite')
                return
            c.execute('INSERT INTO reports(request_id,artifact_id,digest,lab_commit,archive) VALUES(?,?,?,?,?)',(request['requestId'],artifact,digest,commit,data))
    def saved_report(self,request,workflow):
        with self.transaction() as c:
            row=c.execute('SELECT * FROM requests WHERE request_id=? AND workflow=?',(request['requestId'],workflow)).fetchone()
            if self.unpack(row)!=request or request['state']!='COMPLETED':raise ValueError('Report request changed')
            a=c.execute('SELECT * FROM reports WHERE request_id=?',(request['requestId'],)).fetchone()
            if a is None:return None
            if type(a['artifact_id']) is not int or a['artifact_id']<=0:raise ValueError('Invalid saved artifact')
            r=verify_archive(a['archive'],a['digest'],{'id':request['runId'],'head_sha':a['lab_commit'],'conclusion':request['conclusion'],'sourceCommit':request.get('sourceCommit')},workflow)
            return {'provenance':'LOCAL_ARCHIVE_DIGEST_RECHECKED','artifactId':a['artifact_id'],'archiveDigest':a['digest'],'report':r}

    def report_by_id(self,request_id):
        if not isinstance(request_id,str) or not re.fullmatch(r'[a-f0-9]{32}',request_id):raise ValueError('Invalid request ID')
        with self.transaction() as c:
            row=c.execute('SELECT * FROM requests WHERE request_id=?',(request_id,)).fetchone()
            if row is None:raise ValueError('Unknown request')
            request=self.unpack(row);workflow=row['workflow']
        result=self.saved_report(request,workflow)
        if result is None:raise ValueError('No saved report')
        return result
