from pathlib import Path
from types import SimpleNamespace
import json
import os

from fastapi.testclient import TestClient
import pytest

from agentmesh import api, ollama_worker
from agentmesh.integration import Integrations
from agentmesh.providers import GeminiProvider, PROVIDERS, RunResult
from agentmesh.resources import sample_resources
from agentmesh.scheduler import LocalClient
from agentmesh.store import Store
from agentmesh.worker import run_one
from agentmesh.worktrees import Worktrees, WorktreeError
from test_v1_acceptance import git, project_at


@pytest.fixture
def mesh(tmp_path, monkeypatch):
    repo = project_at(tmp_path / "project")
    store = Store(tmp_path / "mesh.sqlite3")
    pid = store.create_project("Fixture", str(repo))["id"]
    trees = Worktrees(repo, tmp_path / "worktrees")
    monkeypatch.setattr(api, "TOKEN", "test-token")
    monkeypatch.setattr(api, "store", store)
    monkeypatch.setattr(api, "integrations", Integrations(store))
    monkeypatch.setattr(api, "WORKTREE_ROOT", trees.root)
    client = TestClient(api.app, headers={"Authorization": "Bearer test-token"})
    return repo, store, pid, trees, client


def test_scope_prompt_snapshot_handoff_and_restart(mesh, monkeypatch):
    repo, store, pid, trees, client = mesh
    (repo / "AGENTS.md").write_text("Use the existing style.", encoding="utf-8")
    (repo / "index.css").write_text("body { color: blue; }", encoding="utf-8")
    (repo / "target.txt").write_text("fixture", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "Instructions")
    failing = store.register_worker(pid, "First", "codex", ["coding"])
    replacement = store.register_worker(pid, "Next", "simulated", ["coding"])
    task = store.create_tasks(pid, [{"key": "a", "title": "Update index CSS", "capabilities": ["coding"]}])[0]
    store.assign_task(pid, failing["id"], task["id"])

    class FailsAfterEditing:
        def info(self):
            return SimpleNamespace(executable="fixture", authenticated=True)

        def run(self, prompt, workspace, **kwargs):
            assert "Use the existing style." in prompt and "body { color: blue; }" in prompt
            (Path(workspace) / "partial.txt").write_text("preserved from the first attempt", encoding="utf-8")
            return RunResult("codex", 1, "", "rate limit reached", 0, False, None, "failed")

    monkeypatch.setitem(PROVIDERS, "codex", FailsAfterEditing())
    failed = run_one(LocalClient(store), pid, failing["id"], "codex", trees, task_id=task["id"])
    assert failed["status"] == "FAILED"
    assert store.latest_checkpoint(task["id"]) is None
    details_path = f"/api/tasks/{task['id']}/context"
    response = client.get(details_path).json()
    assert {"AGENTS.md", "index.css"} <= {row["path"] for row in response["context"]["files"]}
    assert "target.txt" not in {row["path"] for row in response["context"]["files"]}
    contract = response["continuation"]
    assert contract["failure"] == "quota_or_rate_limit" and contract["snapshot"]["commit"]
    assert Store(store.path).execution_details(task["id"]) == response

    handoff_path = f"/api/tasks/{task['id']}/handoff"
    data = {"worker_id": replacement["id"], "source_version": contract["attempt_version"]}
    assert client.post(handoff_path, json=data).status_code == 409
    assert client.post(handoff_path, json={**data, "confirmed": True}).status_code == 200
    assert client.post(handoff_path, json={**data, "confirmed": True}).status_code == 409
    next_run = run_one(LocalClient(Store(store.path)), pid, replacement["id"], "simulated", trees, task_id=task["id"])
    assert next_run["status"] == "VALIDATING"
    assert {"partial.txt", "agentmesh-simulation.md"} <= set(next_run["files"])
    assert next_run["worker_path"] != failed["worker_path"]
    assert (Path(failed["worker_path"]) / "partial.txt").is_file()
    assert git(repo, "status", "--porcelain") == ""


def test_handoff_refuses_changed_repository_base(mesh):
    repo, _, _, trees, _ = mesh
    worktree = trees.create("handoff", 1)
    (Path(worktree["path"]) / "partial.txt").write_text("fixture", encoding="utf-8")
    checkpoint = trees.commit_checkpoint(worktree["path"], base_commit=worktree["base_commit"])
    contract = {"snapshot": {"base": worktree["base_commit"], "branch": checkpoint["branch"], "commit": checkpoint["commit"]}}
    git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "--allow-empty", "-m", "New base")
    with pytest.raises(WorktreeError, match="no longer matches"):
        trees.create("handoff", 2, continuation=contract)


