"""Local CI request ledger; never stores credentials or patient data."""
import re,sqlite3
from pathlib import Path
from contextlib import contextmanager
from .ci_report_fetch import WORKFLOWS

STATES={'SUBMIT_UNKNOWN','SUBMITTED','QUEUED','IN_PROGRESS','WAITING','REQUESTED','PENDING','COMPLETED'}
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
            c.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_active ON requests((1)) WHERE state!='COMPLETED'")
    @contextmanager
    def transaction(self):
        c=sqlite3.connect(self.path,timeout=5)
        c.row_factory=sqlite3.Row
        try:
            c.execute('BEGIN IMMEDIATE')
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:c.close()
    @staticmethod
    def unpack(row):
        if row is None:return None
        r={'requestId':row['request_id'],'state':row['state'],'runId':row['run_id'],'conclusion':row['conclusion']}
        if not re.fullmatch(r'[a-f0-9]{32}',r['requestId']) or row['workflow'] not in WORKFLOWS or r['state'] not in STATES:raise ValueError('Invalid saved request')
        if r['runId'] is not None and (type(r['runId']) is not int or r['runId']<=0):raise ValueError('Invalid saved run ID')
        if r['state']=='COMPLETED' and (not r['runId'] or not r['conclusion']):raise ValueError('Incomplete saved terminal state')
        if r['state']!='COMPLETED' and r['conclusion'] is not None:raise ValueError('Invalid saved conclusion')
        return r
    def latest(self,workflow):
        with self.transaction() as c:
            return self.unpack(c.execute('SELECT * FROM requests WHERE workflow=? ORDER BY seq DESC LIMIT 1',(workflow,)).fetchone())
    def active_workflow(self):
        with self.transaction() as c:
            row=c.execute("SELECT * FROM requests WHERE state!='COMPLETED'").fetchone()
            if row is None:return None
            self.unpack(row)
            return row['workflow']
    def reserve(self,workflow,request_id):
        if workflow not in WORKFLOWS or not re.fullmatch(r'[a-f0-9]{32}',request_id):raise ValueError('Invalid request')
        with self.transaction() as c:
            if c.execute("SELECT 1 FROM requests WHERE state!='COMPLETED'").fetchone():raise ValueError('Unresolved persisted request')
            c.execute("INSERT INTO requests(request_id,workflow,state) VALUES(?,?,'SUBMIT_UNKNOWN')",(request_id,workflow))
            return self.unpack(c.execute('SELECT * FROM requests WHERE request_id=?',(request_id,)).fetchone())
    def update(self,workflow,old,new):
        if old['requestId']!=new['requestId'] or new['state'] not in STATES:raise ValueError('Invalid transition')
        if old['runId'] is not None and old['runId']!=new['runId']:raise ValueError('Run identity changed')
        with self.transaction() as c:
            row=c.execute('SELECT * FROM requests WHERE request_id=? AND workflow=?',(old['requestId'],workflow)).fetchone()
            current=self.unpack(row)
            if current!=old or current['state']=='COMPLETED':return current
            c.execute('UPDATE requests SET state=?,run_id=?,conclusion=?,updated_at=CURRENT_TIMESTAMP WHERE request_id=?',(new['state'],new['runId'],new['conclusion'],new['requestId']))
            return self.unpack(c.execute('SELECT * FROM requests WHERE request_id=?',(new['requestId'],)).fetchone())
    def history(self):
        with self.transaction() as c:
            rows=c.execute('SELECT * FROM requests ORDER BY seq DESC LIMIT 30').fetchall()
            return [dict(self.unpack(row),workflow=row['workflow'],createdAt=row['created_at'],updatedAt=row['updated_at']) for row in rows]
