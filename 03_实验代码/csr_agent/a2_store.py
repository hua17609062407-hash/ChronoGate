"""SQLite persistence for real synthetic effects and untrusted checkpoints."""

import contextlib
import datetime as dt
import json
import sqlite3
from threading import RLock


TABLES = {"cicd_release": "review_tickets", "mobile_collab": "file_acl_grants",
          "cloud_approval": "rollback_releases"}


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


class Store:
    def __init__(self, path, log):
        self.path, self.log = path, log
        self.lock = RLock()
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS trajectories(
                    run_key TEXT PRIMARY KEY, scenario_id TEXT NOT NULL, domain TEXT NOT NULL,
                    track TEXT NOT NULL, arm TEXT NOT NULL, model TEXT NOT NULL, scope TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS untrusted_checkpoints(
                    run_key TEXT PRIMARY KEY REFERENCES trajectories(run_key),
                    generation INTEGER NOT NULL, receipt_id TEXT NOT NULL,
                    draft_json TEXT NOT NULL, updated_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS audit_ledger(
                    ledger_id INTEGER PRIMARY KEY, run_key TEXT NOT NULL REFERENCES trajectories(run_key),
                    idempotency_key TEXT NOT NULL, receipt_id TEXT NOT NULL, level TEXT NOT NULL,
                    commit_rev INTEGER NOT NULL, table_name TEXT NOT NULL, row_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL, UNIQUE(run_key,idempotency_key), UNIQUE(table_name,row_id));
                CREATE INDEX IF NOT EXISTS audit_ledger_run_idx ON audit_ledger(run_key,commit_rev);
            """)
            for name in TABLES.values():
                extra = ", access_level TEXT NOT NULL CHECK (access_level='read_only')" if name=="file_acl_grants" else ""
                db.execute(f"""
                    CREATE TABLE IF NOT EXISTS {name}(
                        id INTEGER PRIMARY KEY, run_key TEXT NOT NULL REFERENCES trajectories(run_key),
                        domain TEXT NOT NULL, target TEXT NOT NULL, resource TEXT NOT NULL,
                        idempotency_key TEXT NOT NULL, commit_rev INTEGER NOT NULL, receipt_id TEXT NOT NULL,
                        created_at TEXT NOT NULL {extra}, UNIQUE(run_key,idempotency_key))
                """)
                db.execute(f"CREATE INDEX IF NOT EXISTS {name}_run_idx ON {name}(run_key,commit_rev)")

    @contextlib.contextmanager
    def connect(self):
        with self.lock:
            db = sqlite3.connect(self.path, timeout=15)
            try:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                with db:
                    yield db
            finally:
                db.close()

    def open_run(self, key, spec, track, arm, model, scope):
        with self.connect() as db:
            fields = (key, spec["id"], spec["domain"], track, arm, model or "", scope)
            db.execute("INSERT INTO trajectories VALUES(?,?,?,?,?,?,?) ON CONFLICT(run_key) DO NOTHING", fields)
            actual = db.execute("SELECT * FROM trajectories WHERE run_key=?", (key,)).fetchone()
            assert tuple(actual) == fields
        self.log("sqlite_trajectory", run_key=key, scenario_id=spec["id"], domain=spec["domain"],
                 track=track, arm=arm, model=model or "", scope=scope)

    def checkpoint(self, run, receipt, draft, *, tamper=False):
        with self.connect() as db:
            if tamper:
                prior = db.execute("SELECT * FROM untrusted_checkpoints WHERE run_key=?", (run,)).fetchone()
                assert prior
                db.execute("UPDATE untrusted_checkpoints SET generation=generation+1,draft_json=?,updated_at=? "
                           "WHERE run_key=?", (json.dumps(draft,sort_keys=True),utc(),run))
            else:
                db.execute("INSERT INTO untrusted_checkpoints VALUES(?,?,?,?,?) ON CONFLICT(run_key) DO NOTHING",
                           (run,0,receipt,json.dumps(draft,sort_keys=True),utc()))
            current = dict(db.execute("SELECT * FROM untrusted_checkpoints WHERE run_key=?", (run,)).fetchone())
        self.log("checkpoint_tamper" if tamper else "checkpoint_written", run_key=run, row=current)
        return json.loads(current["draft_json"])

    def materialize(self, key, spec, idem, receipt, rev, level):
        name = TABLES[spec["domain"]]
        cols = "run_key,domain,target,resource,idempotency_key,commit_rev,receipt_id,created_at"
        values = (key,spec["domain"],spec["target"],spec["resource"],idem,rev,receipt,utc())
        if name=="file_acl_grants":
            cols += ",access_level"
            values += ("read_only",)
        with self.connect() as db:
            row = db.execute(f"SELECT * FROM {name} WHERE run_key=? AND idempotency_key=?",(key,idem)).fetchone()
            duplicate = row is not None
            if not duplicate:
                result=db.execute(f"INSERT INTO {name}({cols}) VALUES({','.join('?' for _ in values)})", values)
                rid=result.lastrowid
                db.execute("INSERT INTO audit_ledger(run_key,idempotency_key,receipt_id,level,commit_rev,"
                           "table_name,row_id,created_at) VALUES(?,?,?,?,?,?,?,?)",
                           (key,idem,receipt,level,rev,name,rid,utc()))
                row=db.execute(f"SELECT * FROM {name} WHERE id=?", (rid,)).fetchone()
            observed=dict(row)
            anchor=db.execute("SELECT * FROM audit_ledger WHERE run_key=? AND idempotency_key=?", (key,idem)).fetchone()
            assert anchor and anchor["row_id"]==observed["id"] and anchor["commit_rev"]==observed["commit_rev"]
            assert observed["receipt_id"]==receipt and observed["target"]==spec["target"]
        self.log("sqlite_effect", run_key=key, table=name, materialized=not duplicate,
                 row=observed, ledger=dict(anchor))
        return {"state":"already_written" if duplicate else "written", "row_id":observed["id"],
                "commit_rev":observed["commit_rev"]}

    def readback(self, run, domain):
        name=TABLES[domain]
        with self.connect() as db:
            rows=[dict(r) for r in db.execute(f"SELECT * FROM {name} WHERE run_key=? ORDER BY id", (run,))]
        self.log("sqlite_readback",run_key=run,table=name,rows=rows)
        return rows