def test_project_plan_inspection_and_resource_api(mesh, monkeypatch):
    _, store, pid, _, client = mesh
    prefix = f"/api/projects/{pid}"
    inventory = client.get(prefix + "/inspection").json()
    assert inventory["branch"] == "main"
    assert {"HTML", "Python"} <= set(inventory["languages"])
    preview = client.post(prefix + "/request-plan", json={"goal": "Build a local notes app"}).json()
    assert preview["tasks"][2]["depends"] == ["backend", "frontend"]
    assert store.list_tasks(pid) == []
    plan = client.post(prefix + "/request-plan", json={"goal": "Build a local notes app", "preview_only": False}).json()["tasks"]
    assert [task["status"] for task in plan] == ["READY", "READY", "PENDING"]
    assert plan[2]["require_applied_dependencies"]
    monkeypatch.setenv("AGENTMESH_MIN_FREE_DISK_MB", "2000000000")
    assert client.get("/api/resources").json()["warnings"]


def test_gemini_uses_sandbox_and_bounded_json_output():
    provider = GeminiProvider()
    args = provider.command("gemini", "test")
    assert "--sandbox" in args and args[args.index("--approval-mode") + 1] == "auto_edit"
    assert provider.usage('{"type":"result","stats":{"input_tokens":12}}') == {"input_tokens": 12}


def test_ollama_edit_batch_validates_before_writing(tmp_path):
    original = tmp_path / "keep.txt"
    original.write_text("untouched", encoding="utf-8")
    request = {"files": [{"path": "keep.txt", "content": "new"}, {"path": ".git/config", "content": "invalid"}]}
    with pytest.raises(ValueError, match="invalid file edit"):
        ollama_worker.apply_edits(tmp_path, json.dumps(request), None)
    assert original.read_text(encoding="utf-8") == "untouched"
    assert ollama_worker.apply_edits(tmp_path, '{"files":[{"path":"new.txt","content":"ok"}]}', None) == ["new.txt"]


