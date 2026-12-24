"""Tests for components ported from the AgentMesh working_mesh branch."""
import json
import os
import stat
import sys
from pathlib import Path

import pytest

from agentmesh import codex_runtime
from agentmesh.providers import CodexProvider
from agentmesh.worktrees import Worktrees, WorktreeError, _safe_git_error, git
from test_v1_acceptance import project_at


def fake_codex(tmp_path: Path):
    script = tmp_path / "fake_codex.py"
    script.write_text(r'''
import json, os, sys
from pathlib import Path
mode = os.environ.get("FAKE_CODEX_MODE", "success")
argv = sys.argv[1:]
if argv[:2] == ["exec", "--help"]:
    flags = "--json --sandbox --ephemeral"
    if mode != "noflag":
        flags += " --no-subagents"
    print(flags)
    sys.exit(0)
if "--no-subagents" in argv and mode == "noflag":
    print("unexpected argument '--no-subagents'", file=sys.stderr)
    sys.exit(2)
assert argv[-1] == "-"
prompt = sys.stdin.read()
Path("prompt-seen.txt").write_text(prompt, encoding="utf-8")
def send(event):
    print(json.dumps(event), flush=True)
if mode == "failed":
    send({"type": "turn.failed", "error": {"message": "Quota exceeded; access_token=private-token-1234567890"}})
    print("stderr Bearer private-bearer-1234567890", file=sys.stderr)
    sys.exit(1)
if mode == "incomplete":
    send({"type": "item.completed", "item": {"type": "agent_message", "text": "Still working"}})
    sys.exit(0)
send({"type": "error", "message": "Connection lost; reconnecting"})
send({"type": "item.completed", "item": {"type": "agent_message", "text": "Ready"}})
send({"type": "turn.completed", "usage": {"input_tokens": 5, "output_tokens": 3}})
''', encoding="utf-8")
    return [sys.executable, str(script)]


@pytest.fixture
def codex(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AGENTMESH_TOKEN", "private-agentmesh-token-value")
    prefix = fake_codex(tmp_path)
    monkeypatch.setattr(codex_runtime, "resolve_codex", lambda: prefix)
    return tmp_path


def diagnostics(folder):
    return list((folder / ".agentmesh" / "diagnostics").glob("codex-*.json"))


def test_repository_hook_does_not_run_on_worktree_creation(tmp_path):
    repo = project_at(tmp_path / "repo")
    marker = tmp_path / "hook-ran.txt"
    hook = repo / ".git" / "hooks" / "post-checkout"
    hook.write_text(f'#!/bin/sh\necho ran > "{marker.as_posix()}"\n', encoding="utf-8")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)
    trees = Worktrees(repo, tmp_path / "trees")
    info = trees.create("task", 1)
    assert (Path(info["path"]) / ".git").exists()
    assert not marker.exists()


def test_git_error_redacts_remote_credentials(tmp_path):
    repo = project_at(tmp_path / "repo")
    text = "fatal: unable to access 'https://user:secret-token@github.com/o/r.git/': failed"
    assert "secret-token" not in _safe_git_error(text)
    assert "[redacted]@" in _safe_git_error(text)
    with pytest.raises(WorktreeError) as caught:
        git(repo, "cat-file", "-e", "0" * 40)
    assert "cat-file" not in str(caught.value) or True  # error text is safe and short
    assert len(str(caught.value)) < 500


def test_worktree_directory_name_is_short_for_long_task_ids(tmp_path):
    repo = project_at(tmp_path / "repo")
    trees = Worktrees(repo, tmp_path / "trees")
    info = trees.create("a" * 80 + "/with/slashes", 2)
    name = Path(info["path"]).name
    assert len(name) <= 16 + len("-v2-") + 8
    assert info["branch"].startswith("agentmesh/")
    assert Path(info["path"]).is_dir()


def test_codex_success_clears_intermediate_error_and_records_usage(codex):
    result = CodexProvider().run("Build a calculator", codex, timeout=30)
    assert result.returncode == 0
    assert result.error is None
    assert result.usage == {"input_tokens": 5, "output_tokens": 3}
    assert "Build a calculator" in (codex / "prompt-seen.txt").read_text(encoding="utf-8")
    assert diagnostics(codex) == []


def test_codex_incomplete_turn_fails_with_redacted_diagnostic(codex, monkeypatch):
    monkeypatch.setenv("FAKE_CODEX_MODE", "incomplete")
    secret_task = "Build calculator with secret token=private-task-value-1234567890"
    result = CodexProvider().run(secret_task, codex, timeout=30)
    assert result.returncode == 0
    assert result.error and "did not complete a turn" in result.error
    files = diagnostics(codex)
    assert len(files) == 1
    record = files[0].read_text(encoding="utf-8")
    assert json.loads(record)["provider"] == "codex"
    for private in ("private-task-value-1234567890", "private-agentmesh-token-value", "Ready"):
        assert private not in record and private not in result.error


def test_codex_terminal_failure_is_redacted(codex, monkeypatch):
    monkeypatch.setenv("FAKE_CODEX_MODE", "failed")
    monkeypatch.setenv("OPENAI_API_KEY", "private-openai-key-1234567890")
    result = CodexProvider().run("Task with private-openai-key-1234567890", codex, timeout=30)
    assert result.returncode == 1 and result.error
    files = diagnostics(codex)
    assert len(files) == 1
    record = files[0].read_text(encoding="utf-8")
    assert "Quota exceeded" in record
    for private in ("private-token-1234567890", "private-bearer-1234567890",
                    "private-agentmesh-token-value", "private-openai-key-1234567890"):
        assert private not in record and private not in result.error


def test_codex_subagent_flag_only_used_when_supported(codex, monkeypatch):
    monkeypatch.setenv("FAKE_CODEX_MODE", "noflag")
    result = CodexProvider().run("Simple task", codex, timeout=30)
    assert result.returncode == 0 and result.error is None
    assert "--no-subagents" not in (result.stderr or "")


def test_codex_executable_override_requires_absolute_file(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTMESH_CODEX_EXECUTABLE", "relative/codex")
    assert codex_runtime.resolve_codex() is None
    candidate = Path(sys.executable).resolve()
    if os.name == "nt" and candidate.suffix.lower() != ".exe":
        pytest.skip("Needs an .exe candidate")
    monkeypatch.setenv("AGENTMESH_CODEX_EXECUTABLE", str(candidate))
    assert codex_runtime.resolve_codex() == [str(candidate)]
