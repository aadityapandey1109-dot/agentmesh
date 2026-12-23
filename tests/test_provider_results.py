import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from agentmesh.providers import CodexProvider
from agentmesh import worker
from agentmesh.results import human_summary
from agentmesh.worktrees import Worktrees


@pytest.mark.skipif(os.name != "nt", reason="Windows command wrapper")
def test_codex_receives_multiline_prompt_via_stdin(tmp_path, monkeypatch):
    fake = tmp_path / "fake_codex.py"
    fake.write_text(
        "import sys, json\n"
        "assert sys.argv[-1] == '-'\n"
        "print(json.dumps({'type':'item.completed','item':{'type':'agent_message','text':sys.stdin.read()}}))\n",
        encoding="utf-8")
    wrapper = tmp_path / "codex.cmd"
    wrapper.write_text(f'@"{sys.executable}" "%~dp0fake_codex.py" %*\n', encoding="utf-8")
    provider = CodexProvider()
    monkeypatch.setattr(provider, "locate", lambda: str(wrapper))
    prompt = 'Build a calculator.\nFrontend: buttons\nBackend: arithmetic "operations"'
    result = provider.run(prompt, tmp_path, timeout=10)
    assert result.returncode == 0, result.stderr
    assert human_summary(result.stdout, "codex") == prompt


def test_checkpoint_includes_tracked_changes_and_provider_commits(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args, cwd=repo):
        return subprocess.check_output(["git", "-C", str(cwd), *args], text=True).strip()

    git("init")
    (repo / "README.md").write_text("Before\n", encoding="utf-8")
    git("add", "README.md")
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "Initial")
    manager = Worktrees(repo, tmp_path / "trees")
    wt = manager.create("task", 1)
    from pathlib import Path
    work = Path(wt["path"])
    (work / "README.md").write_text("After\n", encoding="utf-8")
    assert manager.inspect(work, wt["base_commit"])["files"] == ["README.md"]
    git("add", "README.md", cwd=work)
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "Provider edit", cwd=work)
    result = manager.commit_checkpoint(work, base_commit=wt["base_commit"])
    assert result["files"] == ["README.md"]
    assert "+After" in result["patch"]
    assert (repo / "README.md").read_text(encoding="utf-8").strip() == "Before"


def test_legacy_codex_summary_is_formatted():
    stream = " ".join(json.dumps(e) for e in [
        {"type": "thread.started", "thread_id": "example"},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "Please describe the task."}},
        {"type": "turn.completed", "usage": {"input_tokens": 10}},
    ])
    assert human_summary(stream) == "Please describe the task."


def test_no_changes_does_not_complete_implementation(tmp_path, monkeypatch):
    class Provider:
        def info(self):
            return SimpleNamespace(executable="fixture", authenticated=True)

        def run(self, *args, **kwargs):
            output = json.dumps({"type": "item.completed", "item": {
                "type": "agent_message", "text": "What would you like me to implement?"}})
            return SimpleNamespace(returncode=0, error=None, timed_out=False, stdout=output)

    class Client:
        def __init__(self):
            self.states, self.reason = [], None

        def request(self, method, path, payload=None):
            if method == "GET":
                return {"root": str(tmp_path)}
            if path.endswith("/claim"):
                return {"task": {"id": "task", "lease_token": "lease", "version": 1,
                                 "title": "Calculator", "description": "", "acceptance": ""}}
            self.states.append(payload["state"])
            return {"ok": True}

        def failure(self, task_id, lease, reason):
            self.reason = reason

    monkeypatch.setitem(worker.PROVIDERS, "codex", Provider())
    manager = SimpleNamespace(repo=tmp_path, create=lambda *args: {"path": str(tmp_path)},
                              inspect=lambda *args: {"files": []})
    client = Client()
    result = worker.run_one(client, "project", "worker", "codex", manager)
    assert result["status"] == "FAILED"
    assert client.states == ["RUNNING", "FAILED"]
    assert "without changing any files" in client.reason
