from __future__ import annotations

import asyncio
import difflib
import hashlib
import hmac
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .events import EventBus
from .diagnostics import log_event
from .scheduler import Scheduler
from .providers import provider_info
from .store import Store
from .worktrees import WorktreeError, Worktrees, git
from .results import human_summary
from .integration import Integrations
from .preview import Previews, verify_project
from .delivery import Delivery
from .github_delivery import DeliveryError, GitHubDelivery
from .resources import sample_resources
from .project_inspection import inspect_project

DATA = Path(os.environ.get("AGENTMESH_DATA", "./.agentmesh")).expanduser().resolve()
WORKTREE_ROOT = Path(os.environ.get("AGENTMESH_WORKTREES", str(DATA / "worktrees"))).expanduser().resolve()
TOKEN = os.environ.get("AGENTMESH_TOKEN", "")
store = Store(DATA / "agentmesh.sqlite3")
bus = EventBus()
store.event_sink = bus.publish
app = FastAPI(title="AgentMesh", version="0.2.0")
API_VERSION = "2.6"
scheduler = Scheduler(store, WORKTREE_ROOT)
integrations = Integrations(store)
previews = Previews(store)
delivery = Delivery()
github_delivery = GitHubDelivery()
FRONTEND = Path(__file__).resolve().parent / "static" / "index.html"

@app.middleware("http")
async def request_diagnostics(request, call_next):
    started=time.monotonic()
    try:
        response=await call_next(request)
    except Exception as exc:
        log_event("api.failed",method=request.method,error_type=type(exc).__name__)
        raise
    route=request.scope.get("route")
    log_event("api.request",method=request.method,route=getattr(route,"path","unmatched"),
              status=response.status_code,duration_ms=round((time.monotonic()-started)*1000,1))
    return response


def authorized(authorization: str | None = Header(default=None)):
    if not TOKEN:
        raise HTTPException(503, "Set AGENTMESH_TOKEN before starting the coordinator")
    supplied = authorization.removeprefix("Bearer ") if authorization else ""
    if not hmac.compare_digest(supplied, TOKEN):
        raise HTTPException(401, "invalid coordinator token")


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    root: str = Field(min_length=1)
    initialize: bool = False
class WorkerIn(BaseModel): name: str = Field(min_length=1, max_length=120); provider: str; capabilities: list[str] = []
class WorkerPatch(BaseModel): name: str | None = Field(default=None, min_length=1, max_length=120); capabilities: list[str] | None = None
class TaskIn(BaseModel): key: str; title: str; description: str = ""; acceptance: str = ""; capabilities: list[str] = []; depends: list[str] = []; priority: Literal["critical", "high", "normal", "low"] = "normal"; require_applied_dependencies: bool = False
class PlanIn(BaseModel): tasks: list[TaskIn] = Field(min_length=1)
class ClaimIn(BaseModel): worker_id: str; lease_seconds: int = Field(default=60, ge=5, le=900); task_id: str | None = None
class AssignIn(ClaimIn): task_id: str
class TransitionIn(BaseModel): worker_id: str; lease_token: str; version: int; state: Literal["RUNNING", "CHECKPOINTING", "VALIDATING", "WAITING", "FAILED", "CANCELLED"]
class CheckpointIn(BaseModel): worker_id: str; lease_token: str; version: int; branch: str | None = None; commit_hash: str | None = None; artifact: str = Field(max_length=10_000_000); sha256: str; summary: str = ""; changed_files: list[str] = []
class HeartbeatIn(BaseModel): worker_id: str; lease_token: str; version: int; lease_seconds: int = Field(default=60, ge=5, le=900)
class ProgressIn(HeartbeatIn): stage: Literal["execution started", "execution finished"]
class ReviewIn(BaseModel): decision: Literal["approve", "reject"]
class ManualCheckpointIn(BaseModel): branch: str; commit_hash: str; artifact: str = Field(max_length=10_000_000); sha256: str; summary: str = ""; changed_files: list[str] = []
class TaskPatch(BaseModel): title: str | None = None; description: str | None = None; acceptance: str | None = None; capabilities: list[str] | None = None; depends: list[str] | None = None; priority: Literal["critical", "high", "normal", "low"] | None = None
class AutoAssignIn(BaseModel): task_id: str | None = None
class RestoreIn(BaseModel): checkpoint_id: str
class DeliveryCommit(BaseModel): paths: list[str]; message: str; confirmed: bool = False
class DeliveryPush(BaseModel): remote: str = "origin"; branch: str; confirmed: bool = False
class DeliveryBranch(BaseModel): name: str; confirmed: bool = False
class GitHubPrepare(BaseModel): remote: str = "origin"
class GitHubConfirm(BaseModel): confirmed: bool = False
class ExecutionDetailsIn(HeartbeatIn): kind: Literal["context", "continuation"]; details: dict
class HandoffIn(BaseModel): worker_id: str; source_version: int = Field(ge=1); confirmed: bool = False
class RequestPlanIn(BaseModel): goal: str = Field(min_length=1, max_length=4000); preview_only: bool = True


