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
        self.event_sink=None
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
        event={"schema_version":1,"event_id":str(uuid.uuid4()),"event_type":kind,"project_id":project_id,"timestamp":now(),"payload":payload}
        c.execute("INSERT INTO events VALUES(?,?,?,?,?)", (event["event_id"], project_id, kind, json.dumps(payload), event["timestamp"]))
        if self.event_sink:self.event_sink(project_id,event)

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
        wid = str(uuid.uuid4())
        with self.db() as c:
            if not c.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone(): raise KeyError("project not found")
            c.execute("INSERT INTO workers VALUES(?,?,?,?,?,?,1)", (wid,project_id,name,provider,json.dumps(sorted(set(capabilities))),now()))
            self.event(c,project_id,"worker.registered",{"worker_id":wid,"provider":provider})
        return {"id":wid,"project_id":project_id,"name":name,"provider":provider,"capabilities":sorted(set(capabilities))}

    def list_workers(self, project_id: str) -> list[dict]:
        with self.db() as c:
            rows=c.execute("SELECT w.*,t.id current_task_id,t.title current_task_title FROM workers w LEFT JOIN tasks t ON t.worker_id=w.id AND t.status IN ('ASSIGNED','RUNNING','CHECKPOINTING','VALIDATING') WHERE w.project_id=? ORDER BY w.name",(project_id,)).fetchall()
            return [{"id":r["id"],"project_id":r["project_id"],"name":r["name"],"provider":r["provider"],"capabilities":json.loads(r["capabilities"]),"status":"online" if r["online"] else "offline","last_heartbeat":r["heartbeat"],"current_task_id":r["current_task_id"],"current_task_title":r["current_task_title"]} for r in rows]

    def deactivate_worker(self, project_id: str, worker_id: str):
        with self.db() as c:
            r=c.execute("SELECT id FROM workers WHERE id=? AND project_id=?",(worker_id,project_id)).fetchone()
            if not r: raise KeyError("worker not found")
            c.execute("UPDATE workers SET online=0 WHERE id=?",(worker_id,))
            active=c.execute("SELECT id FROM tasks WHERE worker_id=? AND status IN ('ASSIGNED','RUNNING','CHECKPOINTING')",(worker_id,)).fetchall()
            for task in active:
                c.execute("UPDATE tasks SET status='READY',worker_id=NULL,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=?",(task["id"],))
                self.event(c,project_id,"task.reassigned",{"task_id":task["id"],"reason":"worker deactivated"})
            self.event(c,project_id,"worker.disconnected",{"worker_id":worker_id})
            return {"worker_id":worker_id,"status":"offline","reassigned":len(active)}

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

    def claim(self, project_id: str, worker_id: str, lease_seconds=60, task_id: str | None=None):
        token=str(uuid.uuid4()); expiry=datetime.now(timezone.utc)+timedelta(seconds=lease_seconds)
        with self.db() as c:
            w=c.execute("SELECT * FROM workers WHERE id=? AND project_id=? AND online=1",(worker_id,project_id)).fetchone()
            if not w: raise KeyError("worker not registered")
            caps=set(json.loads(w["capabilities"]))
            c.execute("UPDATE workers SET heartbeat=? WHERE id=?",(now(),worker_id))
            self.event(c,project_id,"worker.heartbeat",{"worker_id":worker_id,"task_id":task_id})
            expired=c.execute("SELECT id,attempts FROM tasks WHERE project_id=? AND status IN ('ASSIGNED','RUNNING','CHECKPOINTING') AND lease_until < ?",(project_id,now())).fetchall()
            for old in expired:
                next_state="FAILED" if old["attempts"] >= 3 else "READY"
                c.execute("UPDATE tasks SET status=?,worker_id=NULL,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=?",(next_state,old["id"]))
                self.event(c,project_id,"task.lease_expired",{"task_id":old["id"],"state":next_state})
            query="SELECT t.* FROM tasks t WHERE t.project_id=? AND t.status='READY' AND NOT EXISTS(SELECT 1 FROM task_dependencies d JOIN tasks p ON p.id=d.depends_on WHERE d.task_id=t.id AND p.status!='COMPLETED')"
            args=[project_id]
            if task_id:query+=" AND t.id=?";args.append(task_id)
            candidates=c.execute(query+" ORDER BY t.created_at",args).fetchall()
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
            kind={"RUNNING":"task.started","FAILED":"task.failed","CANCELLED":"task.cancelled"}.get(state,"task.updated")
            self.event(c,r["project_id"],kind,{"task_id":task_id,"state":state,"version":version})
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
            checkpoint=c.execute("SELECT id FROM checkpoints WHERE task_id=? ORDER BY created_at DESC LIMIT 1",(task_id,)).fetchone()
            if checkpoint:
                status="approved" if decision=="approve" else "rejected"
                c.execute("UPDATE checkpoints SET review_status=? WHERE id=?",(status,checkpoint["id"]))
                c.execute("INSERT INTO checkpoint_reviews VALUES(?,?,?,?)",(str(uuid.uuid4()),checkpoint["id"],decision,now()))
            self.event(c,r["project_id"],"task.reviewed",{"task_id":task_id,"decision":decision})
            if decision=="approve":self.event(c,r["project_id"],"task.completed",{"task_id":task_id})
            return {"task_id":task_id,"status":"COMPLETED" if decision=="approve" else "READY","checkpoint_id":checkpoint["id"] if checkpoint else None}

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
            self.event(c,r["project_id"],"worker.heartbeat",{"worker_id":worker_id,"task_id":task_id,"lease_until":expiry})
            return {"task_id":task_id,"lease_until":expiry,"version":version}

    def save_checkpoint(self, task_id: str, worker_id: str, token: str, version: int, branch: str | None, commit_hash: str | None, artifact: str, sha256: str, *, summary: str="", changed_files: list[str] | None=None):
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
        with self.db() as c:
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
        if contains_potential_secret(artifact): raise ValueError("checkpoint withheld because it may contain credentials or sensitive files")
        actual=hashlib.sha256(artifact.encode()).hexdigest()
        if not hmac.compare_digest(actual,sha256): raise ValueError("checkpoint integrity check failed")
        with self.db() as c:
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
        allowed={"title","description","acceptance","capabilities","depends"}
        if not values or not set(values)<=allowed: raise ValueError("invalid task fields")
        with self.db() as c:
            task=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not task:raise KeyError("task not found")
            if task["status"] not in {"PENDING","READY","BLOCKED","FAILED"}:raise ValueError("task cannot be edited while active or complete")
            newdeps=values.get("depends")
            if newdeps is not None:
                if task_id in newdeps:raise ValueError("task cannot depend on itself")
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
                values["status"]="READY" if all((c.execute("SELECT status FROM tasks WHERE id=?",(dep,)).fetchone()[0]=="COMPLETED") for dep in newdeps) else "PENDING"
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
        with self.db() as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if r["status"] not in {"PENDING","READY","ASSIGNED","RUNNING","CHECKPOINTING","WAITING","BLOCKED","FAILED"}: raise ValueError("task cannot be cancelled in its current state")
            c.execute("UPDATE tasks SET status='CANCELLED',worker_id=NULL,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=?",(task_id,))
            self.event(c,r["project_id"],"task.cancelled",{"task_id":task_id})
            return {"task_id":task_id,"status":"CANCELLED"}

    def retry_task(self, task_id: str):
        with self.db() as c:
            r=c.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
            if not r: raise KeyError("task not found")
            if r["status"] not in {"FAILED","BLOCKED"}: raise ValueError("only failed or blocked tasks can be retried")
            if r["attempts"] >= 5: raise ValueError("task retry limit reached")
            waiting=c.execute("SELECT 1 FROM task_dependencies d JOIN tasks p ON p.id=d.depends_on WHERE d.task_id=? AND p.status!='COMPLETED' LIMIT 1",(task_id,)).fetchone()
            state="BLOCKED" if waiting else "READY"
            c.execute("UPDATE tasks SET status=?,worker_id=NULL,lease_token=NULL,lease_until=NULL,version=version+1 WHERE id=?",(state,task_id))
            self.event(c,r["project_id"],"task.retried",{"task_id":task_id,"status":state})
            return {"task_id":task_id,"status":state}
