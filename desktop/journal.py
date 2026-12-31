"""Locally persistent append-only research journal, one new database per replay."""
import hashlib,json,sqlite3,uuid,os
from pathlib import Path
from datetime import datetime,timezone

def encoded(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)
class Journal:
    def __init__(self,folder=None):
        folder=Path(folder or Path(os.environ.get("LOCALAPPDATA",Path.home()))/"GreenMeansGo"/"replays")
        folder.mkdir(exist_ok=True,parents=True)
        self.path=folder/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")+"-"+uuid.uuid4().hex+".sqlite")
        self.con=sqlite3.connect(self.path,check_same_thread=False)
        self.con.executescript("""
        CREATE TABLE decisions(seq INTEGER PRIMARY KEY, stamp REAL, driver TEXT, lap INTEGER, payload TEXT, previous TEXT, digest TEXT, UNIQUE(driver,lap));
        CREATE TRIGGER no_changes BEFORE UPDATE ON decisions BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TRIGGER no_removal BEFORE DELETE ON decisions BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TABLE fork(id INTEGER PRIMARY KEY CHECK(id=1),origin_digest TEXT,payload TEXT,digest TEXT);
        CREATE TRIGGER no_fork_edit BEFORE UPDATE ON fork BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TRIGGER no_fork_drop BEFORE DELETE ON fork BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TABLE completion(id INTEGER PRIMARY KEY CHECK(id=1),head TEXT,count INTEGER,payload TEXT,digest TEXT);
        CREATE TRIGGER seal_once BEFORE INSERT ON completion WHEN EXISTS(SELECT 1 FROM completion) BEGIN SELECT RAISE(ABORT,'sealed'); END;
        CREATE TRIGGER seal_edit BEFORE UPDATE ON completion BEGIN SELECT RAISE(ABORT,'sealed'); END;
        CREATE TRIGGER seal_drop BEFORE DELETE ON completion BEGIN SELECT RAISE(ABORT,'sealed'); END;
        CREATE TRIGGER decision_insert BEFORE INSERT ON decisions WHEN EXISTS(SELECT 1 FROM completion) OR EXISTS(SELECT 1 FROM decisions WHERE driver=NEW.driver AND lap=NEW.lap OR seq=NEW.seq) BEGIN SELECT RAISE(ABORT,'immutable'); END;
        CREATE TRIGGER fork_once BEFORE INSERT ON fork WHEN EXISTS(SELECT 1 FROM fork) OR EXISTS(SELECT 1 FROM completion) BEGIN SELECT RAISE(ABORT,'immutable'); END;
        """)
        self.prev="0"*64
    def append(self,rec):
        body=encoded(rec);h=hashlib.sha256((self.prev+body).encode()).hexdigest();s=rec["origin"]
        with self.con:self.con.execute("INSERT INTO decisions(stamp,driver,lap,payload,previous,digest) VALUES(?,?,?,?,?,?)",(s["stamp"],s["driver"],s["lap"],body,self.prev,h))
        self.prev=h
    def lock_fork(self,rec):
        body=encoded(rec);h=hashlib.sha256((self.prev+body).encode()).hexdigest()
        with self.con:self.con.execute("INSERT INTO fork VALUES(1,?,?,?)",(self.prev,body,h))
    def read_fork(self):
        row=self.con.execute("SELECT origin_digest,payload,digest FROM fork").fetchone()
        if row is None:return None
        prev,body,h=row
        if hashlib.sha256((prev+body).encode()).hexdigest()!=h:raise ValueError("Fork integrity failure")
        rec=json.loads(body);s=rec["origin"]
        binding=self.con.execute("SELECT digest FROM decisions WHERE driver=? AND lap=? AND stamp=?",(s["driver"],s["lap"],s["stamp"])).fetchone()
        if binding!=(prev,):raise ValueError("Fork origin mismatch")
        return rec
    def records(self):
        prev="0"*64;out=[]
        for t,d,n,body,last,h in self.con.execute("SELECT stamp,driver,lap,payload,previous,digest FROM decisions ORDER BY seq"):
            rec=json.loads(body);s=rec["origin"]
            if last!=prev or hashlib.sha256((prev+body).encode()).hexdigest()!=h or (t,d,n)!=(s["stamp"],s["driver"],s["lap"]):raise ValueError("Journal integrity failure")
            prev=h;out.append(rec)
        if prev!=self.prev:raise ValueError("Journal head mismatch")
        return out
    def finish(self,summary):
        body=encoded(summary);h=hashlib.sha256((self.prev+body).encode()).hexdigest()
        count=self.con.execute("SELECT COUNT(*) FROM decisions").fetchone()[0]
        old=self.con.execute("SELECT digest FROM completion").fetchone()
        if old:
            if old!=(h,):raise ValueError("Final review changed")
            return
        with self.con:self.con.execute("INSERT INTO completion VALUES(1,?,?,?,?)",(self.prev,count,body,h))

