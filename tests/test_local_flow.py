"""Exercise the local coordinator and simulated worker in disposable directories."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import urllib.error
import uuid

from websockets.sync.client import connect
import pytest


@pytest.mark.parametrize("check_stream", [False, True], ids=["workflow", "stream"])
def test_local_flow(tmp_path, check_stream):
    repo = tmp_path / "project"
    repo.mkdir()

    def git(*args, cwd=repo):
        return subprocess.check_output(["git", "-C", str(cwd), *args], text=True).strip()

    git("init")
    (repo / "README.md").write_text("Disposable project\n", encoding="utf-8")
    git("add", "README.md")
    git("-c", "user.name=Local Test", "-c", "user.email=test@example.invalid", "commit", "-m", "Initial")
    initial = git("rev-parse", "HEAD")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    token = uuid.uuid4().hex
    env = {**os.environ, "AGENTMESH_TOKEN": token, "AGENTMESH_PORT": str(port),
           "AGENTMESH_HOST": "127.0.0.1", "AGENTMESH_DATA": str(tmp_path / "data"),
           "AGENTMESH_WORKTREES": str(tmp_path / "worktrees")}
    base = f"http://127.0.0.1:{port}"

    def request(path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(base + path, data=data,
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as response:
            content = response.read()
        return json.loads(content) if path != "/" else content

    log_path = tmp_path / "server.log"
    with log_path.open("a", encoding="utf-8") as log:
        def start():
            proc = subprocess.Popen([sys.executable, "-m", "agentmesh"], env=env, stdout=log, stderr=log)
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError(log_path.read_text(encoding="utf-8"))
                try:
                    assert request("/health")["status"] == "ok"
                    return proc
                except OSError:
                    time.sleep(0.1)
            proc.terminate()
            proc.wait(timeout=10)
            raise RuntimeError("Coordinator startup timed out")

        proc = start()
        try:
            assert b"AgentMesh" in request("/")
            project = request("/api/projects", {"name": "Disposable", "root": str(repo)})["id"]
            prefix = f"/api/projects/{project}"
            ws_url = f"ws://127.0.0.1:{port}/ws/projects/{project}"
            if check_stream:
                with connect(ws_url) as first, connect(ws_url) as second:
                    for client in (first, second):
                        client.send(json.dumps({"type": "auth", "token": token}))
                        assert json.loads(client.recv(timeout=5))["event_type"] == "stream.ready"
                    request(prefix + "/workers", {"name": "Simulator", "provider": "simulated", "capabilities": ["coding"]})
                    for client in (first, second):
                        assert json.loads(client.recv(timeout=5))["event_type"] == "worker.created"
                with connect(ws_url) as reconnected:
                    reconnected.send(json.dumps({"type": "auth", "token": token}))
                    assert json.loads(reconnected.recv(timeout=5))["event_type"] == "stream.ready"
                    assert request(prefix + "/events")["events"]
                    request(prefix + "/workers", {"name": "Second", "provider": "simulated", "capabilities": ["coding"]})
                    assert json.loads(reconnected.recv(timeout=5))["event_type"] == "worker.created"
                return
            worker = request(prefix + "/workers", {"name": "Simulator", "provider": "simulated", "capabilities": ["coding"]})["id"]
            tasks = request(prefix + "/tasks", {"tasks": [
                {"key": "a", "title": "First", "capabilities": ["coding"]},
                {"key": "b", "title": "Second", "depends": ["a"], "capabilities": ["coding"]}
            ]})["tasks"]
            assert [t["status"] for t in tasks] == ["READY", "PENDING"]
            with pytest.raises(urllib.error.HTTPError) as rejected:
                request(prefix + "/assign", {"worker_id": worker, "task_id": tasks[1]["id"]})
            assert rejected.value.code == 409

            def run_worker():
                result = subprocess.run([sys.executable, "-m", "agentmesh.worker", "--project", project,
                    "--worker", worker, "--provider", "simulated", "--repository", str(repo),
                    "--worktrees", str(tmp_path / "worktrees"), "--once", "--server", base],
                    env=env, text=True, capture_output=True, timeout=45)
                assert result.returncode == 0, result.stderr
                return json.loads(result.stdout)

            checkpoints = []
            for task in tasks:
                result = run_worker()
                assert result["task_id"] == task["id"]
                checkpoint = result["checkpoint_id"]
                checkpoints.append(checkpoint)
                diff = request(f"/api/checkpoints/{checkpoint}/diff")["diff"]
                assert "agentmesh-simulation.md" in diff
                assert request(f"/api/tasks/{task['id']}/review", {"decision": "approve"})["status"] == "COMPLETED"
            assert request(f"/api/checkpoints/compare/{checkpoints[0]}/{checkpoints[1]}")["artifact_diff"]
            assert request(f"/api/checkpoints/{checkpoints[0]}/restore-preview", {})["project_clean"]
            restored = request(prefix + f"/checkpoints/{checkpoints[0]}/restore", {})
            assert (tmp_path / "worktrees") in __import__("pathlib").Path(restored["worktree_path"]).parents
            assert git("rev-parse", "HEAD") == initial
            assert git("status", "--porcelain") == ""
            assert git("status", "--porcelain", cwd=restored["worktree_path"]) == ""
            assert (__import__("pathlib").Path(restored["worktree_path"]) / "agentmesh-simulation.md").is_file()
        finally:
            proc.terminate()
            proc.wait(timeout=10)
        proc = start()
        try:
            assert len(request(prefix + "/checkpoints")["checkpoints"]) == 2
            assert all(t["status"] == "COMPLETED" for t in request(prefix + "/tasks")["tasks"])
            assert request(prefix + "/restorations")["restorations"]
        finally:
            proc.terminate()
            proc.wait(timeout=10)