@app.on_event("startup")
async def bind_events():
    bus.bind(asyncio.get_running_loop())
    integrations.recover()
    scheduler.start()

@app.on_event("shutdown")
async def stop_scheduler():
    await scheduler.stop()
    previews.close()


@app.get("/")
def dashboard():
    if not FRONTEND.is_file(): raise HTTPException(404, "dashboard assets are missing")
    return FileResponse(FRONTEND)


@app.get("/health")
def health():
    counts=store.health_counts()
    return {"status":"ok","api_version":API_VERSION,"database":"connected","scheduler":"running" if scheduler.active else "stopped",**counts}


@app.get("/api/providers", dependencies=[Depends(authorized)])
def providers(): return {"providers": [p.__dict__ for p in provider_info()]}


@app.get("/api/resources", dependencies=[Depends(authorized)])
def resources():
    return {**sample_resources(WORKTREE_ROOT), **store.health_counts(),
            "executions": len(scheduler.running), "concurrency": scheduler.concurrency}


@app.get("/api/projects/{project_id}/inspection", dependencies=[Depends(authorized)])
def project_inspection(project_id: str):
    return operation(inspect_project, project_root(project_id))


@app.post("/api/projects/{project_id}/request-plan", dependencies=[Depends(authorized)])
def request_plan(project_id: str, body: RequestPlanIn):
    project_root(project_id)
    goal = body.goal.strip()
    if not goal:
        raise HTTPException(422, "Write a project request.")
    tasks = [
        {"key": "backend", "title": "Implement data and service changes", "priority": "high", "capabilities": ["coding"],
         "description": goal + "\nWork on service, data, and endpoint behavior. Coordinate the public interface in the checkpoint.",
         "acceptance": "Service behavior meets the request and has relevant checks."},
        {"key": "frontend", "title": "Implement the user interface", "priority": "high", "capabilities": ["coding"],
         "description": goal + "\nWork on user-facing files. Record any expected service interface in the checkpoint.",
         "acceptance": "User-facing behavior meets the request and has relevant checks."},
        {"key": "verification", "title": "Verify the full workflow", "depends": ["backend", "frontend"],
         "require_applied_dependencies": True, "capabilities": ["coding"],
         "description": goal + "\nCheck that the relevant approved changes have been applied before running integrated tests.",
         "acceptance": "The integrated workflow is exercised with recorded tests and any blocking issue is explicit."},
    ]
    return {"tasks": tasks if body.preview_only else operation(store.create_tasks, project_id, tasks),
            "preview_only": body.preview_only}


