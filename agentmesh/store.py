"""Small transactional SQLite store for coordinator state."""
from __future__ import annotations

import json
import hashlib
import hmac
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .security import contains_potential_secret
from typing import Iterator

STATES = {"PENDING", "READY", "ASSIGNED", "RUNNING", "CHECKPOINTING", "VALIDATING", "COMPLETED", "WAITING", "BLOCKED", "FAILED", "CANCELLED"}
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
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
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
            columns={row["name"] for row in c.execute("PRAGMA table_info(tasks)")}
            if "acceptance" not in columns:
                c.execute("ALTER TABLE tasks ADD COLUMN acceptance TEXT NOT NULL DEFAULT ''")
            c.execute("PRAGMA user_version=1")

    @contextmanager
    def db(self) -> Iterator[sqlite3.Connection]:
        c = sqlite3.connect(self.path, timeout=10, isolation_level="IMMEDIATE")
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            yield c
            c.commit()
        except BaseException:
            c.rollback(); raise
        finally: c.close()

    def event(self, c, project_id, kind, payload):
        c.execute("INSERT INTO events VALUES(?,?,?,?,?)", (str(uuid.uuid4()), project_id, kind, json.dumps(payload), now()))

    def create_project(self, name: str, root: str) -> dict:
        pid = str(uuid.uuid4())
        with self.db() as c: c.execute("INSERT INTO projects VALUES(?,?,?,?)", (pid,name,root,now()))
        return {"id":pid,"name":name,"root":root}

    def get_project(self, project_id: str) -> dict | None:
        with self.db() as c:
            r=c.execute("SELECT id,name,root,created_at FROM projects WHERE id=?",(project_id,)).fetchone()
            return dict(r) if r else None

    def register_worker(self, project_id: str, name: str, provider: str, capabilities: list[str]) -> dict:
        wid = str(uuid.uuid4())
        with self.db() as c:
            if not c.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone(): raise KeyError("project not found")
            c.execute("INSERT INTO workers VALUES(?,?,?,?,?,?,1)", (wid,project_id,name,provider,json.dumps(sorted(set(capabilities))),now()))
            self.event(c,project_id,"worker.registered",{"worker_id":wid,"provider":provider})
        return {"id":wid,"project_id":project_id,"name":name,"provider":provider,"capabilities":sorted(set(capabilities))}

    def create_tasks(self, project_id: str, tasks: list[dict]) -> list[dict]:
        ids={x["key"]:str(uuid.uuid4()) for x in tasks}
        with self.db() as c:
            for x in tasks:
                tid=ids[x["key"]]; deps=x.get("depends",[])
                if any(d not in ids for d in deps): raise ValueError("dependency must name a task in this plan")
                c.execute("INSERT INTO tasks(id,project_id,title,description,acceptance,capabilities,depends,status,created_at) VALUES(?,?,?,?,?,?,?,?,?)",(tid,project_id,x["title"],x.get("description",""),x.get("acceptance",""),json.dumps(x.get("capabilities",[])),json.dumps(deps),"PENDING",now()))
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
            c.execute("UPDATE tasks SET status='READY' WHERE project_id=? AND NOT EXISTS (SELECT 1 FROM task_dependencies d JOIN tasks p ON p.id=d.depends_on WHERE d.task_id=tasks.id AND p.status!='COMPLETED')",(project_id,))
            rows=c.execute("SELECT * FROM tasks WHERE project_id=? ORDER BY created_at",(project_id,)).fetchall()
        return [self.task(r) for r in rows]

    def task(self, r):
        return {"id":r["id"],"project_id":r["project_id"],"title":r["title"],"description":r["description"],"acceptance":r["acceptance"],"capabilities":json.loads(r["capabilities"]),"depends":json.loads(r["depends"]),"status":r["status"],"version":r["version"],"worker_id":r["worker_id"],"attempts":r["attempts"]}

    def claim(self, project_id: str, worker_id: str, lease_seconds=60):
        token=str(uuid.uuid4()); expiry=datetime.now(timezone.utc)+timedelta(seconds=lease_seconds)
        with self.db() as c:
            w=c.execute("SELECT * FROM workers WHERE id=? AND project_id=? AND online=1",(worker_id,project_id)).fetchone()
            if not w: raise KeyError("worker not registered")
            caps=set(json.loads(w["capabilities"]))
            c.execute("UPDATE workers SET heartbeat=? WHERE id=?",(now(),worker_id))
            expired=c.execute("SELECT id,attempts FROM tasks WHERE project_id=? AND status IN ('ASSIGNED','RUNNING','CHECKPOINTING') AND lease_until < ?",(project_id,now())).fetchall()
            for old in expired:
                next_state="FAILED" if old["attempts"] >= 3 else "READY"
                c.execute("UPDATE tasks SET status=?,worker_id=NULL,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=?",(next_state,old["id"]))
                self.event(c,project_id,"task.lease_expired",{"task_id":old["id"],"state":next_state})
            candidates=c.execute("SELECT t.* FROM tasks t WHERE t.project_id=? AND t.status='READY' AND NOT EXISTS(SELECT 1 FROM task_dependencies d JOIN tasks p ON p.id=d.depends_on WHERE d.task_id=t.id AND p.status!='COMPLETED') ORDER BY t.created_at",(project_id,)).fetchall()
            for r in candidates:
                if not set(json.loads(r["capabilities"])) <= caps: continue
                version=r["version"]+1
                changed=c.execute("UPDATE tasks SET status='ASSIGNED',worker_id=?,lease_token=?,lease_until=?,version=?,attempts=attempts+1 WHERE id=? AND status='READY' AND version=?",(worker_id,token,expiry.isoformat(),version,r["id"],r["version"]))
                if changed.rowcount:
                    self.event(c,project_id,"task.assigned",{"task_id":r["id"],"worker_id":worker_id,"version":version})
                    out=c.execute("SELECT * FROM tasks WHERE id=?",(r["id"],)).fetchone()
                    return {**self.task(out),"lease_token":token,"lease_until":expiry.isoformat()}
        return None

    def transition(self, task_id, worker_id, token, version, state):
        if state not in STATES: raise ValueError("unknown task state")
        if state=="COMPLETED": raise PermissionError("task completion requires explicit reviewer approval")
        with self.db() as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if (r["worker_id"],r["lease_token"],r["version"]) != (worker_id,token,version): raise PermissionError("stale or invalid assignment lease")
            if r["lease_until"] and r["lease_until"] < now(): raise PermissionError("assignment lease expired")
            if state not in TRANSITIONS[r["status"]]: raise ValueError(f"invalid transition {r['status']} -> {state}")
            c.execute("UPDATE tasks SET status=? WHERE id=? AND version=? AND lease_token=?",(state,task_id,version,token))
            self.event(c,r["project_id"],"task.state",{"task_id":task_id,"state":state,"version":version})
    def review(self, task_id: str, decision: str):
        if decision not in {"approve","reject"}: raise ValueError("decision must be approve or reject")
        with self.db() as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if r["status"]!="VALIDATING": raise ValueError("task is not awaiting review")
            if decision=="approve":
                c.execute("UPDATE tasks SET status='COMPLETED' WHERE id=? AND status='VALIDATING'",(task_id,))
                c.execute("UPDATE tasks SET status='READY' WHERE project_id=? AND status='PENDING' AND NOT EXISTS(SELECT 1 FROM task_dependencies d JOIN tasks p ON p.id=d.depends_on WHERE d.task_id=tasks.id AND p.status!='COMPLETED')",(r["project_id"],))
            else:
                c.execute("UPDATE tasks SET status='READY',worker_id=NULL,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=? AND status='VALIDATING'",(task_id,))
            self.event(c,r["project_id"],"task.reviewed",{"task_id":task_id,"decision":decision})
            return {"task_id":task_id,"status":"COMPLETED" if decision=="approve" else "READY"}

    def heartbeat(self, task_id: str, worker_id: str, token: str, version: int, lease_seconds: int = 60):
        expiry=(datetime.now(timezone.utc)+timedelta(seconds=lease_seconds)).isoformat()
        with self.db() as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if (r["worker_id"],r["lease_token"],r["version"]) != (worker_id,token,version): raise PermissionError("stale or invalid assignment lease")
            if r["status"] not in {"ASSIGNED","RUNNING","CHECKPOINTING"}: raise ValueError("task is not active")
            if r["lease_until"] and r["lease_until"] < now(): raise PermissionError("assignment lease expired")
            c.execute("UPDATE tasks SET lease_until=? WHERE id=? AND version=? AND lease_token=?",(expiry,task_id,version,token))
            c.execute("UPDATE workers SET heartbeat=? WHERE id=?",(now(),worker_id))
            return {"task_id":task_id,"lease_until":expiry,"version":version}

    def save_checkpoint(self, task_id: str, worker_id: str, token: str, version: int, branch: str | None, commit_hash: str | None, artifact: str, sha256: str):
        if len(artifact.encode("utf-8")) > 10_000_000: raise ValueError("checkpoint exceeds 10 MB")
        if contains_potential_secret(artifact): raise ValueError("checkpoint withheld because it may contain credentials or sensitive files")
        actual=hashlib.sha256(artifact.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(actual,sha256): raise ValueError("checkpoint integrity check failed")
        with self.db() as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if (r["worker_id"],r["lease_token"],r["version"]) != (worker_id,token,version): raise PermissionError("stale or invalid assignment lease")
            if r["lease_until"] and r["lease_until"] < now(): raise PermissionError("assignment lease expired")
            cid=str(uuid.uuid4())
            c.execute("INSERT INTO checkpoints VALUES(?,?,?,?,?,?,?,?,?)",(cid,task_id,worker_id,version,branch,commit_hash,artifact,actual,now()))
            self.event(c,r["project_id"],"checkpoint.saved",{"task_id":task_id,"checkpoint_id":cid,"version":version,"sha256":actual})
            return {"id":cid,"task_id":task_id,"worker_id":worker_id,"version":version,"branch":branch,"commit_hash":commit_hash,"sha256":actual}

    def latest_checkpoint(self, task_id: str):
        with self.db() as c:
            r=c.execute("SELECT * FROM checkpoints WHERE task_id=? ORDER BY created_at DESC LIMIT 1",(task_id,)).fetchone()
            if not r:return None
            actual=hashlib.sha256(r["patch"].encode("utf-8")).hexdigest()
            if not hmac.compare_digest(actual,r["sha256"]): raise ValueError("stored checkpoint integrity check failed")
            return {"id":r["id"],"task_id":task_id,"worker_id":r["worker_id"],"version":r["version"],"branch":r["branch"],"commit_hash":r["commit_hash"],"artifact":r["patch"],"sha256":actual,"created_at":r["created_at"]}

    def list_tasks(self, project_id):
        with self.db() as c: return [self.task(r) for r in c.execute("SELECT * FROM tasks WHERE project_id=? ORDER BY created_at",(project_id,))]
