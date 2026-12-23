from __future__ import annotations

import hashlib
import hmac
import os
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .store import Store
from .providers import provider_info

DATA = Path(os.environ.get("AGENTMESH_DATA", "./.agentmesh"))
TOKEN = os.environ.get("AGENTMESH_TOKEN", "")
store = Store(DATA / "agentmesh.sqlite3")
app = FastAPI(title="AgentMesh", version="0.1.0")

def authorized(authorization: str | None = Header(default=None)):
    if not TOKEN:
        raise HTTPException(503, "Set AGENTMESH_TOKEN before starting the coordinator")
    supplied = authorization.removeprefix("Bearer ") if authorization else ""
    if not hmac.compare_digest(supplied, TOKEN): raise HTTPException(401, "invalid coordinator token")

class ProjectIn(BaseModel): name: str = Field(min_length=1,max_length=120); root: str = Field(min_length=1)
class WorkerIn(BaseModel): name: str = Field(min_length=1,max_length=120); provider: str; capabilities: list[str] = []
class TaskIn(BaseModel): key: str; title: str; description: str = ""; acceptance: str = ""; capabilities: list[str] = []; depends: list[str] = []
class PlanIn(BaseModel): tasks: list[TaskIn] = Field(min_length=1)
class ClaimIn(BaseModel): worker_id: str; lease_seconds: int = Field(default=60,ge=5,le=900)
class TransitionIn(BaseModel): worker_id: str; lease_token: str; version: int; state: Literal["RUNNING","CHECKPOINTING","VALIDATING","WAITING","FAILED","CANCELLED"]
class CheckpointIn(BaseModel): worker_id: str; lease_token: str; version: int; branch: str | None = None; commit_hash: str | None = None; artifact: str = Field(max_length=10_000_000); sha256: str
class HeartbeatIn(BaseModel): worker_id: str; lease_token: str; version: int; lease_seconds: int = Field(default=60,ge=5,le=900)
class ReviewIn(BaseModel): decision: Literal["approve","reject"]

@app.get("/health")
def health(): return {"status":"ok"}

@app.get("/api/providers", dependencies=[Depends(authorized)])
def providers(): return {"providers":[p.__dict__ for p in provider_info()]}

@app.post("/api/projects", dependencies=[Depends(authorized)])
def create_project(body: ProjectIn):
    root=Path(body.root).expanduser().resolve()
    if not root.exists() or not root.is_dir(): raise HTTPException(422,"project root must be an existing directory")
    return store.create_project(body.name, str(root))

@app.get("/api/projects/{project_id}", dependencies=[Depends(authorized)])
def get_project(project_id: str):
    project=store.get_project(project_id)
    if not project: raise HTTPException(404,"project not found")
    return project

@app.post("/api/projects/{project_id}/workers", dependencies=[Depends(authorized)])
def register(project_id: str, body: WorkerIn):
    try: return store.register_worker(project_id,body.name,body.provider,body.capabilities)
    except KeyError as e: raise HTTPException(404,str(e))

@app.post("/api/projects/{project_id}/tasks", dependencies=[Depends(authorized)])
def create_plan(project_id: str, body: PlanIn):
    try: return {"tasks":store.create_tasks(project_id,[t.model_dump() for t in body.tasks])}
    except KeyError as e: raise HTTPException(404,str(e))
    except ValueError as e: raise HTTPException(422,str(e))

@app.get("/api/projects/{project_id}/tasks", dependencies=[Depends(authorized)])
def tasks(project_id: str): return {"tasks":store.list_tasks(project_id)}

@app.post("/api/projects/{project_id}/claim", dependencies=[Depends(authorized)])
def claim(project_id: str, body: ClaimIn):
    try: return {"task":store.claim(project_id,body.worker_id,body.lease_seconds)}
    except KeyError as e: raise HTTPException(404,str(e))

@app.post("/api/tasks/{task_id}/transition", dependencies=[Depends(authorized)])
def transition(task_id: str, body: TransitionIn):
    try:
        store.transition(task_id,body.worker_id,body.lease_token,body.version,body.state)
        return {"ok":True}
    except KeyError as e: raise HTTPException(404,str(e))
    except PermissionError as e: raise HTTPException(409,str(e))
    except ValueError as e: raise HTTPException(409,str(e))

@app.post("/api/tasks/{task_id}/checkpoints", dependencies=[Depends(authorized)])
def checkpoint(task_id: str, body: CheckpointIn):
    try: return store.save_checkpoint(task_id,body.worker_id,body.lease_token,body.version,body.branch,body.commit_hash,body.artifact,body.sha256)
    except KeyError as e: raise HTTPException(404,str(e))
    except PermissionError as e: raise HTTPException(409,str(e))
    except ValueError as e: raise HTTPException(422,str(e))

@app.post("/api/tasks/{task_id}/heartbeat", dependencies=[Depends(authorized)])
def heartbeat(task_id: str, body: HeartbeatIn):
    try: return store.heartbeat(task_id,body.worker_id,body.lease_token,body.version,body.lease_seconds)
    except KeyError as e: raise HTTPException(404,str(e))
    except PermissionError as e: raise HTTPException(409,str(e))
    except ValueError as e: raise HTTPException(409,str(e))

@app.get("/api/tasks/{task_id}/checkpoints/latest", dependencies=[Depends(authorized)])
def latest_checkpoint(task_id: str):
    try: return {"checkpoint":store.latest_checkpoint(task_id)}
    except ValueError as e: raise HTTPException(500,str(e))

@app.post("/api/tasks/{task_id}/review", dependencies=[Depends(authorized)])
def review(task_id: str, body: ReviewIn):
    try: return store.review(task_id,body.decision)
    except KeyError as e: raise HTTPException(404,str(e))
    except ValueError as e: raise HTTPException(409,str(e))