@app.post("/api/projects", dependencies=[Depends(authorized)])
def create_project(body: ProjectIn):
    folder = Path(body.root).expanduser()
    if body.initialize:
        try:
            folder.mkdir()
        except FileExistsError as exc:
            raise HTTPException(409, "Choose a new project folder. This path already exists.") from exc
        except OSError as exc:
            raise HTTPException(422, "Could not create the project folder. Check its parent and permissions.") from exc
        root = folder.resolve()
        try:
            git(root, "init", "-b", "main", "--template=")
            git(root, "-c", "user.name=AgentMesh", "-c", "user.email=agentmesh@localhost",
                "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m", "Initialize project")
        except (WorktreeError, OSError) as exc:
            raise HTTPException(422, "The folder was created, but Git initialization failed. Check Git and choose another folder or register it after repair.") from exc
    else:
        root = folder.resolve()
    if not root.exists() or not root.is_dir(): raise HTTPException(422, "project root must be an existing directory")
    return store.create_project(body.name, str(root))


@app.get("/api/projects", dependencies=[Depends(authorized)])
def projects(): return {"projects": store.list_projects()}


@app.get("/api/projects/{project_id}", dependencies=[Depends(authorized)])
def get_project(project_id: str):
    project = store.get_project(project_id)
    if not project: raise HTTPException(404, "project not found")
    return project


@app.post("/api/projects/{project_id}/workers", dependencies=[Depends(authorized)])
def register(project_id: str, body: WorkerIn):
    try: return store.register_worker(project_id, body.name, body.provider, body.capabilities)
    except KeyError as e: raise HTTPException(404, str(e))
    except ValueError as e: raise HTTPException(422, str(e))


@app.get("/api/projects/{project_id}/workers", dependencies=[Depends(authorized)])
def workers(project_id: str): return {"workers": store.list_workers(project_id)}


@app.get("/api/projects/{project_id}/workers/{worker_id}", dependencies=[Depends(authorized)])
def worker_details(project_id: str, worker_id: str):
    worker=store.get_worker(project_id,worker_id)
    if not worker: raise HTTPException(404,"worker not found")
    return worker

@app.patch("/api/projects/{project_id}/workers/{worker_id}", dependencies=[Depends(authorized)])
def update_worker(project_id: str, worker_id: str, body: WorkerPatch):
    try: return store.update_worker(project_id,worker_id,body.model_dump(exclude_none=True))
    except KeyError as e: raise HTTPException(404,str(e))
    except ValueError as e: raise HTTPException(422,str(e))

@app.post("/api/projects/{project_id}/workers/{worker_id}/online", dependencies=[Depends(authorized)])
def online_worker(project_id: str, worker_id: str):
    try: return store.set_worker_online(project_id,worker_id,True)
    except KeyError as e: raise HTTPException(404,str(e))

@app.post("/api/projects/{project_id}/workers/{worker_id}/offline", dependencies=[Depends(authorized)])
def offline_worker(project_id: str, worker_id: str):
    try: return store.set_worker_online(project_id,worker_id,False)
    except KeyError as e: raise HTTPException(404,str(e))

@app.delete("/api/projects/{project_id}/workers/{worker_id}", dependencies=[Depends(authorized)])
def delete_worker(project_id: str, worker_id: str):
    try: return store.delete_worker(project_id, worker_id)
    except KeyError as e: raise HTTPException(404, str(e))


@app.post("/api/projects/{project_id}/tasks", dependencies=[Depends(authorized)])
def create_plan(project_id: str, body: PlanIn):
    try: return {"tasks": store.create_tasks(project_id, [t.model_dump() for t in body.tasks])}
    except KeyError as e: raise HTTPException(404, str(e))
    except ValueError as e: raise HTTPException(422, str(e))


@app.get("/api/projects/{project_id}/tasks", dependencies=[Depends(authorized)])
def tasks(project_id: str): return {"tasks": store.list_tasks(project_id)}


@app.patch("/api/tasks/{task_id}", dependencies=[Depends(authorized)])
def update_task(task_id: str, body: TaskPatch):
    try: return store.update_task(task_id, body.model_dump(exclude_unset=True))
    except KeyError as e: raise HTTPException(404, str(e))
    except ValueError as e: raise HTTPException(409, str(e))


@app.post("/api/tasks/{task_id}/cancel", dependencies=[Depends(authorized)])
def cancel_task(task_id: str):
    try: return store.cancel_task(task_id)
    except KeyError as e: raise HTTPException(404, str(e))
    except ValueError as e: raise HTTPException(409, str(e))


