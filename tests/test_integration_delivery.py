"""Functional workflow tests using disposable Git repositories."""
import os
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from agentmesh.delivery import Delivery
from agentmesh.integration import Integrations
from agentmesh.preview import Previews, http_check, verify_project
from agentmesh.providers import RunResult
from agentmesh.scheduler import LocalClient
from agentmesh.store import Store
from agentmesh.worker import run_one
from agentmesh.worktrees import Worktrees, WorktreeError
from agentmesh import worker


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    git(root, "init", "-b", "main")
    git(root, "config", "user.name", "Workflow Test")
    git(root, "config", "user.email", "test@example.invalid")
    (root / "index.html").write_text("<h1>Calculator</h1>\n", encoding="utf-8")
    git(root, "add", "index.html")
    git(root, "commit", "-m", "Initial")
    store = Store(tmp_path / "mesh.sqlite3")
    pid = store.create_project("Calculator", str(root))["id"]
    wid = store.register_worker(pid, "Fixture worker", "codex", ["coding"])["id"]
    return root, store, pid, wid, Worktrees(root, tmp_path / "trees")


def execute(project, monkeypatch, edit):
    root, store, pid, wid, trees = project
    class Fixture:
        def info(self):
            return SimpleNamespace(executable="fixture", authenticated=True)
        def run(self, prompt, workspace, **kwargs):
            assert str(root) in prompt and "Allowed working directory" in prompt
            edit(Path(workspace))
            return RunResult("codex", 0, "Updated the project.", "", 0, False, None, None)
    monkeypatch.setitem(worker.PROVIDERS, "codex", Fixture())
    task = store.create_tasks(pid, [{"key": "a", "title": "Improve calculator",
                                     "description": "Add a keyboard clear shortcut", "capabilities": ["coding"]}])[0]
    store.assign_task(pid, wid, task["id"])
    result = run_one(LocalClient(store), pid, wid, "codex", trees, task_id=task["id"])
    assert result["status"] == "VALIDATING"
    return result["checkpoint_id"]


def test_new_and_existing_files_apply_once(project, monkeypatch):
    root, store, pid, _, _ = project
    def edit(work):
        (work / "index.html").write_text("<h1>Updated calculator</h1>\n", encoding="utf-8")
        (work / "style.css").write_text("body { color: navy; }\n", encoding="utf-8")
    cid = execute(project, monkeypatch, edit)
    service = Integrations(store)
    info = service.get(cid)
    assert {f["status"] for f in info["files"]} == {"A", "M"}
    assert "Updated calculator" in service.diff(cid)["diff"]
    with pytest.raises(WorktreeError):
        service.apply(cid)
    assert service.review(cid, "approve")["state"] == "approved"
    assert service.apply(cid)["state"] == "applied"
    assert service.apply(cid)["state"] == "applied"
    assert "Updated calculator" in (root / "index.html").read_text()
    assert (root / "style.css").is_file()
    assert Integrations(Store(store.path)).get(cid)["state"] == "applied"


def test_conflict_preserves_target(project, monkeypatch):
    root, store, _, _, _ = project
    cid = execute(project, monkeypatch, lambda work: (work / "index.html").write_text("Worker edit\n"))
    service = Integrations(store)
    service.review(cid, "approve")
    (root / "index.html").write_text("Independent edit\n")
    assert service.apply(cid)["state"] == "conflict"
    assert (root / "index.html").read_text() == "Independent edit\n"


def test_rename_delete_and_branch_change(project, monkeypatch):
    root, store, _, _, _ = project
    def edit(work):
        (work / "index.html").rename(work / "home.html")
    cid = execute(project, monkeypatch, edit)
    service = Integrations(store)
    assert service.get(cid)["files"] == [{"status": "R100", "old_path": "index.html", "path": "home.html"}]
    service.review(cid, "approve")
    git(root, "switch", "-c", "other")
    assert service.apply(cid)["state"] == "conflict"
    assert (root / "index.html").is_file()
    git(root, "switch", "main")
    assert service.apply(cid)["state"] == "applied"
    assert not (root / "index.html").exists()
    assert (root / "home.html").is_file()


def test_preview_lifecycle_and_verification(project):
    root, store, pid, _, _ = project
    previews = Previews(store)
    try:
        first = previews.start(pid, root)
        assert http_check(first["url"])["status"] == "passed"
        assert previews.start(pid, root)["url"] == first["url"]
        assert previews.stop(pid)["state"] == "stopped"
        second = previews.start(pid, root)
        assert http_check(second["url"])["status"] == "passed"
        result = verify_project(root, previews, pid)
        assert result["build"]["status"] == result["http"]["status"] == "passed"
        assert result["tests"]["status"] == "not_run"
        if os.environ.get("AGENTMESH_BROWSER_SMOKE") == "1":
            assert result["browser"]["status"] == "passed"
        else:
            assert result["browser"]["status"] in {"not_run", "passed"}
    finally:
        previews.close()
    assert Previews(Store(store.path)).status(pid)["state"] == "stopped"


def test_delivery_to_local_remote(project, tmp_path):
    root, _, _, _, _ = project
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
    git(root, "remote", "add", "origin", str(remote))
    delivery = Delivery()
    assert delivery.status(root, refresh=True)["remote_branch_missing"]
    (root / "index.html").write_text("Updated\n")
    with pytest.raises(ValueError):
        delivery.commit(root, ["index.html"], "Update", False)
    result = delivery.commit(root, ["index.html"], "Update", True)
    assert result["commit"] == git(root, "rev-parse", "HEAD")
    with pytest.raises(ValueError):
        delivery.push(root, "origin", "main", False)
    assert delivery.push(root, "origin", "main", True)["behind"] == 0
    assert delivery.status(root, refresh=True)["ahead"] == 0


