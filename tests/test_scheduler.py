"""HTTP acceptance checks for the application-owned simulated scheduler."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading

import pytest


@pytest.fixture
def mesh(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

    git("init")
    (repo / "README.md").write_text("Disposable test\n", encoding="utf-8")
    git("add", "README.md")
    git("-c", "user.name=Local Test", "-c", "user.email=test@example.invalid", "commit", "-m", "Initial")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    token = uuid.uuid4().hex
    env = {**os.environ, "AGENTMESH_TOKEN": token, "AGENTMESH_HOST": "127.0.0.1",
           "AGENTMESH_PORT": str(port), "AGENTMESH_DATA": str(tmp_path / "data"),
           "AGENTMESH_WORKTREES": str(tmp_path / "worktrees")}
    process = None
    log = (tmp_path / "server.log").open("a", encoding="utf-8")

    def request(path, body=None, method=None):
        req = urllib.request.Request(f"http://127.0.0.1:{port}" + path,
              data=None if body is None else json.dumps(body).encode(), method=method,
              headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as response:
            return json.load(response)

    def stop():
        nonlocal process
        if process is not None:
            process.terminate()
            process.wait(timeout=15)
            process = None

    def start():
        nonlocal process
        process = subprocess.Popen([sys.executable, "-m", "agentmesh"], env=env, stdout=log, stderr=log)
        for _ in range(150):
            if process.poll() is not None:
                raise RuntimeError("Coordinator exited during startup")
            try:
                if request("/health")["scheduler"] == "running":
                    return
            except OSError:
                pass
            time.sleep(0.1)
        raise RuntimeError("Coordinator startup timed out")

    try:
        request.port = port
        request.token = token
        start()
        project = request("/api/projects", {"name": "Fixture", "root": str(repo)})["id"]
        yield request, project, start, stop, git
    finally:
        stop()
        log.close()


def wait_state(request, project, task, state):
    for _ in range(150):
        rows = request(f"/api/projects/{project}/tasks")["tasks"]
        result = next(t for t in rows if t["id"] == task)
        if result["status"] == state:
            return result
        time.sleep(0.1)
    raise AssertionError(f"Expected {state}, got {result['status']}")


def test_worker_lifecycle_and_restart(mesh):
    request, project, start, stop, _ = mesh
    prefix = f"/api/projects/{project}"
    worker = request(prefix + "/workers", {"name": "Test Worker", "provider": "simulated", "capabilities": ["coding"]})
    path = prefix + "/workers/" + worker["id"]
    assert request(path)["status"] == "idle"
    assert request(path + "/offline", {})["status"] == "offline"
    assert request(path + "/offline", {})["status"] == "offline"
    task = request(prefix + "/tasks", {"tasks": [{"key": "a", "title": "Report"}]})["tasks"][0]["id"]
    with pytest.raises(urllib.error.HTTPError) as exc:
        request(prefix + "/assign", {"worker_id": worker["id"], "task_id": task})
    assert exc.value.code == 409
    stop()
    start()
    assert request(path)["status"] == "offline"
    assert request(path + "/online", {})["status"] == "idle"
    assert request(path + "/online", {})["status"] == "idle"
    request(prefix + "/assign", {"worker_id": worker["id"], "task_id": task})
    wait_state(request, project, task, "VALIDATING")
    request(f"/api/tasks/{task}/review", {"decision": "approve"})
    assert request(path)["status"] == "idle"
    assert request(path, method="DELETE")["deleted"]
    assert request(path, method="DELETE")["deleted"]
    assert request(prefix + "/workers")["workers"] == []
    assert wait_state(request, project, task, "COMPLETED")


def test_automatic_execution_and_failure(mesh):
    request, project, _, _, git = mesh
    prefix = f"/api/projects/{project}"
    worker = request(prefix + "/workers", {"name": "Execution Worker", "provider": "simulated"})
    tasks = request(prefix + "/tasks", {"tasks": [
        {"key": "a", "title": "Generate Test Report", "description": "simulation: echo\nmessage: hello"},
        {"key": "b", "title": "Expected failure", "description": "simulation: fail", "depends": ["a"]},
    ]})["tasks"]
    request(prefix + "/assign", {"worker_id": worker["id"], "task_id": tasks[0]["id"]})
    wait_state(request, project, tasks[0]["id"], "VALIDATING")
    logs = request(f"/api/tasks/{tasks[0]['id']}/logs")["events"]
    assert any(e["event_type"] == "task.progress" for e in logs)
    checkpoint = request(prefix + "/checkpoints")["checkpoints"][0]
    assert checkpoint["changed_files"] == ["agentmesh-simulation.md"]
    detail = request("/api/checkpoints/" + checkpoint["id"])
    assert json.loads(detail["artifact"])["usage"]["message"] == "hello"
    request(f"/api/tasks/{tasks[0]['id']}/review", {"decision": "approve"})
    request(prefix + "/assign", {"worker_id": worker["id"], "task_id": tasks[1]["id"]})
    wait_state(request, project, tasks[1]["id"], "FAILED")
    retried = request(f"/api/tasks/{tasks[1]['id']}/retry", {})
    assert retried["status"] == "ASSIGNED"
    assert wait_state(request, project, tasks[1]["id"], "FAILED")["attempts"] == 2
    assert git("status", "--porcelain") == ""


@pytest.mark.skipif(not shutil.which("powershell.exe"), reason="Windows PowerShell required")
def test_launcher_detects_running_instance(mesh):
    request, _, _, _, _ = mesh
    script = Path(__file__).resolve().parent.parent / "scripts" / "start-agentmesh.ps1"
    result = subprocess.run(["powershell.exe", "-NoProfile", "-File", str(script), "-Port", str(request.port)],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 0
    assert "already running" in result.stdout
    assert request("/health")["scheduler"] == "running"


@pytest.mark.skipif(not shutil.which("powershell.exe"), reason="Windows PowerShell required")
def test_launcher_explains_older_instance():
    class LegacyHealth(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), LegacyHealth)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        script = Path(__file__).resolve().parent.parent / "scripts" / "start-agentmesh.ps1"
        result = subprocess.run(["powershell.exe", "-NoProfile", "-File", str(script),
                                 "-Port", str(server.server_port)], capture_output=True, text=True, timeout=15)
        assert result.returncode != 0
        assert "older or incompatible AgentMesh server" in result.stderr
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