@app.post("/api/tasks/{task_id}/retry", dependencies=[Depends(authorized)])
def retry_task(task_id: str):
    try: return store.retry_task(task_id)
    except KeyError as e: raise HTTPException(404, str(e))
    except ValueError as e: raise HTTPException(409, str(e))


@app.post("/api/projects/{project_id}/claim", dependencies=[Depends(authorized)])
def claim(project_id: str, body: ClaimIn):
    try: return {"task": store.claim(project_id, body.worker_id, body.lease_seconds, body.task_id)}
    except KeyError as e: raise HTTPException(404, str(e))


@app.post("/api/projects/{project_id}/assign", dependencies=[Depends(authorized)])
def assign(project_id: str, body: AssignIn):
    try: return {"task": store.assign_task(project_id, body.worker_id, body.task_id)}
    except KeyError as e: raise HTTPException(404, str(e))
    except ValueError as e: raise HTTPException(409,str(e))


@app.post("/api/tasks/{task_id}/transition", dependencies=[Depends(authorized)])
def transition(task_id: str, body: TransitionIn):
    try:
        store.transition(task_id, body.worker_id, body.lease_token, body.version, body.state)
        return {"ok": True}
    except KeyError as e: raise HTTPException(404, str(e))
    except (PermissionError, ValueError) as e: raise HTTPException(409, str(e))


@app.post("/api/tasks/{task_id}/checkpoints", dependencies=[Depends(authorized)])
def checkpoint(task_id: str, body: CheckpointIn):
    try: return store.save_checkpoint(task_id, body.worker_id, body.lease_token, body.version, body.branch, body.commit_hash, body.artifact, body.sha256, summary=body.summary, changed_files=body.changed_files)
    except KeyError as e: raise HTTPException(404, str(e))
    except PermissionError as e: raise HTTPException(409, str(e))
    except ValueError as e: raise HTTPException(422, str(e))


@app.post("/api/tasks/{task_id}/heartbeat", dependencies=[Depends(authorized)])
def heartbeat(task_id: str, body: HeartbeatIn):
    try: return store.heartbeat(task_id, body.worker_id, body.lease_token, body.version, body.lease_seconds)
    except KeyError as e: raise HTTPException(404, str(e))
    except (PermissionError, ValueError) as e: raise HTTPException(409, str(e))

@app.post("/api/tasks/{task_id}/progress", dependencies=[Depends(authorized)])
def progress(task_id: str, body: ProgressIn):
    try:
        store.heartbeat(task_id,body.worker_id,body.lease_token,body.version,body.lease_seconds)
        store.execution_event(task_id,body.worker_id,"task.progress",{"stage":body.stage})
        return {"ok":True}
    except KeyError as e: raise HTTPException(404,str(e))
    except (PermissionError,ValueError) as e: raise HTTPException(409,str(e))

@app.get("/api/tasks/{task_id}/logs", dependencies=[Depends(authorized)])
def task_logs(task_id: str):
    task=store.get_task(task_id)
    if not task: raise HTTPException(404,"task not found")
    return {"events":store.task_events(task["project_id"],task_id)}

@app.get("/api/tasks/{task_id}/result", dependencies=[Depends(authorized)])
def task_result(task_id: str):
    task=store.get_task(task_id)
    if not task: raise HTTPException(404,"task not found")
    events=store.task_events(task["project_id"],task_id)
    checkpoint=store.latest_checkpoint(task_id)
    path=next((e["payload"].get("path") for e in reversed(events) if e["event_type"]=="task.worktree"),None)
    if checkpoint and not path and checkpoint["branch"]:
        project=store.get_project(task["project_id"])
        try:
            current=None
            for line in git(Path(project["root"]),"worktree","list","--porcelain").splitlines():
                if line.startswith("worktree "): current=line[9:]
                elif line=="branch refs/heads/"+checkpoint["branch"]: path=current; break
        except (WorktreeError,OSError): pass
    result=None
    if checkpoint:
        result={"checkpoint_id":checkpoint["id"],"summary":human_summary(checkpoint["summary"]),
                "files":checkpoint["changed_files"],"branch":checkpoint["branch"],"commit":checkpoint["commit_hash"]}
    return {"task":task,"result":result,"worktree_path":path,"events":events}


