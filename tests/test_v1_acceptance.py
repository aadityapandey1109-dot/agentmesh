"""Acceptance coverage for the local V1 workflow and its safety invariants."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import subprocess
import threading
import time
from urllib.error import HTTPError
from urllib.request import urlopen

from fastapi.testclient import TestClient
import pytest

from agentmesh import api
from agentmesh.integration import Integrations
from agentmesh.preview import Previews
from agentmesh.providers import PROVIDERS
from agentmesh.scheduler import Scheduler
from agentmesh.security import child_environment
from agentmesh.store import Store
from agentmesh.worktrees import Worktrees, WorktreeError


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def project_at(root):
    root.mkdir()
    git(root, "init", "-b", "main")
    (root / "index.html").write_text("<h1>Disposable AgentMesh fixture</h1>\n", encoding="utf-8")
    (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (root / "test_fixture.py").write_text("def test_fixture():\n    assert 2 + 2 == 4\n", encoding="utf-8")
    git(root, "add", ".")
    git(root, "-c", "user.name=AgentMesh fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-m", "Initial project")
    return root


def test_assignment_concurrency_ties_and_restart(tmp_path, monkeypatch):
    monkeypatch.setattr("agentmesh.store.now", lambda: "2026-01-01T00:00:00+00:00")
    path = tmp_path / "mesh.db"
    store = Store(path)
    pid = store.create_project("Priority", str(tmp_path))["id"]
    plan = store.create_tasks(pid, [
        {"key": "ineligible", "title": "Ineligible", "priority": "critical", "capabilities": ["gpu"]},
        {"key": "first", "title": "First", "priority": "high", "capabilities": ["coding"]},
        {"key": "second", "title": "Second", "priority": "high", "capabilities": ["coding"]},
        {"key": "third", "title": "Third", "capabilities": ["coding"]},
    ])
    offline = store.register_worker(pid, "Offline", "manual", ["gpu", "coding"])
    store.set_worker_online(pid, offline["id"], False)
    worker = store.register_worker(pid, "Online", "manual", ["coding"])
    gate = threading.Barrier(8)

    def assign():
        gate.wait(timeout=5)
        return store.auto_assign(pid)

    with ThreadPoolExecutor(max_workers=8) as pool:
        assignments = [task for task in pool.map(lambda _: assign(), range(8)) if task]
    assert [(t["id"], t["worker_id"]) for t in assignments] == [(plan[1]["id"], worker["id"])]
    reopened = Store(path)
    assert reopened.get_task(plan[1]["id"])["priority"] == "high"
    assert reopened.get_task(plan[3]["id"])["priority"] == "normal"
    assert reopened.auto_assign(pid) is None
    reopened.register_worker(pid, "Second online", "manual", ["coding"])
    assert reopened.auto_assign(pid)["id"] == plan[2]["id"]
    assignments = [event["payload"]["task_id"] for event in reopened.events_since(pid)
                   if event["event_type"] == "task.assigned"]
    assert sorted(assignments) == sorted([plan[1]["id"], plan[2]["id"]])


def test_schema_v4_backed_up_and_migrated(tmp_path):
    path = tmp_path / "mesh.db"
    store = Store(path)
    pid = store.create_project("Legacy", str(tmp_path))["id"]
    task = store.create_tasks(pid, [{"key": "legacy", "title": "Keep this task"}])[0]
    with sqlite3.connect(path) as connection:
        connection.execute("DROP INDEX idx_tasks_project_priority")
        connection.execute("ALTER TABLE tasks DROP COLUMN priority")
        connection.execute("PRAGMA user_version=4")

    upgraded = Store(path)
    assert upgraded.get_task(task["id"])["priority"] == "normal"
    assert upgraded.get_task(task["id"])["title"] == "Keep this task"
    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (7,)
    backup, = tmp_path.glob("mesh.db.pre-v5-*.bak")
    with sqlite3.connect(backup) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (4,)
        assert connection.execute("SELECT title FROM tasks WHERE id=?", (task["id"],)).fetchone() == ("Keep this task",)


def test_approval_requires_a_checkpoint_for_current_attempt(tmp_path):
    store = Store(tmp_path / "mesh.db")
    pid = store.create_project("Approval", str(tmp_path))["id"]
    task, dependent = store.create_tasks(pid, [
        {"key": "task", "title": "Task"}, {"key": "dependent", "title": "Dependent", "depends": ["task"]},
    ])
    worker = store.register_worker(pid, "Operator", "manual", [])
    lease = store.claim(pid, worker["id"], task_id=task["id"])
    for state in ("RUNNING", "VALIDATING"):
        store.transition(task["id"], worker["id"], lease["lease_token"], lease["version"], state)
    with pytest.raises(ValueError, match="checkpoint from the current attempt"):
        store.review(task["id"], "approve")
    assert store.get_task(dependent["id"])["status"] == "PENDING"


def test_new_plan_preserves_existing_task_lifecycle(tmp_path):
    store = Store(tmp_path / "mesh.db")
    pid = store.create_project("Lifecycle", str(tmp_path))["id"]
    running, cancelled = store.create_tasks(pid, [
        {"key": "running", "title": "Running"}, {"key": "cancelled", "title": "Cancelled"},
    ])
    store.cancel_task(cancelled["id"])
    worker = store.register_worker(pid, "Operator", "manual", [])
    lease = store.claim(pid, worker["id"], task_id=running["id"])
    store.transition(running["id"], worker["id"], lease["lease_token"], lease["version"], "RUNNING")
    new, dependent = store.create_tasks(pid, [
        {"key": "new", "title": "New"}, {"key": "dependent", "title": "Dependent", "depends": ["new"]},
    ])
    assert store.get_task(running["id"])["status"] == "RUNNING"
    assert store.get_task(cancelled["id"])["status"] == "CANCELLED"
    assert new["status"] == "READY" and dependent["status"] == "PENDING"
    assert store.heartbeat(running["id"], worker["id"], lease["lease_token"], lease["version"])


def test_worktrees_require_project_root_and_regular_paths(tmp_path):
    repo = project_at(tmp_path / "repo")
    nested = repo / "nested"
    nested.mkdir()
    with pytest.raises(WorktreeError, match="repository root"):
        Worktrees(nested, tmp_path / "worktrees")
    trees = Worktrees(repo, tmp_path / "worktrees")
    work = Path(trees.create("fixture", 1)["path"])
    link = work / "alias.html"
    try:
        link.symlink_to("index.html")
    except OSError:
        pytest.skip("Symbolic link creation is unavailable")
    with pytest.raises(WorktreeError, match="symlink"):
        trees.inspect(work)
    assert (repo / "index.html").is_file()


def test_child_environment_omits_coordinator_and_github_credentials():
    env = {"AGENTMESH_TOKEN": "test-value", "GH_TOKEN": "fixture", "github_token": "fixture", "PATH": "/fixture"}
    assert child_environment(env) == {"PATH": "/fixture"}
    assert child_environment(env, allow_github_auth=True) == {key: value for key, value in env.items()
                                                              if key != "AGENTMESH_TOKEN"}


def test_simulated_parallel_workflow(tmp_path, monkeypatch):
    repo = project_at(tmp_path / "repo")
    initial = git(repo, "rev-parse", "HEAD")
    db_path = tmp_path / "data" / "agentmesh.sqlite3"
    token = "disposable-test-token"
    headers = {"Authorization": "Bearer " + token}
    monkeypatch.setattr(api, "TOKEN", token)
    monkeypatch.setattr(api, "WORKTREE_ROOT", tmp_path / "worktrees")

    def attach_store():
        store = Store(db_path)
        store.event_sink = api.bus.publish
        monkeypatch.setattr(api, "store", store)
        monkeypatch.setattr(api, "scheduler", Scheduler(store, api.WORKTREE_ROOT))
        monkeypatch.setattr(api, "previews", Previews(store))
        monkeypatch.setattr(api, "integrations", Integrations(store))

    simulated = PROVIDERS["simulated"]
    run = simulated.run
    parallel = threading.Barrier(2)
    overlapped = threading.Event()

    def synchronize_pair(prompt, workspace, **kwargs):
        if "message: pair-" in prompt:
            if parallel.wait(timeout=12) == 0:
                overlapped.set()
        return run(prompt, workspace, **kwargs)

    monkeypatch.setattr(simulated, "run", synchronize_pair)
    attach_store()

    with TestClient(api.app, headers=headers) as client:
        def post(path, body=None):
            response = client.post(path, json=body)
            assert response.is_success, (path, response.status_code, response.text)
            return response.json()

        pid = post("/api/projects", {"name": "Acceptance", "root": str(repo)})["id"]
        prefix = f"/api/projects/{pid}"
        assert client.get("/").text.count('id="autoAssign"') == 1
        assert client.post(prefix + "/auto-assign", json={}, headers={"Authorization": "Bearer invalid"}).status_code == 401
        assert client.post("/api/projects/missing/auto-assign", json={}).status_code == 404
        assert client.post(prefix + "/auto-assign", json={"task_id": "missing"}).status_code == 404
        assert client.post(prefix + "/tasks", json={"tasks": [{"key": "invalid", "title": "Invalid", "priority": "bad"}]}).status_code == 422
        workers = {capability: post(prefix + "/workers", {"name": capability, "provider": "simulated",
                                                        "capabilities": [capability]})["id"]
                   for capability in ("web", "test")}
        rows = post(prefix + "/tasks", {"tasks": [
            {"key": "unmatched", "title": "Unavailable", "priority": "critical", "capabilities": ["gpu"]},
            {"key": "second", "title": "Second", "priority": "normal", "capabilities": ["test"],
             "description": "simulation: echo\nmessage: pair-second"},
            {"key": "first", "title": "First", "priority": "high", "capabilities": ["web"],
             "description": "simulation: echo\nmessage: pair-first"},
            {"key": "dependent", "title": "Dependent failure", "priority": "critical", "capabilities": ["web"],
             "depends": ["first"], "description": "simulation: fail"},
        ]})["tasks"]
        ids = {row["title"]: row["id"] for row in rows}
        assert client.patch(f"/api/tasks/{ids['Second']}", json={"priority": None}).status_code == 409
        assert post(prefix + "/auto-assign", {"task_id": ids["Dependent failure"]}) == {"task": None}
        first, second = (post(prefix + "/auto-assign", {})["task"] for _ in range(2))
        assert (first["id"], first["worker_id"]) == (ids["First"], workers["web"])
        assert (second["id"], second["worker_id"]) == (ids["Second"], workers["test"])
        assert post(prefix + "/auto-assign", {}) == {"task": None}

        def wait_for(task_id, state):
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                result = client.get(f"/api/tasks/{task_id}/result").json()
                if result["task"]["status"] == state:
                    return result
                time.sleep(.05)
            pytest.fail(f"Task {task_id} did not reach {state}")

        first_result = wait_for(first["id"], "VALIDATING")
        second_result = wait_for(second["id"], "VALIDATING")
        assert overlapped.wait(timeout=1), "Both simulated workers must execute concurrently"
        worktrees = [Path(item["worktree_path"]) for item in (first_result, second_result)]
        assert worktrees[0] != worktrees[1]
        for tag, work in zip(("first", "second"), worktrees):
            assert f"pair-{tag}" in (work / "agentmesh-simulation.md").read_text(encoding="utf-8")
        assert git(repo, "status", "--short") == ""
        assert git(repo, "rev-parse", "HEAD") == initial

        first_cp, second_cp = (f"/api/checkpoints/{item['result']['checkpoint_id']}/integration"
                               for item in (first_result, second_result))
        assert "pair-first" in client.get(first_cp + "/diff").json()["diff"]
        assert "pair-second" in client.get(second_cp + "/diff").json()["diff"]
        assert post(second_cp + "/review", {"decision": "reject"})["state"] == "rejected"
        assert client.post(second_cp + "/apply").status_code == 409
        assert post(first_cp + "/review", {"decision": "approve"})["state"] == "approved"

        failing = ids["Dependent failure"]
        assert post(prefix + "/auto-assign", {"task_id": failing})["task"]["id"] == failing
        wait_for(failing, "FAILED")
        assert post(f"/api/tasks/{failing}/retry", {})["status"] in {"READY", "ASSIGNED"}
        post(prefix + "/auto-assign", {"task_id": failing})
        assert wait_for(failing, "FAILED")["task"]["attempts"] == 2

        assert post(first_cp + "/apply")["state"] == "applied"
        assert git(repo, "rev-parse", "HEAD") == initial
        assert git(repo, "status", "--short") == "?? agentmesh-simulation.md"
        assert "pair-first" in (repo / "agentmesh-simulation.md").read_text(encoding="utf-8")
        snapshot = post(first_cp + "/rollback-worktree")
        assert snapshot["commit_hash"] == initial
        assert not (Path(snapshot["worktree_path"]) / "agentmesh-simulation.md").exists()
        assert (repo / "agentmesh-simulation.md").is_file()
        assert post(first_cp + "/rollback-worktree") == snapshot
        checks = post(prefix + "/verify")
        assert checks["tests"]["status"] == checks["http"]["status"] == "passed"
        preview = client.get(prefix + "/preview").json()["url"]
        with urlopen(preview, timeout=5) as response:
            assert b"Disposable AgentMesh fixture" in response.read()
        (repo / ".private-fixture").write_text("fixture", encoding="utf-8")
        with pytest.raises(HTTPError) as blocked:
            urlopen(preview + ".private-fixture", timeout=5)
        assert blocked.value.code == 404

    attach_store()
    with TestClient(api.app, headers=headers) as restarted:
        task_status = {task["title"]: task["status"] for task in restarted.get(prefix + "/tasks").json()["tasks"]}
        assert task_status["First"] == "COMPLETED"
        assert task_status["Dependent failure"] == "FAILED"
        assert restarted.get(first_cp).json()["state"] == "applied"
        assert restarted.get(second_cp).json()["state"] == "rejected"
        assert restarted.get(prefix + "/verification").json()["tests"]["status"] == "passed"
        assert restarted.get(prefix + "/preview").json()["state"] == "stopped"
        events = restarted.get(prefix + "/events").json()["events"]
        assert {"task.failed", "task.completed", "integration.applied"} <= {event["event_type"] for event in events}
