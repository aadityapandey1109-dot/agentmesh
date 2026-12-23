"""Opt-in Gemini execution with exactly one disposable project."""
import os
from pathlib import Path

import pytest

from agentmesh.providers import PROVIDERS
from agentmesh.scheduler import LocalClient
from agentmesh.store import Store
from agentmesh.worker import run_one
from agentmesh.worktrees import Worktrees
from test_v1_acceptance import git, project_at


@pytest.mark.skipif(os.environ.get("AGENTMESH_LIVE_GEMINI") != "1", reason="Live Gemini task requires a configured CLI and authentication")
def test_live_gemini_executes_and_checkpoints(tmp_path):
    repo = project_at(tmp_path / "project")
    (repo / "AGENTS.md").write_text("For the setup marker task use the value MESH_CONTEXT_OK.", encoding="utf-8")
    git(repo, "add", "AGENTS.md")
    git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-m", "Add project instructions")
    store = Store(tmp_path / "gemini.db")
    project = store.create_project("Disposable Gemini project", str(repo))["id"]
    worker = store.register_worker(project, "Gemini CLI", "gemini", ["coding"])
    task = store.create_tasks(project, [{
        "key": "fixture", "title": "Implement a setup marker for the test fixture",
        "description": ("Create marker.txt using the value requested in AGENTS.md. "
                        "Try a read-only command to verify the file and report the result."),
        "capabilities": ["coding"],
    }])[0]
    assert PROVIDERS["gemini"].info().executable, "Install and configure Gemini CLI for headless use"
    store.assign_task(project, worker["id"], task["id"])
    result = run_one(LocalClient(store), project, worker["id"], "gemini", Worktrees(repo, tmp_path / "sandbox"),
                     timeout=100, task_id=task["id"])
    assert result["status"] == "VALIDATING", result.get("provider_error")
    assert (Path(result["worker_path"]) / "marker.txt").read_text(encoding="utf-8").strip() == "MESH_CONTEXT_OK"
    assert store.latest_checkpoint(task["id"])["id"] == result["checkpoint_id"]
    assert store.execution_details(task["id"])["context"]["files"]
    assert store.get_task(task["id"])["status"] == "VALIDATING"
    assert git(repo, "status", "--porcelain") == ""