@app.get("/api/tasks/{task_id}/context", dependencies=[Depends(authorized)])
def task_context(task_id: str):
    return operation(store.execution_details, task_id)


@app.post("/api/tasks/{task_id}/context", dependencies=[Depends(authorized)])
def record_task_context(task_id: str, body: ExecutionDetailsIn):
    try:
        return store.record_execution_details(task_id, body.worker_id, body.lease_token, body.version,
                                              body.kind, body.details)
    except PermissionError as exc:
        raise HTTPException(409, str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(404, exc.args[0]) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/tasks/{task_id}/handoff", dependencies=[Depends(authorized)])
def handoff_task(task_id: str, body: HandoffIn):
    if not body.confirmed:
        raise HTTPException(409, "Confirm the target worker before resuming the task.")
    return operation(store.handoff, task_id, body.worker_id, body.source_version)


@app.get("/api/tasks/{task_id}/checkpoints/latest", dependencies=[Depends(authorized)])
def latest_checkpoint(task_id: str):
    try: return {"checkpoint": store.latest_checkpoint(task_id)}
    except ValueError as e: raise HTTPException(500, str(e))


@app.post("/api/tasks/{task_id}/review", dependencies=[Depends(authorized)])
def review(task_id: str, body: ReviewIn):
    try: return store.review(task_id, body.decision)
    except KeyError as e: raise HTTPException(404, str(e))
    except ValueError as e: raise HTTPException(409, str(e))


@app.post("/api/projects/{project_id}/auto-assign", dependencies=[Depends(authorized)])
def auto_assign(project_id: str, body: AutoAssignIn):
    try:
        return {"task": store.auto_assign(project_id, body.task_id)}
    except KeyError as exc:
        raise HTTPException(404, exc.args[0]) from exc


@app.get("/api/projects/{project_id}/checkpoints", dependencies=[Depends(authorized)])
def list_checkpoints(project_id: str):
    rows=store.list_checkpoints(project_id)
    for row in rows: row["summary"]=human_summary(row["summary"])
    return {"checkpoints":rows}


@app.post("/api/projects/{project_id}/checkpoints/manual", dependencies=[Depends(authorized)])
def manual_checkpoint(project_id: str, task_id: str, body: ManualCheckpointIn):
    task = store.get_task(task_id)
    if not task or task["project_id"] != project_id: raise HTTPException(404, "task not found in project")
    try: return store.create_manual_checkpoint(task_id, body.branch, body.commit_hash, body.artifact, body.sha256, body.summary, body.changed_files)
    except (KeyError, ValueError) as e: raise HTTPException(422, str(e))


@app.get("/api/checkpoints/compare/{first_id}/{second_id}", dependencies=[Depends(authorized)])
def compare_checkpoints(first_id: str, second_id: str):
    try: first, second = store.get_checkpoint(first_id), store.get_checkpoint(second_id)
    except ValueError as e: raise HTTPException(500, str(e))
    if not first or not second: raise HTTPException(404, "checkpoint not found")
    if first["project_id"] != second["project_id"]: raise HTTPException(404, "checkpoint not found")
    diff="".join(difflib.unified_diff(first["artifact"].splitlines(True),second["artifact"].splitlines(True),fromfile=first_id,tofile=second_id))
    return {"first": {k: first[k] for k in ("id", "summary", "changed_files", "review_status")}, "second": {k: second[k] for k in ("id", "summary", "changed_files", "review_status")}, "artifact_diff": diff}


@app.get("/api/checkpoints/{checkpoint_id}", dependencies=[Depends(authorized)])
def get_checkpoint(checkpoint_id: str):
    try: checkpoint = store.get_checkpoint(checkpoint_id)
    except ValueError as e: raise HTTPException(500, str(e))
    if not checkpoint: raise HTTPException(404, "checkpoint not found")
    checkpoint["summary"]=human_summary(checkpoint["summary"])
    return checkpoint


@app.get("/api/checkpoints/{checkpoint_id}/diff", dependencies=[Depends(authorized)])
def checkpoint_diff(checkpoint_id: str):
    try: checkpoint=store.get_checkpoint(checkpoint_id)
    except ValueError as e: raise HTTPException(500, str(e))
    if not checkpoint: raise HTTPException(404, "checkpoint not found")
    artifact = checkpoint["artifact"]
    try:
        document = json.loads(artifact)
    except ValueError:
        document = None
    if isinstance(document, dict) and "patch" in document:
        diff = document["patch"]
        for item in document.get("untracked", []):
            diff += "".join(difflib.unified_diff([], item["content"].splitlines(True),
                                                fromfile="/dev/null", tofile="b/" + item["path"]))
    else:
        diff = artifact
    return {"checkpoint_id": checkpoint_id, "changed_files": checkpoint["changed_files"], "diff": diff}


@app.post("/api/checkpoints/{checkpoint_id}/review", dependencies=[Depends(authorized)])
def review_checkpoint(checkpoint_id: str, body: ReviewIn):
    try: return store.review_checkpoint(checkpoint_id, body.decision)
    except KeyError as e: raise HTTPException(404, str(e))
    except ValueError as e: raise HTTPException(409, str(e))


def project_root(project_id):
    project = store.get_project(project_id)
    if not project: raise HTTPException(404, "project not found")
    return Path(project["root"]).resolve()


def operation(fn, *args, **kwargs):
    try: return fn(*args, **kwargs)
    except KeyError as e: raise HTTPException(404, str(e))
    except (WorktreeError, ValueError, OSError, subprocess.TimeoutExpired) as e: raise HTTPException(409, str(e))


@app.get("/api/checkpoints/{checkpoint_id}/integration", dependencies=[Depends(authorized)])
def integration_status(checkpoint_id: str):
    return operation(integrations.get, checkpoint_id)


@app.get("/api/checkpoints/{checkpoint_id}/integration/diff", dependencies=[Depends(authorized)])
def integration_diff(checkpoint_id: str):
    return operation(integrations.diff, checkpoint_id)


@app.post("/api/checkpoints/{checkpoint_id}/integration/review", dependencies=[Depends(authorized)])
def integration_review(checkpoint_id: str, body: ReviewIn):
    return operation(integrations.review, checkpoint_id, body.decision)


@app.post("/api/checkpoints/{checkpoint_id}/integration/apply", dependencies=[Depends(authorized)])
def integration_apply(checkpoint_id: str):
    return operation(integrations.apply, checkpoint_id)


@app.post("/api/checkpoints/{checkpoint_id}/integration/rollback-worktree", dependencies=[Depends(authorized)])
def integration_rollback_worktree(checkpoint_id: str):
    return operation(integrations.rollback_worktree, checkpoint_id, WORKTREE_ROOT)


@app.get("/api/projects/{project_id}/preview", dependencies=[Depends(authorized)])
def preview_status(project_id: str):
    project_root(project_id)
    return previews.status(project_id)


@app.post("/api/projects/{project_id}/preview/{action}", dependencies=[Depends(authorized)])
def preview_action(project_id: str, action: Literal["start","stop","restart","open","edge"]):
    root = project_root(project_id)
    if action == "stop": return operation(previews.stop, project_id)
    if action == "open": return operation(previews.open, project_id)
    if action == "edge": return operation(previews.open_edge, project_id)
    if action == "restart": operation(previews.stop, project_id)
    return operation(previews.start, project_id, root)


@app.get("/api/projects/{project_id}/preview-logs", dependencies=[Depends(authorized)])
def preview_logs(project_id: str):
    project_root(project_id)
    return {"logs": previews.logs(project_id)}


@app.post("/api/projects/{project_id}/verify", dependencies=[Depends(authorized)])
def verify(project_id: str):
    result = operation(verify_project, project_root(project_id), previews, project_id)
    store.save_project_run(project_id, "verification", result)
    return result


@app.get("/api/projects/{project_id}/verification", dependencies=[Depends(authorized)])
def verification_status(project_id: str):
    project_root(project_id)
    return store.project_run(project_id, "verification") or {}


@app.post("/api/projects/{project_id}/open", dependencies=[Depends(authorized)])
def open_project(project_id: str):
    root = project_root(project_id)
    def open_folder():
        if os.name == "nt": os.startfile(str(root))
        else:
            import webbrowser
            webbrowser.open(root.as_uri())
        return {"path": str(root)}
    return operation(open_folder)


@app.get("/api/projects/{project_id}/delivery", dependencies=[Depends(authorized)])
def delivery_status(project_id: str, remote: str = "origin", refresh: bool = False):
    return operation(delivery.status, project_root(project_id), remote, refresh)


@app.post("/api/projects/{project_id}/delivery/commit", dependencies=[Depends(authorized)])
def delivery_commit(project_id: str, body: DeliveryCommit):
    result = operation(delivery.commit, project_root(project_id), body.paths, body.message, body.confirmed)
    store.save_delivery(project_id, "commit", {"commit": result["commit"], "branch": result["status"]["branch"]})
    return result


@app.post("/api/projects/{project_id}/delivery/push", dependencies=[Depends(authorized)])
def delivery_push(project_id: str, body: DeliveryPush):
    result = operation(delivery.push, project_root(project_id), body.remote, body.branch, body.confirmed)
    store.save_delivery(project_id, "push", {"branch": result["branch"], "remote": body.remote})
    return result


@app.get("/api/projects/{project_id}/delivery/history", dependencies=[Depends(authorized)])
def delivery_history(project_id: str):
    project_root(project_id)
    return {"history": store.delivery_history(project_id)}


@app.post("/api/projects/{project_id}/delivery/branch", dependencies=[Depends(authorized)])
def delivery_branch(project_id: str, body: DeliveryBranch):
    return operation(delivery.create_branch, project_root(project_id), body.name, body.confirmed)


def delivery_http_error(exc):
    error_codes = {"missing_cli": 503, "authentication": 401, "permission": 403}
    return HTTPException(error_codes.get(exc.code, 409),
                         {"code": exc.code, "message": str(exc), "retryable": exc.uncertain})


@app.get("/api/projects/{project_id}/delivery/github/access", dependencies=[Depends(authorized)])
def github_access(project_id: str, remote: str = "origin"):
    try:
        return github_delivery.access(project_root(project_id), remote)
    except DeliveryError as exc:
        raise delivery_http_error(exc) from exc


@app.get("/api/projects/{project_id}/delivery/github/plan", dependencies=[Depends(authorized)])
def github_latest_plan(project_id: str):
    project_root(project_id)
    return {"plan": store.latest_delivery_plan(project_id)}


@app.post("/api/projects/{project_id}/delivery/github/plan", dependencies=[Depends(authorized)])
def github_prepare(project_id: str, body: GitHubPrepare):
    try:
        with delivery.lock:
            plan = github_delivery.prepare(project_root(project_id), body.remote)
            return store.create_delivery_plan(project_id, plan)
    except DeliveryError as exc:
        raise delivery_http_error(exc) from exc
    except WorktreeError as exc:
        raise HTTPException(409, "Could not inspect the selected Git worktree.") from exc


@app.post("/api/projects/{project_id}/delivery/github/plan/{plan_id}/publish", dependencies=[Depends(authorized)])
def github_publish(project_id: str, plan_id: str, body: GitHubConfirm):
    if not body.confirmed:
        raise HTTPException(409, "Confirm the reviewed commit, branch, account and repository before pushing.")
    root = project_root(project_id)
    with delivery.lock:
        try:
            plan = store.delivery_plan(project_id, plan_id)
        except KeyError as exc:
            raise HTTPException(404, exc.args[0]) from exc
        if plan["state"] == "verified":
            return plan
        try:
            receipt = github_delivery.publish(root, plan)
        except DeliveryError as exc:
            state = "verification_pending" if exc.uncertain else "rejected"
            store.finish_delivery_plan(project_id, plan_id, state, {"code": exc.code, "message": str(exc)})
            raise delivery_http_error(exc) from exc
        except WorktreeError as exc:
            raise HTTPException(409, "Could not inspect the selected Git worktree.") from exc
        return store.finish_delivery_plan(project_id, plan_id, "verified", receipt)


@app.post("/api/checkpoints/{checkpoint_id}/restore-preview", dependencies=[Depends(authorized)])
def restore_preview(checkpoint_id: str):
    checkpoint = store.get_checkpoint(checkpoint_id)
    if not checkpoint: raise HTTPException(404, "checkpoint not found")
    project = store.get_project(checkpoint["project_id"])
    if not project or not checkpoint["commit_hash"]: raise HTTPException(409, "checkpoint has no Git commit")
    try: return Worktrees(project["root"], WORKTREE_ROOT).preview_restore(checkpoint["commit_hash"])
    except WorktreeError as e: raise HTTPException(409, str(e))


@app.post("/api/projects/{project_id}/checkpoints/{checkpoint_id}/restore", dependencies=[Depends(authorized)])
def restore_checkpoint(project_id: str, checkpoint_id: str):
    checkpoint = store.get_checkpoint(checkpoint_id)
    if not checkpoint or checkpoint["project_id"] != project_id: raise HTTPException(404, "checkpoint not found")
    project = store.get_project(project_id)
    if not project or not checkpoint["commit_hash"]: raise HTTPException(409, "checkpoint has no Git commit")
    try:
        restored = Worktrees(project["root"], WORKTREE_ROOT).restore(checkpoint["commit_hash"])
        return store.record_restoration(project_id, checkpoint_id, restored["branch"], restored["worktree_path"])
    except WorktreeError as e: raise HTTPException(409, str(e))


@app.get("/api/projects/{project_id}/restorations", dependencies=[Depends(authorized)])
def restorations(project_id: str): return {"restorations": store.list_restorations(project_id)}


@app.get("/api/projects/{project_id}/events", dependencies=[Depends(authorized)])
def events(project_id: str, since: str | None = None, limit: int = 200):
    if not 1 <= limit <= 500: raise HTTPException(422, "limit must be between 1 and 500")
    return {"events": store.events_since(project_id, since, limit)}


@app.websocket("/ws/projects/{project_id}")
async def project_stream(websocket: WebSocket, project_id: str):
    if not TOKEN:
        await websocket.close(code=1011, reason="coordinator token is not configured"); return
    await websocket.accept()
    try:
        message = await asyncio.wait_for(websocket.receive_json(), timeout=5)
    except Exception:
        await websocket.close(code=4401, reason="authentication required"); return
    supplied = message.get("token", "") if isinstance(message, dict) and message.get("type") == "auth" else ""
    if not isinstance(supplied, str) or not hmac.compare_digest(supplied, TOKEN):
        await websocket.close(code=4401, reason="invalid token"); return
    if not store.get_project(project_id):
        await websocket.close(code=4404, reason="project not found"); return
    queue = await bus.subscribe(project_id)
    log_event("stream.connected",project_id=project_id)
    try:
        await websocket.send_json({"schema_version": 1, "event_type": "stream.ready", "project_id": project_id})
        receive = asyncio.create_task(websocket.receive())
        delivery = asyncio.create_task(queue.get())
        try:
            while True:
                done, _ = await asyncio.wait((receive, delivery), return_when=asyncio.FIRST_COMPLETED)
                if receive in done:
                    if receive.result()["type"] == "websocket.disconnect":
                        break
                    receive = asyncio.create_task(websocket.receive())
                if delivery in done:
                    await websocket.send_json(delivery.result())
                    delivery = asyncio.create_task(queue.get())
        finally:
            receive.cancel()
            delivery.cancel()
            await asyncio.gather(receive, delivery, return_exceptions=True)
    except WebSocketDisconnect: pass
    finally:
        await bus.unsubscribe(project_id, queue)
        log_event("stream.disconnected",project_id=project_id)
