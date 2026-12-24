"""Small transactional SQLite store for coordinator state."""
from __future__ import annotations

import json
import logging
import hashlib
import hmac
import sqlite3
import uuid
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .security import contains_potential_secret
from .diagnostics import log_event
from typing import Iterator

STATES = {"PENDING", "READY", "ASSIGNED", "RUNNING", "CHECKPOINTING", "VALIDATING", "COMPLETED", "WAITING", "BLOCKED", "FAILED", "CANCELLED"}
PRIORITY_ORDER = """CASE t.priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1
    WHEN 'normal' THEN 2 ELSE 3 END, t.created_at, t.rowid"""


def unmet_dependencies(task_alias):
    return f"""SELECT 1 FROM task_dependencies d JOIN tasks p ON p.id=d.depends_on
        WHERE d.task_id={task_alias}.id AND (p.status!='COMPLETED' OR
            ({task_alias}.require_applied_dependencies=1 AND NOT EXISTS (
                 SELECT 1 FROM checkpoints cp JOIN integrations i ON i.checkpoint_id=cp.id
                 WHERE cp.task_id=p.id AND cp.version=p.version AND cp.review_status='approved'
                   AND i.state='applied')))"""
TRANSITIONS = {
    "PENDING": {"READY", "BLOCKED", "CANCELLED"}, "READY": {"ASSIGNED", "BLOCKED", "CANCELLED"},
    "ASSIGNED": {"RUNNING", "WAITING", "FAILED", "CANCELLED"}, "RUNNING": {"CHECKPOINTING", "VALIDATING", "WAITING", "FAILED", "CANCELLED"},
    "CHECKPOINTING": {"RUNNING", "VALIDATING", "WAITING", "FAILED"}, "VALIDATING": {"COMPLETED", "READY", "BLOCKED", "FAILED"},
    "WAITING": {"READY", "ASSIGNED", "BLOCKED", "CANCELLED"}, "BLOCKED": {"READY", "CANCELLED"},
    "FAILED": {"READY", "CANCELLED"}, "COMPLETED": set(), "CANCELLED": set(),
}

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self.event_sink=None
        self._pending_events={}
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        if Path(self.path).is_file() and Path(self.path).stat().st_size:
            with closing(sqlite3.connect(self.path)) as source:
                version=source.execute("PRAGMA user_version").fetchone()[0]
                if version < 7:
                    suffix=f".pre-v{max(3,version+1)}-"
                    backup=Path(self.path).with_name(Path(self.path).name+suffix+uuid.uuid4().hex+".bak")
                    with closing(sqlite3.connect(backup)) as destination:
                        source.backup(destination)
        with self.db() as c:
            c.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,name TEXT NOT NULL,root TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workers(id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES projects(id),name TEXT NOT NULL,provider TEXT NOT NULL,capabilities TEXT NOT NULL,heartbeat TEXT NOT NULL,online INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES projects(id),title TEXT NOT NULL,description TEXT NOT NULL,acceptance TEXT NOT NULL DEFAULT '',capabilities TEXT NOT NULL,depends TEXT NOT NULL,status TEXT NOT NULL,version INTEGER NOT NULL DEFAULT 0,worker_id TEXT REFERENCES workers(id),lease_token TEXT,lease_until TEXT,attempts INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS checkpoints(id TEXT PRIMARY KEY,task_id TEXT NOT NULL REFERENCES tasks(id),worker_id TEXT NOT NULL,version INTEGER NOT NULL,branch TEXT,commit_hash TEXT,patch TEXT NOT NULL,sha256 TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES projects(id),kind TEXT NOT NULL,payload TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS task_dependencies(task_id TEXT NOT NULL REFERENCES tasks(id),depends_on TEXT NOT NULL REFERENCES tasks(id),PRIMARY KEY(task_id,depends_on));
            """)
            version=c.execute("PRAGMA user_version").fetchone()[0]
            if version < 1:
                columns={row["name"] for row in c.execute("PRAGMA table_info(tasks)")}
                if "acceptance" not in columns:
                    c.execute("ALTER TABLE tasks ADD COLUMN acceptance TEXT NOT NULL DEFAULT ''")
                c.execute("PRAGMA user_version=1")
            if version < 2:
                columns={row["name"] for row in c.execute("PRAGMA table_info(checkpoints)")}
                for name, declaration in (("project_id","TEXT REFERENCES projects(id)"),("parent_checkpoint_id","TEXT REFERENCES checkpoints(id)"),("summary","TEXT NOT NULL DEFAULT ''"),("changed_files","TEXT NOT NULL DEFAULT '[]'"),("review_status","TEXT NOT NULL DEFAULT 'pending'")):
                    if name not in columns: c.execute(f"ALTER TABLE checkpoints ADD COLUMN {name} {declaration}")
                c.execute("UPDATE checkpoints SET project_id=(SELECT project_id FROM tasks WHERE tasks.id=checkpoints.task_id) WHERE project_id IS NULL")
                c.executescript("""
                CREATE TABLE IF NOT EXISTS checkpoint_reviews(id TEXT PRIMARY KEY,checkpoint_id TEXT NOT NULL REFERENCES checkpoints(id),decision TEXT NOT NULL,reviewed_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS restoration_records(id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES projects(id),checkpoint_id TEXT NOT NULL REFERENCES checkpoints(id),branch TEXT NOT NULL,worktree_path TEXT NOT NULL,confirmed INTEGER NOT NULL,created_at TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS idx_checkpoints_project_created ON checkpoints(project_id,created_at);
                CREATE INDEX IF NOT EXISTS idx_checkpoints_task_created ON checkpoints(task_id,created_at);
                CREATE INDEX IF NOT EXISTS idx_restorations_project_created ON restoration_records(project_id,created_at);
                CREATE INDEX IF NOT EXISTS idx_task_dependencies_parent ON task_dependencies(depends_on);
                """)
                c.execute("PRAGMA user_version=2")
            if version < 3:
                columns={row["name"] for row in c.execute("PRAGMA table_info(workers)")}
                if "deleted" not in columns:
                    c.execute("ALTER TABLE workers ADD COLUMN deleted INTEGER NOT NULL DEFAULT 0")
                c.execute("CREATE INDEX IF NOT EXISTS idx_tasks_dispatch ON tasks(status,worker_id)")
                c.execute("PRAGMA user_version=3")
            if version < 4:
                c.executescript("""
                CREATE TABLE IF NOT EXISTS integrations(checkpoint_id TEXT PRIMARY KEY REFERENCES checkpoints(id),project_id TEXT NOT NULL REFERENCES projects(id),state TEXT NOT NULL,details TEXT NOT NULL,updated_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS project_runs(project_id TEXT NOT NULL REFERENCES projects(id),kind TEXT NOT NULL,details TEXT NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(project_id,kind));
                """)
                c.execute("PRAGMA user_version=4")
            if version < 5:
                columns={row["name"] for row in c.execute("PRAGMA table_info(tasks)")}
                if "priority" not in columns: c.execute("ALTER TABLE tasks ADD COLUMN priority TEXT NOT NULL DEFAULT 'normal'")
                c.execute("CREATE INDEX IF NOT EXISTS idx_tasks_project_priority ON tasks(project_id,priority,status,created_at)")
                c.execute("PRAGMA user_version=5")
            if version < 6:
                columns = {row["name"] for row in c.execute("PRAGMA table_info(tasks)")}
                if "require_applied_dependencies" not in columns:
                    c.execute("ALTER TABLE tasks ADD COLUMN require_applied_dependencies INTEGER NOT NULL DEFAULT 0")
                c.executescript("""
                CREATE TABLE IF NOT EXISTS execution_contexts(
                    task_id TEXT NOT NULL REFERENCES tasks(id),
                    version INTEGER NOT NULL,
                    details TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(task_id,version)
                );
                CREATE TABLE IF NOT EXISTS continuations(
                    task_id TEXT NOT NULL REFERENCES tasks(id),
                    source_version INTEGER NOT NULL,
                    details TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(task_id,source_version)
                );
                CREATE TABLE IF NOT EXISTS handoffs(
                    task_id TEXT NOT NULL REFERENCES tasks(id),
                    source_version INTEGER NOT NULL,
                    resume_version INTEGER NOT NULL,
                    PRIMARY KEY(task_id,resume_version),
                    FOREIGN KEY(task_id,source_version) REFERENCES continuations(task_id,source_version)
                );
                CREATE TABLE IF NOT EXISTS delivery_history(
                    id INTEGER PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    action TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL
                );
                PRAGMA user_version=6;
                """)
            if version < 7:
                c.executescript("""
                CREATE TABLE IF NOT EXISTS github_delivery_plans(
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    repository TEXT NOT NULL, branch TEXT NOT NULL, commit_sha TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT 'prepared'
                        CHECK(state IN ('prepared','rejected','verification_pending','verified')),
                    details TEXT NOT NULL, outcome TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_github_delivery_plans_target
                    ON github_delivery_plans(project_id,repository,branch,commit_sha,state);
                PRAGMA user_version=7;
                """)

    def execution_details(self, task_id):
        with self.db() as connection:
            if not connection.execute("SELECT 1 FROM tasks WHERE id=?", (task_id,)).fetchone():
                raise KeyError("task not found")
            data = {}
            for kind, table, version in (("context", "execution_contexts", "version"),
                                         ("continuation", "continuations", "source_version")):
                row = connection.execute(
                    f"SELECT {version} AS version,details,created_at FROM {table} WHERE task_id=? ORDER BY {version} DESC LIMIT 1",
                    (task_id,),
                ).fetchone()
                if row:
                    data[kind] = {**json.loads(row["details"]), "attempt_version": row["version"],
                                  "created_at": row["created_at"]}
            return data

    def record_execution_details(self, task_id, worker_id, token, version, kind, details):
        if kind not in {"context", "continuation"} or details.get("schema_version") != 1:
            raise ValueError("unsupported execution details")
        payload = json.dumps(details)
        if len(payload.encode("utf-8")) > 40_000 or contains_potential_secret(payload):
            raise ValueError("execution details exceed the size or credential policy")
        with self.db(write=True) as connection:
            task = connection.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not task:
                raise KeyError("task not found")
            if ((task["worker_id"], task["lease_token"], task["version"]) != (worker_id, token, version)
                or task["status"] != "RUNNING" or not task["lease_until"] or task["lease_until"] < now()):
                raise PermissionError("stale or invalid execution lease")
            table = "execution_contexts" if kind == "context" else "continuations"
            changed = connection.execute(f"INSERT OR IGNORE INTO {table} VALUES(?,?,?,?)",
                                         (task_id, version, payload, now()))
            if changed.rowcount:
                self.event(connection, task["project_id"], "execution." + kind, {"task_id": task_id, "version": version})
            return {"recorded": bool(changed.rowcount)}

    def dependency_context(self, task_id):
        with self.db() as c:
            return [dict(row) for row in c.execute("""
                SELECT t.title, cp.id AS checkpoint_id, cp.summary
                FROM task_dependencies d JOIN tasks t ON t.id=d.depends_on
                JOIN checkpoints cp ON cp.id=(SELECT id FROM checkpoints WHERE task_id=t.id
                    AND review_status='approved' ORDER BY created_at DESC,rowid DESC LIMIT 1)
                WHERE d.task_id=? AND t.status='COMPLETED' ORDER BY t.created_at,t.rowid LIMIT 5
            """, (task_id,))]

    def save_delivery(self, project_id, action, evidence):
        with self.db() as c:
            c.execute("INSERT INTO delivery_history(project_id,action,details,created_at) VALUES(?,?,?,?)",
                      (project_id, action, json.dumps(evidence), now()))
            self.event(c, project_id, "delivery." + action, {})

    def delivery_history(self, project_id):
        with self.db() as c:
            rows = c.execute("""SELECT action,details,created_at FROM delivery_history
                                WHERE project_id=? ORDER BY id DESC LIMIT 100""", (project_id,))
            return [{**dict(row), "details": json.loads(row["details"])} for row in rows]

    def create_delivery_plan(self, project_id, details):
        plan_id = uuid.uuid4().hex
        timestamp = now()
        with self.db() as c:
            c.execute("""INSERT INTO github_delivery_plans
                      (id,project_id,repository,branch,commit_sha,details,created_at,updated_at)
                      VALUES(?,?,?,?,?,?,?,?)""",
                      (plan_id, project_id, details["repository"].casefold(), details["branch"],
                       details["commit"], json.dumps(details), timestamp, timestamp))
        return self.delivery_plan(project_id, plan_id)

    def delivery_plan(self, project_id, plan_id):
        with self.db() as c:
            row = c.execute("SELECT * FROM github_delivery_plans WHERE id=? AND project_id=?",
                            (plan_id, project_id)).fetchone()
            if row is None:
                raise KeyError("delivery plan not found")
            return {**json.loads(row["details"]), "id": row["id"], "state": row["state"],
                    "outcome": json.loads(row["outcome"]) if row["outcome"] else None,
                    "created_at": row["created_at"], "updated_at": row["updated_at"]}

    def latest_delivery_plan(self, project_id):
        with self.db() as c:
            row = c.execute("SELECT id FROM github_delivery_plans WHERE project_id=? ORDER BY rowid DESC LIMIT 1",
                            (project_id,)).fetchone()
        return self.delivery_plan(project_id, row["id"]) if row else None

    def finish_delivery_plan(self, project_id, plan_id, state, outcome):
        with self.db(write=True) as c:
            row = c.execute("SELECT * FROM github_delivery_plans WHERE id=? AND project_id=?",
                            (plan_id, project_id)).fetchone()
            if row is None:
                raise KeyError("delivery plan not found")
            if row["state"] != "verified":
                timestamp = now()
                previous = c.execute("""SELECT 1 FROM github_delivery_plans
                    WHERE project_id=? AND repository=? AND branch=? AND commit_sha=?
                    AND state='verified' LIMIT 1""",
                    (project_id, row["repository"], row["branch"], row["commit_sha"])).fetchone()
                c.execute("UPDATE github_delivery_plans SET state=?,outcome=?,updated_at=? WHERE id=?",
                          (state, json.dumps(outcome), timestamp, plan_id))
                if state == "verified" and not previous:
                    details = json.loads(row["details"])
                    receipt = {key: details[key] for key in ("branch", "remote", "repository", "commit", "login")}
                    receipt["already_present"] = outcome["already_present"]
                    c.execute("INSERT INTO delivery_history(project_id,action,details,created_at) VALUES(?,?,?,?)",
                              (project_id, "github_verified", json.dumps(receipt), timestamp))
                    self.event(c, project_id, "delivery.github_verified", {})
        return self.delivery_plan(project_id, plan_id)

    def handoff(self, task_id, worker_id, source_version):
        """Assign the failed attempt once, optionally selecting another compatible local worker."""
        with self.db(write=True) as c:
            task = c.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not task:
                raise KeyError("task not found")
            if task["status"] != "FAILED" or task["version"] != source_version or task["attempts"] >= 5:
                raise ValueError("handoff requires the current failed attempt within its retry limit")
            record = c.execute("SELECT details FROM continuations WHERE task_id=? AND source_version=?",
                               (task_id, source_version)).fetchone()
            if not record or not json.loads(record["details"]).get("snapshot"):
                raise ValueError("no resumable snapshot for this attempt")
            if c.execute("""SELECT 1 FROM task_dependencies d JOIN tasks t ON d.depends_on=t.id
                             WHERE d.task_id=? AND t.status!='COMPLETED'""", (task_id,)).fetchone():
                raise ValueError("task prerequisites are incomplete")
            workers = c.execute("""SELECT w.* FROM workers w WHERE w.project_id=? AND w.id=? AND w.id!=?
                                     AND w.online=1 AND w.deleted=0 AND w.provider!='manual'
                                     AND NOT EXISTS(SELECT 1 FROM tasks a WHERE a.worker_id=w.id
                                         AND a.status IN ('ASSIGNED','RUNNING','CHECKPOINTING'))""",
                                (task["project_id"], worker_id, task["worker_id"] or "")).fetchall()
            required = set(json.loads(task["capabilities"]))
            worker = next((w for w in workers if required <= set(json.loads(w["capabilities"]))), None)
            if not worker:
                raise ValueError("choose a different eligible, idle coding worker")
            c.execute("INSERT INTO handoffs VALUES(?,?,?)", (task_id, source_version, source_version + 1))
            self.event(c, task["project_id"], "task.handoff",
                       {"task_id": task_id, "worker_id": worker["id"], "version": source_version})
            return self._assign(c, task["project_id"], worker["id"], task_id)

    def _continuation_for(self, connection, task_id, version):
        row = connection.execute("""SELECT c.details FROM handoffs h JOIN continuations c
                                      ON h.task_id=c.task_id AND h.source_version=c.source_version
                                   WHERE h.task_id=? AND h.resume_version=?""", (task_id, version)).fetchone()
        return json.loads(row["details"]) if row else None

    def integration_record(self, checkpoint_id):
        with self.db() as c:
            row=c.execute("SELECT * FROM integrations WHERE checkpoint_id=?",(checkpoint_id,)).fetchone()
            return {**json.loads(row["details"]),"state":row["state"],"updated_at":row["updated_at"]} if row else None

    def save_integration(self, checkpoint_id, project_id, state, details):
        if state not in {"pending_review","approved","applying","applied","conflict","rejected","failed"}:
            raise ValueError("invalid integration state")
        with self.db() as c:
            c.execute("INSERT INTO integrations VALUES(?,?,?,?,?) ON CONFLICT(checkpoint_id) DO UPDATE SET state=excluded.state,details=excluded.details,updated_at=excluded.updated_at",
                      (checkpoint_id,project_id,state,json.dumps(details),now()))
            self.event(c,project_id,"integration."+state,{"checkpoint_id":checkpoint_id,"state":state})
            if state == "applied":
                self._release_dependencies(c, project_id)

    def _release_dependencies(self, connection, project_id):
        connection.execute(
            "UPDATE tasks SET status='READY' WHERE project_id=? AND status='PENDING' AND NOT EXISTS ("
            + unmet_dependencies("tasks") + ")", (project_id,),
        )

    def project_run(self, project_id, kind):
        with self.db() as c:
            row=c.execute("SELECT details FROM project_runs WHERE project_id=? AND kind=?",(project_id,kind)).fetchone()
            return json.loads(row["details"]) if row else None

    def save_project_run(self, project_id, kind, details):
        with self.db() as c:
            c.execute("INSERT INTO project_runs VALUES(?,?,?,?) ON CONFLICT(project_id,kind) DO UPDATE SET details=excluded.details,updated_at=excluded.updated_at",
                      (project_id,kind,json.dumps(details),now()))

    @contextmanager
    def db(self, *, write=False) -> Iterator[sqlite3.Connection]:
        c = sqlite3.connect(self.path, timeout=10, isolation_level="IMMEDIATE")
        pending = []
        self._pending_events[id(c)] = pending
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            if write:
                c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
            for project_id,event in pending:
                payload=event["payload"]
                log_event(event["event_type"],event_id=event["event_id"],project_id=project_id,
                          **{key:payload[key] for key in ("task_id","worker_id","state") if key in payload})
                if self.event_sink:
                    try: self.event_sink(project_id,event)
                    except Exception as exc:
                        logging.getLogger("agentmesh.store").warning("Event delivery failed: %s",type(exc).__name__)
        except BaseException:
            c.rollback(); raise
        finally:
            self._pending_events.pop(id(c),None)
            c.close()

    def event(self, c, project_id, kind, payload):
        event={"schema_version":1,"event_id":str(uuid.uuid4()),"event_type":kind,"project_id":project_id,"timestamp":now(),"payload":payload}
        c.execute("INSERT INTO events VALUES(?,?,?,?,?)", (event["event_id"], project_id, kind, json.dumps(payload), event["timestamp"]))
        self._pending_events[id(c)].append((project_id,event))

    def create_project(self, name: str, root: str) -> dict:
        pid = str(uuid.uuid4())
        with self.db() as c:
            created=now();c.execute("INSERT INTO projects VALUES(?,?,?,?)", (pid,name,root,created))
            self.event(c,pid,"project.created",{"project_id":pid,"name":name})
        return {"id":pid,"name":name,"root":root,"created_at":created}

    def get_project(self, project_id: str) -> dict | None:
        with self.db() as c:
            r=c.execute("SELECT id,name,root,created_at FROM projects WHERE id=?",(project_id,)).fetchone()
            return dict(r) if r else None

    def list_projects(self) -> list[dict]:
        with self.db() as c: return [dict(r) for r in c.execute("SELECT id,name,root,created_at FROM projects ORDER BY created_at DESC")]

    def register_worker(self, project_id: str, name: str, provider: str, capabilities: list[str]) -> dict:
        from .providers import PROVIDERS
        if provider != "manual" and provider not in PROVIDERS:
            raise ValueError("unknown worker type")
        wid = str(uuid.uuid4())
        with self.db() as c:
            if not c.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone(): raise KeyError("project not found")
            c.execute("INSERT INTO workers(id,project_id,name,provider,capabilities,heartbeat,online) VALUES(?,?,?,?,?,?,1)", (wid,project_id,name,provider,json.dumps(sorted(set(capabilities))),now()))
            self.event(c,project_id,"worker.created",{"worker_id":wid,"provider":provider})
        return self.get_worker(project_id,wid)

    def list_workers(self, project_id: str) -> list[dict]:
        with self.db() as c:
            rows=c.execute("SELECT w.*,t.id current_task_id,t.title current_task_title,t.status task_status FROM workers w LEFT JOIN tasks t ON t.worker_id=w.id AND t.status IN ('ASSIGNED','RUNNING','CHECKPOINTING') WHERE w.project_id=? AND w.deleted=0 ORDER BY w.name",(project_id,)).fetchall()
            return [{"id":r["id"],"project_id":r["project_id"],"name":r["name"],"provider":r["provider"],"capabilities":json.loads(r["capabilities"]),"status":("offline" if not r["online"] else "busy" if r["current_task_id"] else "idle"),"last_heartbeat":r["heartbeat"],"current_task_id":r["current_task_id"],"current_task_title":r["current_task_title"]} for r in rows]

    def get_worker(self, project_id, worker_id):
        return next((w for w in self.list_workers(project_id) if w["id"]==worker_id), None)

    def set_worker_online(self, project_id, worker_id, online):
        with self.db(write=True) as c:
            w=c.execute("SELECT * FROM workers WHERE id=? AND project_id=? AND deleted=0",(worker_id,project_id)).fetchone()
            if not w: raise KeyError("worker not found")
            if bool(w["online"]) != online:
                c.execute("UPDATE workers SET online=? WHERE id=?",(int(online),worker_id))
                if not online:
                    self._release_worker_tasks(c,project_id,worker_id)
                self.event(c,project_id,"worker.online" if online else "worker.offline",{"worker_id":worker_id})
        return self.get_worker(project_id,worker_id)

    def _release_worker_tasks(self,c,project_id,worker_id):
        rows=c.execute("SELECT id,status,lease_token FROM tasks WHERE worker_id=? AND status IN ('ASSIGNED','RUNNING','CHECKPOINTING')",(worker_id,)).fetchall()
        for row in rows:
            state="READY" if row["status"]=="ASSIGNED" and not row["lease_token"] else "FAILED"
            c.execute("UPDATE tasks SET status=?,worker_id=NULL,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=?",(state,row["id"]))
            self.event(c,project_id,"task.updated",{"task_id":row["id"],"worker_id":worker_id,"state":state,"reason":"worker offline"})

    def delete_worker(self,project_id,worker_id):
        with self.db(write=True) as c:
            w=c.execute("SELECT deleted FROM workers WHERE id=? AND project_id=?",(worker_id,project_id)).fetchone()
            if not w: raise KeyError("worker not found")
            if not w["deleted"]:
                self._release_worker_tasks(c,project_id,worker_id)
                c.execute("UPDATE workers SET online=0,deleted=1 WHERE id=?",(worker_id,))
                self.event(c,project_id,"worker.deleted",{"worker_id":worker_id})
        return {"worker_id":worker_id,"deleted":True}

    def deactivate_worker(self, project_id: str, worker_id: str):
        return self.set_worker_online(project_id,worker_id,False)

    def update_worker(self,project_id,worker_id,values):
        if not values or not set(values)<={"name","capabilities"}: raise ValueError("invalid worker fields")
        if "name" in values and not values["name"].strip(): raise ValueError("worker name is required")
        with self.db(write=True) as c:
            if not c.execute("SELECT 1 FROM workers WHERE id=? AND project_id=? AND deleted=0",(worker_id,project_id)).fetchone():
                raise KeyError("worker not found")
            for key,value in values.items():
                c.execute(f"UPDATE workers SET {key}=? WHERE id=?",(json.dumps(sorted(set(value))) if key=="capabilities" else value,worker_id))
            self.event(c,project_id,"worker.updated",{"worker_id":worker_id})
        return self.get_worker(project_id,worker_id)

    def assign_task(self,project_id,worker_id,task_id):
        with self.db(write=True) as c:
            w=c.execute("SELECT * FROM workers WHERE id=? AND project_id=? AND online=1 AND deleted=0",(worker_id,project_id)).fetchone()
            if not w: raise ValueError("worker is unavailable")
            t=c.execute("SELECT * FROM tasks WHERE id=? AND project_id=?",(task_id,project_id)).fetchone()
            if not t: raise KeyError("task not found")
            if t["status"]!="READY": raise ValueError("task is not ready")
            if not set(json.loads(t["capabilities"]))<=set(json.loads(w["capabilities"])): raise ValueError("worker lacks required capabilities")
            if c.execute("SELECT 1 FROM tasks WHERE worker_id=? AND status IN ('ASSIGNED','RUNNING','CHECKPOINTING')",(worker_id,)).fetchone():
                raise ValueError("worker is busy")
            return self._assign(c, project_id, worker_id, task_id)

    def _assign(self, connection, project_id, worker_id, task_id):
        connection.execute(
            "UPDATE tasks SET status='ASSIGNED',worker_id=?,lease_token=NULL,lease_until=NULL WHERE id=?",
            (worker_id, task_id),
        )
        self.event(connection, project_id, "task.assigned", {"task_id": task_id, "worker_id": worker_id})
        return self.task(connection.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())

    def auto_assign(self, project_id, task_id=None):
        with self.db(write=True) as c:
            if not c.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
                raise KeyError("project not found")
            sql = ("SELECT t.id,t.capabilities FROM tasks t WHERE t.project_id=? AND t.status='READY' "
                   "AND NOT EXISTS (" + unmet_dependencies("t") + ")")
            args = [project_id]
            if task_id is not None:
                if not c.execute("SELECT 1 FROM tasks WHERE id=? AND project_id=?", (task_id, project_id)).fetchone():
                    raise KeyError("task not found")
                sql += " AND t.id=?"
                args.append(task_id)
            tasks = c.execute(sql + " ORDER BY " + PRIORITY_ORDER, args).fetchall()
            workers = c.execute("""SELECT w.id,w.capabilities FROM workers w WHERE w.project_id=? AND w.online=1 AND w.deleted=0
                AND NOT EXISTS(SELECT 1 FROM tasks t WHERE t.worker_id=w.id AND t.status IN ('ASSIGNED','RUNNING','CHECKPOINTING'))
                ORDER BY w.heartbeat,w.name,w.rowid""", (project_id,)).fetchall()
            eligible = [(worker["id"], set(json.loads(worker["capabilities"]))) for worker in workers]
            for task in tasks:
                required = set(json.loads(task["capabilities"]))
                for worker_id, capabilities in eligible:
                    if required <= capabilities:
                        return self._assign(c, project_id, worker_id, task["id"])
            return None

    def dispatch_candidates(self):
        with self.db() as c:
            return [dict(r) for r in c.execute("""SELECT t.id,t.project_id,t.worker_id,w.provider,p.root
                FROM tasks t JOIN workers w ON w.id=t.worker_id JOIN projects p ON p.id=t.project_id
                WHERE t.status='ASSIGNED' AND t.lease_token IS NULL AND w.online=1 AND w.deleted=0
                AND w.provider!='manual' ORDER BY """ + PRIORITY_ORDER)]

    def recover_expired(self):
        with self.db(write=True) as c:
            rows=c.execute("SELECT id,project_id,worker_id,attempts,status,version FROM tasks WHERE status IN ('ASSIGNED','RUNNING','CHECKPOINTING') AND lease_until IS NOT NULL AND lease_until<?",(now(),)).fetchall()
            for r in rows:
                worker=c.execute("SELECT online,deleted FROM workers WHERE id=?",(r["worker_id"],)).fetchone()
                can_reclaim = (r["status"]=="ASSIGNED" and worker and worker["online"] and not worker["deleted"]
                               and r["attempts"]<3 and not self._continuation_for(c,r["id"],r["version"]))
                state = "ASSIGNED" if can_reclaim else "FAILED"
                c.execute("UPDATE tasks SET status=?,worker_id=?,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=?",
                          (state,r["worker_id"] if state=="ASSIGNED" else None,r["id"]))
                self.event(c,r["project_id"],"task.lease_expired",{"task_id":r["id"],"worker_id":r["worker_id"],"state":state})

    def dispatch_failed(self,task_id,worker_id,reason,version=None):
        with self.db(write=True) as c:
            query="SELECT project_id,status FROM tasks WHERE id=? AND worker_id=? AND status IN ('ASSIGNED','RUNNING','CHECKPOINTING')"
            query += " AND version=?" if version is not None else " AND status='ASSIGNED' AND lease_token IS NULL"
            r=c.execute(query,(task_id,worker_id,version) if version is not None else (task_id,worker_id)).fetchone()
            if not r: return
            c.execute("UPDATE tasks SET status='FAILED',lease_token=NULL,lease_until=NULL WHERE id=?",(task_id,))
            self.event(c,r["project_id"],"task.failed",{"task_id":task_id,"worker_id":worker_id,"reason":reason})

    def execution_event(self,task_id,worker_id,kind,details):
        with self.db(write=True) as c:
            r=c.execute("SELECT project_id,status,worker_id FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r or r["worker_id"]!=worker_id or r["status"] not in {"RUNNING","CHECKPOINTING"}:
                raise ValueError("task is no longer executing")
            self.event(c,r["project_id"],kind,{"task_id":task_id,"worker_id":worker_id,**details})

    def health_counts(self):
        with self.db() as c:
            workers=c.execute("SELECT count(*) FROM workers WHERE online=1 AND deleted=0").fetchone()[0]
            counts=dict(c.execute("SELECT status,count(*) FROM tasks GROUP BY status").fetchall())
        return {"active_workers":workers,"queued_tasks":counts.get("READY",0)+counts.get("ASSIGNED",0),
                "running_tasks":counts.get("RUNNING",0)+counts.get("CHECKPOINTING",0)}

    def task_events(self,project_id,task_id):
        with self.db() as c:
            rows=c.execute("SELECT * FROM events WHERE project_id=? ORDER BY created_at",(project_id,)).fetchall()
        return [{"event_id":r["id"],"event_type":r["kind"],"timestamp":r["created_at"],"payload":json.loads(r["payload"])}
                for r in rows if json.loads(r["payload"]).get("task_id")==task_id]

    def create_tasks(self, project_id: str, tasks: list[dict]) -> list[dict]:
        ids={x["key"]:str(uuid.uuid4()) for x in tasks}
        if len(ids)!=len(tasks): raise ValueError("task keys must be unique within a plan")
        with self.db() as c:
            for x in tasks:
                tid=ids[x["key"]]; deps=x.get("depends",[])
                if len(deps) != len(set(deps)): raise ValueError("task dependencies must be unique")
                if x.get("priority","normal") not in {"critical","high","normal","low"}: raise ValueError("priority must be critical, high, normal, or low")
                if any(d not in ids for d in deps): raise ValueError("dependency must name a task in this plan")
                c.execute("INSERT INTO tasks(id,project_id,title,description,acceptance,capabilities,depends,status,created_at,priority,require_applied_dependencies) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(tid,project_id,x["title"],x.get("description",""),x.get("acceptance",""),json.dumps(x.get("capabilities",[])),json.dumps(deps),"PENDING",now(),x.get("priority","normal"),int(x.get("require_applied_dependencies",False))))
                self.event(c,project_id,"task.created",{"task_id":tid,"title":x["title"]})
            for x in tasks:
                for d in x.get("depends",[]): c.execute("INSERT INTO task_dependencies VALUES(?,?)",(ids[x["key"]],ids[d]))
            # Reject cycles using DFS on the in-plan graph.
            graph={x["key"]:x.get("depends",[]) for x in tasks}; visiting=set(); done=set()
            def visit(k):
                if k in visiting: raise ValueError("task dependency cycle")
                if k in done:return
                visiting.add(k)
                for d in graph[k]:visit(d)
                visiting.remove(k);done.add(k)
            for k in graph:visit(k)
            c.executemany(
                "UPDATE tasks SET status='READY' WHERE id=? AND status='PENDING'",
                [(ids[task["key"]],) for task in tasks if not task.get("depends")],
            )
            rows=[c.execute("SELECT * FROM tasks WHERE id=?",(tid,)).fetchone() for tid in ids.values()]
        return [self.task(r) for r in rows]

    def task(self, r):
        return {"id":r["id"],"project_id":r["project_id"],"title":r["title"],"description":r["description"],"acceptance":r["acceptance"],"capabilities":json.loads(r["capabilities"]),"depends":json.loads(r["depends"]),"priority":r["priority"],"status":r["status"],"version":r["version"],"worker_id":r["worker_id"],"attempts":r["attempts"],"require_applied_dependencies":bool(r["require_applied_dependencies"])}

    def claim(self, project_id: str, worker_id: str, lease_seconds=60, task_id: str | None=None):
        self.recover_expired()
        with self.db(write=True) as c:
            token=str(uuid.uuid4()); expiry=datetime.now(timezone.utc)+timedelta(seconds=lease_seconds)
            w=c.execute("SELECT * FROM workers WHERE id=? AND project_id=? AND online=1 AND deleted=0",(worker_id,project_id)).fetchone()
            if not w: raise KeyError("worker not registered")
            caps=set(json.loads(w["capabilities"]))
            c.execute("UPDATE workers SET heartbeat=? WHERE id=?",(now(),worker_id))
            self.event(c,project_id,"worker.heartbeat",{"worker_id":worker_id,"task_id":task_id})
            query = """SELECT t.* FROM tasks t WHERE t.project_id=? AND
                (t.status='READY' OR (t.status='ASSIGNED' AND t.worker_id=? AND t.lease_token IS NULL))
                AND NOT EXISTS (""" + unmet_dependencies("t") + ")"
            args=[project_id,worker_id]
            if task_id:query+=" AND t.id=?";args.append(task_id)
            candidates=c.execute(query+" ORDER BY "+PRIORITY_ORDER,args).fetchall()
            for r in candidates:
                if not set(json.loads(r["capabilities"])) <= caps: continue
                if c.execute("SELECT 1 FROM tasks WHERE worker_id=? AND id!=? AND status IN ('ASSIGNED','RUNNING','CHECKPOINTING')",(worker_id,r["id"])).fetchone(): continue
                version=r["version"]+1
                changed=c.execute("UPDATE tasks SET status='ASSIGNED',worker_id=?,lease_token=?,lease_until=?,version=?,attempts=attempts+1 WHERE id=? AND status=? AND version=?",(worker_id,token,expiry.isoformat(),version,r["id"],r["status"],r["version"]))
                if changed.rowcount:
                    self.event(c,project_id,"task.assigned",{"task_id":r["id"],"worker_id":worker_id,"version":version})
                    out=c.execute("SELECT * FROM tasks WHERE id=?",(r["id"],)).fetchone()
                    continuation = self._continuation_for(c, r["id"], version)
                    return {**self.task(out),"lease_token":token,"lease_until":expiry.isoformat(),
                            **({"continuation": continuation} if continuation else {})}
        return None

    def transition(self, task_id, worker_id, token, version, state):
        if state not in STATES: raise ValueError("unknown task state")
        if state=="COMPLETED": raise PermissionError("task completion requires explicit reviewer approval")
        with self.db(write=True) as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if (r["worker_id"],r["lease_token"],r["version"]) != (worker_id,token,version): raise PermissionError("stale or invalid assignment lease")
            if r["lease_until"] and r["lease_until"] < now(): raise PermissionError("assignment lease expired")
            if state not in TRANSITIONS[r["status"]]: raise ValueError(f"invalid transition {r['status']} -> {state}")
            c.execute("UPDATE tasks SET status=? WHERE id=? AND version=? AND lease_token=?",(state,task_id,version,token))
            if state in {"VALIDATING","FAILED","CANCELLED","WAITING"}:
                c.execute("UPDATE tasks SET lease_token=NULL,lease_until=NULL WHERE id=?",(task_id,))
            kind={"RUNNING":"task.started","FAILED":"task.failed","CANCELLED":"task.cancelled"}.get(state,"task.updated")
            self.event(c,r["project_id"],kind,{"task_id":task_id,"worker_id":worker_id,"state":state,"version":version})
    def review(self, task_id: str, decision: str, *, checkpoint_id=None):
        if decision not in {"approve","reject"}: raise ValueError("decision must be approve or reject")
        with self.db(write=True) as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if r["status"]!="VALIDATING": raise ValueError("task is not awaiting review")
            checkpoint = c.execute(
                "SELECT * FROM checkpoints WHERE task_id=? AND version=? AND worker_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1",
                (task_id, r["version"], r["worker_id"]),
            ).fetchone()
            if checkpoint_id is not None and (not checkpoint or checkpoint["id"] != checkpoint_id):
                raise ValueError("checkpoint is no longer the current execution result")
            if decision == "approve":
                if not checkpoint or checkpoint["review_status"] == "rejected":
                    raise ValueError("approval requires a checkpoint from the current attempt")
                actual = hashlib.sha256(checkpoint["patch"].encode("utf-8")).hexdigest()
                if not hmac.compare_digest(actual, checkpoint["sha256"]):
                    raise ValueError("stored checkpoint integrity check failed")
            if decision=="approve":
                c.execute("UPDATE tasks SET status='COMPLETED' WHERE id=? AND status='VALIDATING'",(task_id,))
                self._release_dependencies(c, r["project_id"])
            else:
                c.execute("UPDATE tasks SET status='READY',worker_id=NULL,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=? AND status='VALIDATING'",(task_id,))
            if checkpoint and checkpoint["review_status"] == "pending":
                status="approved" if decision=="approve" else "rejected"
                c.execute("UPDATE checkpoints SET review_status=? WHERE id=?",(status,checkpoint["id"]))
                c.execute("INSERT INTO checkpoint_reviews VALUES(?,?,?,?)",(str(uuid.uuid4()),checkpoint["id"],decision,now()))
            self.event(c,r["project_id"],"task.reviewed",{"task_id":task_id,"decision":decision})
            if decision=="approve":self.event(c,r["project_id"],"task.completed",{"task_id":task_id})
            return {"task_id":task_id,"status":"COMPLETED" if decision=="approve" else "READY","checkpoint_id":checkpoint["id"] if checkpoint else None}

    def heartbeat(self, task_id: str, worker_id: str, token: str, version: int, lease_seconds: int = 60):
        expiry=(datetime.now(timezone.utc)+timedelta(seconds=lease_seconds)).isoformat()
        with self.db(write=True) as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if (r["worker_id"],r["lease_token"],r["version"]) != (worker_id,token,version): raise PermissionError("stale or invalid assignment lease")
            if r["status"] not in {"ASSIGNED","RUNNING","CHECKPOINTING"}: raise ValueError("task is not active")
            if r["lease_until"] and r["lease_until"] < now(): raise PermissionError("assignment lease expired")
            c.execute("UPDATE tasks SET lease_until=? WHERE id=? AND version=? AND lease_token=?",(expiry,task_id,version,token))
            c.execute("UPDATE workers SET heartbeat=? WHERE id=?",(now(),worker_id))
            self.event(c,r["project_id"],"worker.heartbeat",{"worker_id":worker_id,"task_id":task_id,"lease_until":expiry})
            return {"task_id":task_id,"lease_until":expiry,"version":version}

    def save_checkpoint(self, task_id: str, worker_id: str, token: str, version: int, branch: str | None, commit_hash: str | None, artifact: str, sha256: str, *, summary: str="", changed_files: list[str] | None=None):
        if len(artifact.encode("utf-8")) > 10_000_000: raise ValueError("checkpoint exceeds 10 MB")
        if contains_potential_secret(artifact) or contains_potential_secret(json.dumps([summary, changed_files or []])):
            raise ValueError("checkpoint withheld because it may contain credentials or sensitive files")
        actual=hashlib.sha256(artifact.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(actual,sha256): raise ValueError("checkpoint integrity check failed")
        with self.db(write=True) as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if (r["worker_id"],r["lease_token"],r["version"]) != (worker_id,token,version): raise PermissionError("stale or invalid assignment lease")
            if r["lease_until"] and r["lease_until"] < now(): raise PermissionError("assignment lease expired")
            cid=str(uuid.uuid4())
            parent=c.execute("SELECT id FROM checkpoints WHERE task_id=? ORDER BY created_at DESC LIMIT 1",(task_id,)).fetchone()
            c.execute("INSERT INTO checkpoints(id,task_id,worker_id,version,branch,commit_hash,patch,sha256,created_at,project_id,parent_checkpoint_id,summary,changed_files,review_status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(cid,task_id,worker_id,version,branch,commit_hash,artifact,actual,now(),r["project_id"],parent["id"] if parent else None,summary,json.dumps(changed_files or []),"pending"))
            self.event(c,r["project_id"],"checkpoint.created",{"task_id":task_id,"checkpoint_id":cid,"version":version,"sha256":actual})
            return {"id":cid,"project_id":r["project_id"],"task_id":task_id,"worker_id":worker_id,"version":version,"branch":branch,"commit_hash":commit_hash,"parent_checkpoint_id":parent["id"] if parent else None,"summary":summary,"changed_files":changed_files or [],"review_status":"pending","sha256":actual}

    def latest_checkpoint(self, task_id: str):
        with self.db() as c:
            r=c.execute("SELECT * FROM checkpoints WHERE task_id=? ORDER BY created_at DESC LIMIT 1",(task_id,)).fetchone()
            if not r:return None
            actual=hashlib.sha256(r["patch"].encode("utf-8")).hexdigest()
            if not hmac.compare_digest(actual,r["sha256"]): raise ValueError("stored checkpoint integrity check failed")
            return {"id":r["id"],"project_id":r["project_id"],"task_id":task_id,"worker_id":r["worker_id"],"version":r["version"],"branch":r["branch"],"commit_hash":r["commit_hash"],"parent_checkpoint_id":r["parent_checkpoint_id"],"summary":r["summary"],"changed_files":json.loads(r["changed_files"]),"review_status":r["review_status"],"artifact":r["patch"],"sha256":actual,"created_at":r["created_at"]}

    def list_checkpoints(self, project_id: str):
        with self.db() as c:
            return [{"id":r["id"],"project_id":r["project_id"],"task_id":r["task_id"],"worker_id":r["worker_id"],"branch":r["branch"],"commit_hash":r["commit_hash"],"parent_checkpoint_id":r["parent_checkpoint_id"],"summary":r["summary"],"changed_files":json.loads(r["changed_files"]),"review_status":r["review_status"],"created_at":r["created_at"]} for r in c.execute("SELECT * FROM checkpoints WHERE project_id=? ORDER BY created_at DESC",(project_id,))]

    def get_checkpoint(self, checkpoint_id: str):
        with self.db() as c:
            r=c.execute("SELECT * FROM checkpoints WHERE id=?",(checkpoint_id,)).fetchone()
            if not r:return None
            actual=hashlib.sha256(r["patch"].encode("utf-8")).hexdigest()
            if not hmac.compare_digest(actual,r["sha256"]): raise ValueError("stored checkpoint integrity check failed")
            return {"id":r["id"],"project_id":r["project_id"],"task_id":r["task_id"],"worker_id":r["worker_id"],"version":r["version"],"branch":r["branch"],"commit_hash":r["commit_hash"],"parent_checkpoint_id":r["parent_checkpoint_id"],"summary":r["summary"],"changed_files":json.loads(r["changed_files"]),"review_status":r["review_status"],"artifact":r["patch"],"sha256":r["sha256"],"created_at":r["created_at"]}

    def review_checkpoint(self, checkpoint_id: str, decision: str):
        if decision not in {"approve","reject"}: raise ValueError("decision must be approve or reject")
        with self.db(write=True) as c:
            r=c.execute("SELECT * FROM checkpoints WHERE id=?",(checkpoint_id,)).fetchone()
            if not r: raise KeyError("checkpoint not found")
            if r["review_status"]!="pending": raise ValueError("checkpoint has already been reviewed")
            status="approved" if decision=="approve" else "rejected"
            c.execute("UPDATE checkpoints SET review_status=? WHERE id=?",(status,checkpoint_id))
            c.execute("INSERT INTO checkpoint_reviews VALUES(?,?,?,?)",(str(uuid.uuid4()),checkpoint_id,decision,now()))
            self.event(c,r["project_id"],f"checkpoint.{status}",{"checkpoint_id":checkpoint_id})
            return {"checkpoint_id":checkpoint_id,"review_status":status}

    def create_manual_checkpoint(self, task_id: str, branch: str, commit_hash: str, artifact: str, sha256: str, summary: str, changed_files: list[str]):
        if len(artifact.encode())>10_000_000: raise ValueError("checkpoint exceeds 10 MB")
        if contains_potential_secret(artifact) or contains_potential_secret(json.dumps([summary, changed_files])):
            raise ValueError("checkpoint withheld because it may contain credentials or sensitive files")
        actual=hashlib.sha256(artifact.encode()).hexdigest()
        if not hmac.compare_digest(actual,sha256): raise ValueError("checkpoint integrity check failed")
        with self.db(write=True) as c:
            task=c.execute("SELECT project_id FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not task: raise KeyError("task not found")
            parent=c.execute("SELECT id FROM checkpoints WHERE task_id=? ORDER BY created_at DESC LIMIT 1",(task_id,)).fetchone()
            cid=str(uuid.uuid4())
            c.execute("INSERT INTO checkpoints(id,task_id,worker_id,version,branch,commit_hash,patch,sha256,created_at,project_id,parent_checkpoint_id,summary,changed_files,review_status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(cid,task_id,"human",0,branch,commit_hash,artifact,actual,now(),task["project_id"],parent["id"] if parent else None,summary,json.dumps(changed_files),"pending"))
            self.event(c,task["project_id"],"checkpoint.created",{"checkpoint_id":cid,"task_id":task_id,"manual":True})
            return {"id":cid,"project_id":task["project_id"],"task_id":task_id,"worker_id":"human","branch":branch,"commit_hash":commit_hash,"parent_checkpoint_id":parent["id"] if parent else None,"summary":summary,"changed_files":changed_files,"review_status":"pending","artifact":artifact,"sha256":actual,"created_at":now()}

    def record_restoration(self, project_id: str, checkpoint_id: str, branch: str, worktree_path: str):
        rid=str(uuid.uuid4())
        with self.db() as c:
            checkpoint=c.execute("SELECT 1 FROM checkpoints WHERE id=? AND project_id=?",(checkpoint_id,project_id)).fetchone()
            if not checkpoint: raise KeyError("checkpoint not found")
            c.execute("INSERT INTO restoration_records VALUES(?,?,?,?,?,1,?)",(rid,project_id,checkpoint_id,branch,worktree_path,now()))
            self.event(c,project_id,"checkpoint.restored",{"checkpoint_id":checkpoint_id,"restoration_id":rid,"branch":branch})
            return {"id":rid,"project_id":project_id,"checkpoint_id":checkpoint_id,"branch":branch,"worktree_path":worktree_path,"confirmed":True,"created_at":now()}

    def list_restorations(self, project_id: str):
        with self.db() as c:
            return [dict(r) for r in c.execute("SELECT id,project_id,checkpoint_id,branch,worktree_path,confirmed,created_at FROM restoration_records WHERE project_id=? ORDER BY created_at DESC",(project_id,))]

    def events_since(self, project_id: str, since: str | None=None, limit: int=200):
        with self.db() as c:
            if since:rows=c.execute("SELECT * FROM events WHERE project_id=? AND created_at>? ORDER BY created_at LIMIT ?",(project_id,since,limit)).fetchall()
            else:rows=list(reversed(c.execute("SELECT * FROM events WHERE project_id=? ORDER BY created_at DESC LIMIT ?",(project_id,limit)).fetchall()))
            return [{"schema_version":1,"event_id":r["id"],"event_type":r["kind"],"project_id":r["project_id"],"timestamp":r["created_at"],"payload":json.loads(r["payload"])} for r in rows]

    def list_tasks(self, project_id):
        with self.db() as c: return [self.task(r) for r in c.execute("SELECT * FROM tasks WHERE project_id=? ORDER BY created_at",(project_id,))]

    def get_task(self, task_id: str):
        with self.db() as c:
            row=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            return self.task(row) if row else None

    def update_task(self, task_id: str, values: dict):
        allowed={"title","description","acceptance","capabilities","depends","priority"}
        if not values or not set(values)<=allowed: raise ValueError("invalid task fields")
        if any(value is None for value in values.values()): raise ValueError("task fields cannot be null")
        with self.db(write=True) as c:
            task=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not task:raise KeyError("task not found")
            if "priority" in values and values["priority"] not in {"critical","high","normal","low"}:raise ValueError("priority must be critical, high, normal, or low")
            if task["status"] not in {"PENDING","READY","BLOCKED","FAILED"}:raise ValueError("task cannot be edited while active or complete")
            newdeps=values.get("depends")
            if newdeps is not None:
                if task_id in newdeps:raise ValueError("task cannot depend on itself")
                if len(newdeps) != len(set(newdeps)): raise ValueError("task dependencies must be unique")
                for dep in newdeps:
                    if not c.execute("SELECT 1 FROM tasks WHERE id=? AND project_id=?",(dep,task["project_id"])).fetchone():raise ValueError("dependency is not in this project")
                graph={r["id"]:set() for r in c.execute("SELECT id FROM tasks WHERE project_id=?",(task["project_id"],))}
                for edge in c.execute("SELECT d.task_id,d.depends_on FROM task_dependencies d JOIN tasks t ON t.id=d.task_id WHERE t.project_id=?",(task["project_id"],)):graph[edge["task_id"]].add(edge["depends_on"])
                graph[task_id]=set(newdeps); visiting=set();done=set()
                def visit(node):
                    if node in visiting:raise ValueError("task dependency cycle")
                    if node in done:return
                    visiting.add(node)
                    for parent in graph.get(node,set()):visit(parent)
                    visiting.remove(node);done.add(node)
                for node in graph:visit(node)
                c.execute("DELETE FROM task_dependencies WHERE task_id=?",(task_id,))
                for dep in newdeps:c.execute("INSERT INTO task_dependencies VALUES(?,?)",(task_id,dep))
                values["depends"]=json.dumps(newdeps)
                unmet = c.execute("SELECT 1 FROM tasks WHERE id=? AND EXISTS (" + unmet_dependencies("tasks") + ")",
                                  (task_id,)).fetchone()
                values["status"] = "PENDING" if unmet else "READY"
            assignments=[]
            for field,value in values.items():assignments.append(f"{field}=?")
            params=[]
            for field,value in values.items():params.append(json.dumps(value) if field=="capabilities" and not isinstance(value,str) else value)
            params.append(task_id)
            c.execute(f"UPDATE tasks SET {','.join(assignments)},version=version+1 WHERE id=?",params)
            row=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            self.event(c,task["project_id"],"task.updated",{"task_id":task_id})
            return self.task(row)

    def cancel_task(self, task_id: str):
        with self.db(write=True) as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if r["status"] not in {"PENDING","READY","ASSIGNED","RUNNING","CHECKPOINTING","WAITING","BLOCKED","FAILED"}: raise ValueError("task cannot be cancelled in its current state")
            c.execute("UPDATE tasks SET status='CANCELLED',worker_id=NULL,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=?",(task_id,))
            self.event(c,r["project_id"],"task.cancelled",{"task_id":task_id})
            return {"task_id":task_id,"status":"CANCELLED"}

    def retry_task(self, task_id: str):
        with self.db(write=True) as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if r["status"] not in {"FAILED","BLOCKED"}: raise ValueError("only failed or blocked tasks can be retried")
            if r["attempts"] >= 5: raise ValueError("task retry limit reached")
            waiting=c.execute("SELECT 1 FROM tasks WHERE id=? AND EXISTS (" + unmet_dependencies("tasks") + ")",
                              (task_id,)).fetchone()
            state="BLOCKED" if waiting else "READY"
            worker=c.execute("SELECT * FROM workers WHERE id=? AND online=1 AND deleted=0",(r["worker_id"],)).fetchone()
            busy=worker and c.execute("SELECT 1 FROM tasks WHERE worker_id=? AND status IN ('ASSIGNED','RUNNING','CHECKPOINTING')",(worker["id"],)).fetchone()
            if not waiting and worker and not busy and set(json.loads(r["capabilities"]))<=set(json.loads(worker["capabilities"])):
                state="ASSIGNED"
            c.execute("UPDATE tasks SET status=?,worker_id=?,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=?",
                      (state,worker["id"] if state=="ASSIGNED" else None,task_id))
            self.event(c,r["project_id"],"task.retried",{"task_id":task_id,"status":state})
            return {"task_id":task_id,"status":state}