def test_vite_preview_when_available(tmp_path):
    cli = os.environ.get("AGENTMESH_VITE_CLI")
    if not cli or not Path(cli).is_file() or not shutil.which("npm"):
        pytest.skip("Set AGENTMESH_VITE_CLI to an existing Vite CLI for this test")
    root = tmp_path / "vite-project"
    root.mkdir()
    (root / "node_modules").mkdir()
    (root / "package.json").write_text(json.dumps({"scripts": {"dev": f'node "{Path(cli).as_posix()}"'},
                                                   "devDependencies": {"vite": "*"}}))
    (root / "index.html").write_text("<h1>Vite preview</h1>")
    store = Store(tmp_path / "mesh.sqlite3")
    pid = store.create_project("Vite", str(root))["id"]
    previews = Previews(store)
    try:
        first = previews.start(pid, root)
        assert first["kind"] == "vite" and http_check(first["url"])["status"] == "passed"
        assert previews.start(pid, root)["pid"] == first["pid"]
        previews.stop(pid)
        assert http_check(first["url"])["status"] == "failed"
        second = previews.start(pid, root)
        assert http_check(second["url"])["status"] == "passed"
    finally:
        previews.close()


def test_existing_calculator_copy(project, monkeypatch):
    source = Path(os.environ.get("AGENTMESH_CALCULATOR_SOURCE", r"D:\AgentMesh\demo-project\index.html"))
    if not source.is_file():
        pytest.skip("Existing calculator not available")
    root, store, pid, _, _ = project
    shutil.copyfile(source, root / "index.html")
    git(root, "add", "index.html")
    git(root, "commit", "-m", "Import calculator into disposable project")
    def improve(work):
        path = work / "index.html"
        html = path.read_text(encoding="utf-8")
        assert "keydown" in html and 'data-action="clear"' in html
        html = html.replace("event.key === 'Escape' || event.key === 'Delete'",
                            "event.key === 'Escape' || event.key === 'Delete' || event.key.toLowerCase() === 'c'")
        assert "event.key.toLowerCase() === 'c'" in html
        html = html.replace("<kbd>Esc</kbd> to clear", "<kbd>Esc</kbd> or <kbd>C</kbd> to clear")
        path.write_text(html, encoding="utf-8")
    cid = execute(project, monkeypatch, improve)
    service = Integrations(store)
    assert service.get(cid)["files"] == [{"status": "M", "path": "index.html"}]
    service.review(cid, "approve")
    assert service.apply(cid)["state"] == "applied"
    assert "event.key.toLowerCase() === 'c'" in (root / "index.html").read_text(encoding="utf-8")
    previews = Previews(store)
    try:
        preview = previews.start(pid, root)
        assert http_check(preview["url"])["status"] == "passed"
        browser_script = os.environ.get("AGENTMESH_BROWSER_SCRIPT")
        if browser_script:
            subprocess.run(["node", browser_script, preview["url"]], check=True, timeout=60)
        assert git(root, "diff", "--check") == ""
        Delivery().commit(root, ["index.html"], "Add clear keyboard shortcut", True)
    finally:
        previews.close()


@pytest.mark.skipif(os.environ.get("AGENTMESH_LIVE_CODEX") != "1", reason="Live Codex run is opt-in")
def test_live_codex_calculator(project):
    source = Path(os.environ.get("AGENTMESH_CALCULATOR_SOURCE", r"D:\AgentMesh\demo-project\index.html"))
    root, store, pid, wid, trees = project
    shutil.copyfile(source, root / "index.html")
    git(root, "add", "index.html")
    git(root, "commit", "-m", "Import calculator into disposable project")
    task = store.create_tasks(pid, [{"key": "live", "title": "Improve calculator keyboard controls",
        "description": "Update the existing index.html. Preserve its current clear button and keyboard support. "
                       "Add a C key shortcut to clear the calculator and document it in the existing keyboard hint. "
                       "Keep the existing calculator design and functionality.",
        "acceptance": "C clears the display, the hint mentions C, and arithmetic still works.",
        "capabilities": ["coding"]}])[0]
    store.assign_task(pid, wid, task["id"])
    result = run_one(LocalClient(store), pid, wid, "codex", trees, timeout=180, task_id=task["id"])
    assert result["status"] == "VALIDATING", result
    cid = result["checkpoint_id"]
    service = Integrations(store)
    assert any(f["path"] == "index.html" for f in service.get(cid)["files"])
    assert "index.html" in service.diff(cid)["diff"]
    service.review(cid, "approve")
    assert service.apply(cid)["state"] == "applied"
    previews = Previews(store)
    try:
        preview = previews.start(pid, root)
        assert http_check(preview["url"])["status"] == "passed"
        if os.environ.get("AGENTMESH_LIVE_CALCULATOR_BROWSER") == "1":
            from playwright.sync_api import sync_playwright
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=os.getenv("PLAYWRIGHT_BROWSER_PATH"))
                try:
                    page = browser.new_page()
                    assert page.goto(preview["url"]).ok
                    for key in ("2", "+", "3", "Enter"):
                        page.keyboard.press(key)
                    assert page.locator("#display").inner_text() == "5"
                    page.keyboard.press("c")
                    assert page.locator("#display").inner_text() == "0"
                    assert "C" in page.locator("kbd").all_inner_texts()
                finally:
                    browser.close()
        browser_script = os.environ.get("AGENTMESH_BROWSER_SCRIPT")
        if browser_script:
            subprocess.run(["node", browser_script, preview["url"]], check=True, timeout=60)
        assert git(root, "diff", "--check") == ""
        Delivery().commit(root, ["index.html"], "Improve calculator keyboard controls", True)
    finally:
        previews.close()