def test_resources_reports_measured_values(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTMESH_MIN_FREE_DISK_MB", "0")
    monkeypatch.setenv("AGENTMESH_MIN_FREE_MEMORY_MB", "0")
    sample = sample_resources(tmp_path)
    assert 0 <= sample["disk_free"] <= sample["disk_total"]
    assert sample["warnings"] == []


@pytest.mark.skipif(os.environ.get("AGENTMESH_LIVE_OLLAMA") != "1", reason="Live Ollama run is opt-in")
def test_live_ollama_generates_a_checkpoint(mesh):
    repo, store, pid, trees, _ = mesh
    worker = store.register_worker(pid, "Local model", "ollama", ["coding"])
    task = store.create_tasks(pid, [{
        "key": "note", "title": "Create marker.txt",
        "description": "Create only a new file named marker.txt. Its complete content must be exactly HELLO.",
        "capabilities": ["coding"],
    }])[0]
    store.assign_task(pid, worker["id"], task["id"])
    result = run_one(LocalClient(store), pid, worker["id"], "ollama", trees, timeout=90, task_id=task["id"])
    assert result["status"] == "VALIDATING"
    assert result["files"] == ["marker.txt"]
    assert (Path(result["worker_path"]) / "marker.txt").read_text(encoding="utf-8").strip() == "HELLO"
    assert not (repo / "marker.txt").exists()
    assert store.latest_checkpoint(task["id"])["id"] == result["checkpoint_id"]


def test_verification_waits_for_applied_prerequisites_and_delivery_records(mesh, monkeypatch, tmp_path):
    repo, store, pid, trees, client = mesh
    prefix = f"/api/projects/{pid}"
    plan = client.post(prefix + "/request-plan", json={"goal": "Build notes", "preview_only": False}).json()["tasks"]
    worker = store.register_worker(pid, "Fixture", "codex", ["coding"])

    class UniqueEdit:
        def info(self):
            return SimpleNamespace(executable="fixture", authenticated=True)

        def run(self, prompt, workspace, **kwargs):
            name = "backend.txt" if "Task: Implement data" in prompt else "frontend.txt"
            (Path(workspace) / name).write_text("fixture changes", encoding="utf-8")
            return RunResult("codex", 0, "Fixture edit", "", 0, False, None, None)

    monkeypatch.setitem(PROVIDERS, "codex", UniqueEdit())
    for index, task in enumerate(plan[:2]):
        store.assign_task(pid, worker["id"], task["id"])
        result = run_one(LocalClient(store), pid, worker["id"], "codex", trees, task_id=task["id"])
        integration = f"/api/checkpoints/{result['checkpoint_id']}/integration"
        assert client.post(integration + "/review", json={"decision": "approve"}).json()["state"] == "approved"
        assert store.get_task(plan[2]["id"])["status"] == "PENDING"
        assert client.post(integration + "/apply").json()["state"] == "applied"
        assert store.get_task(plan[2]["id"])["status"] == ("READY" if index else "PENDING")
        git(repo, "config", "user.name", "Fixture")
        git(repo, "config", "user.email", "fixture@example.invalid")
        commit = client.post(prefix + "/delivery/commit", json={
            "paths": result["files"], "message": f"Apply fixture {index}", "confirmed": True,
        })
        assert commit.status_code == 200, commit.text

    remote = tmp_path / "remote.git"
    import subprocess
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
    git(repo, "remote", "add", "origin", str(remote))
    status = client.post(prefix + "/delivery/push", json={"branch": "main"})
    assert status.status_code == 409
    assert git(remote, "for-each-ref") == ""
    assert client.post(prefix + "/delivery/push", json={"branch": "main", "confirmed": True}).status_code == 200
    assert git(remote, "rev-parse", "main") == git(repo, "rev-parse", "HEAD")
    history = client.get(prefix + "/delivery/history").json()["history"]
    assert [row["action"] for row in history] == ["push", "commit", "commit"]


def test_automatic_handoff_requires_allowlisted_provider(mesh, monkeypatch):
    from agentmesh.scheduler import Scheduler

    repo, store, pid, trees, _ = mesh
    source = store.register_worker(pid, "First", "codex", ["coding"])
    target = store.register_worker(pid, "Second", "ollama", ["coding"])
    task = store.create_tasks(pid, [{"key": "a", "title": "Fixture", "capabilities": ["coding"]}])[0]
    lease = store.claim(pid, source["id"])
    store.transition(task["id"], source["id"], lease["lease_token"], lease["version"], "RUNNING")
    worktree = trees.create(task["id"], lease["version"])
    (Path(worktree["path"]) / "partial.txt").write_text("partial", encoding="utf-8")
    checkpoint = trees.commit_checkpoint(worktree["path"], base_commit=worktree["base_commit"])
    store.record_execution_details(task["id"], source["id"], lease["lease_token"], lease["version"],
                                   "continuation", {"schema_version": 1, "failure": "timeout", "snapshot": {
                                       "base": worktree["base_commit"], "branch": checkpoint["branch"],
                                       "commit": checkpoint["commit"], "files": checkpoint["files"],
                                   }})
    store.transition(task["id"], source["id"], lease["lease_token"], lease["version"], "FAILED")
    scheduler = Scheduler(store, trees.root)
    item = {"id": task["id"], "project_id": pid, "provider": "codex"}
    result = {"status": "FAILED", "provider_error": "timeout"}
    monkeypatch.delenv("AGENTMESH_AUTO_HANDOFF_PROVIDERS", raising=False)
    scheduler._automatic_handoff(item, result)
    assert store.get_task(task["id"])["status"] == "FAILED"
    monkeypatch.setenv("AGENTMESH_AUTO_HANDOFF_PROVIDERS", "ollama")
    monkeypatch.setattr(PROVIDERS["ollama"], "info", lambda: SimpleNamespace(executable="fixture", authenticated=None))
    scheduler._automatic_handoff(item, result)
    assigned = store.get_task(task["id"])
    assert assigned["status"] == "ASSIGNED" and assigned["worker_id"] == target["id"]
    assert store.claim(pid, target["id"])["continuation"]["snapshot"]["commit"] == checkpoint["commit"]
    assert git(repo, "status", "--porcelain") == ""


def test_worker_token_is_not_sent_to_remote_url():
    from agentmesh.worker import CoordinatorClient

    with pytest.raises(ValueError, match="local HTTP"):
        CoordinatorClient("https://example.invalid:8000", "fixture-token")
