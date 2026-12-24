from pathlib import Path
import os
import shutil
import sqlite3
import subprocess
import uuid

from fastapi.testclient import TestClient
import pytest

from agentmesh import api
from agentmesh.delivery import Delivery
from agentmesh.github_delivery import DeliveryError, GitHubDelivery, github_https_repo
from agentmesh.store import Store
from agentmesh.worktrees import Worktrees
from test_v1_acceptance import git, project_at


class LocalTransport(GitHubDelivery):
    """Fake the GitHub identity and transport boundary, using real Git refs behind it."""
    login = "fixture-account"
    can_push = True
    repo = "fixture/disposable"
    fail = None
    writes = 0

    def repository(self, root, remote):
        return self.repo

    def _api(self, endpoint):
        if endpoint == "user":
            return {"login": self.login}
        return {"full_name": self.repo, "permissions": {"push": self.can_push}, "default_branch": "main"}

    def _remote_command(self, root, *args, timeout=45):
        if args[0] == "push" and "--dry-run" not in args:
            self.writes += 1
            if self.fail == "rejected":
                raise DeliveryError("push_rejected", "The remote rejected the push.")
            if self.fail == "before":
                self.fail = None
                raise DeliveryError("network", "The remote connection was interrupted.", uncertain=True)
            result = git(root, *args)
            if self.fail == "after":
                self.fail = "verify"
            return result
        if args[0] == "ls-remote" and self.fail == "verify":
            self.fail = None
            raise DeliveryError("network", "The verification request was interrupted.", uncertain=True)
        return git(root, *args)


@pytest.fixture
def mesh(tmp_path, monkeypatch):
    repo = project_at(tmp_path / "project")
    remote = tmp_path / "bare.git"
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "config", "user.name", "Delivery Test")
    git(repo, "config", "user.email", "fixture@example.invalid")
    store = Store(tmp_path / "delivery.sqlite3")
    project_id = store.create_project("Test delivery", str(repo))["id"]
    other = store.create_project("Other project", str(repo))["id"]
    transport = LocalTransport()
    monkeypatch.setattr(api, "TOKEN", "local-fixture")
    monkeypatch.setattr(api, "store", store)
    monkeypatch.setattr(api, "github_delivery", transport)
    client = TestClient(api.app, headers={"Authorization": "Bearer local-fixture"})
    yield repo, remote, store, project_id, other, transport, client
    client.close()


def planner(client, project):
    prefix = f"/api/projects/{project}/delivery/github/plan"
    response = client.post(prefix, json={})
    assert response.status_code == 200, response.text
    plan = response.json()
    return plan, prefix + f"/{plan['id']}/publish"


def test_prepare_confirm_verify_history_and_duplicate(mesh):
    repo, remote, store, pid, other, service, client = mesh
    delivery = f"/api/projects/{pid}/delivery"
    access = client.get(delivery + "/github/access").json()
    assert access["login"] == "fixture-account" and access["can_push"]
    assert client.post(delivery + "/branch", json={"name": "delivery/review"}).status_code == 409
    assert client.post(delivery + "/branch", json={"name": "delivery/review", "confirmed": True}).status_code == 200
    (repo / "reviewed.txt").write_text("Reviewed material", encoding="utf-8")
    commit = client.post(delivery + "/commit", json={"paths": ["reviewed.txt"], "message": "Reviewed change", "confirmed": True}).json()
    git(repo, "tag", "-am", "Local release marker", "local-only")
    git(repo, "config", "push.followTags", "true")
    plan, endpoint = planner(client, pid)
    assert (plan["repository"], plan["branch"], plan["commit"]) == ("fixture/disposable", "delivery/review", commit["commit"])
    assert "reviewed.txt" in plan["changed"] and plan["state"] == "prepared"
    assert service.writes == 0 and not git(remote, "for-each-ref")
    assert client.post(endpoint, json={}).status_code == 409
    assert client.post(endpoint.replace(pid, other), json={"confirmed": True}).status_code == 404
    verified = client.post(endpoint, json={"confirmed": True}).json()
    assert verified["state"] == "verified"
    assert git(remote, "rev-parse", "refs/heads/delivery/review") == commit["commit"]
    assert git(remote, "tag", "--list") == ""
    assert Store(store.path).delivery_plan(pid, plan["id"]) == verified
    assert client.post(endpoint, json={"confirmed": True}).json() == verified
    second_plan, next_endpoint = planner(client, pid)
    assert second_plan["id"] != plan["id"]
    assert client.post(next_endpoint, json={"confirmed": True}).json()["outcome"]["already_present"]
    assert service.writes == 1
    assert [r["action"] for r in store.delivery_history(pid)] == ["github_verified", "commit"]


@pytest.mark.parametrize("mode, expected_writes", [("before", 2), ("after", 1)])
def test_retry_distinguishes_transport_failure_from_missing_receipt(mesh, mode, expected_writes):
    _, remote, store, pid, _, service, client = mesh
    plan, endpoint = planner(client, pid)
    service.fail = mode
    response = client.post(endpoint, json={"confirmed": True})
    assert response.status_code == 409 and response.json()["detail"]["retryable"]
    assert store.delivery_plan(pid, plan["id"])["state"] == "verification_pending"
    assert store.delivery_history(pid) == []
    assert client.post(endpoint, json={"confirmed": True}).json()["state"] == "verified"
    assert git(remote, "rev-parse", "refs/heads/main") == plan["commit"]
    assert service.writes == expected_writes and len(store.delivery_history(pid)) == 1


def test_rejected_push_and_stale_remote_receive_no_receipt(mesh):
    repo, remote, store, pid, _, service, client = mesh
    plan, endpoint = planner(client, pid)
    service.fail = "rejected"
    response = client.post(endpoint, json={"confirmed": True})
    assert response.status_code == 409 and response.json()["detail"]["code"] == "push_rejected"
    assert store.delivery_plan(pid, plan["id"])["state"] == "rejected"
    service.fail = None
    shadow = project_at(repo.parent / "independent")
    git(shadow, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "--allow-empty", "-m", "Independent remote change")
    git(shadow, "push", str(remote), "HEAD:refs/heads/main")
    response = client.post(endpoint, json={"confirmed": True})
    assert response.json()["detail"]["code"] == "remote_changed"
    assert service.writes == 1 and store.delivery_history(pid) == []


@pytest.mark.parametrize("changed", ["account", "head", "repository"])
def test_review_stays_bound_to_exact_target(mesh, changed):
    repo, _, store, pid, _, service, client = mesh
    plan, endpoint = planner(client, pid)
    if changed == "account":
        service.login = "other-account"
    elif changed == "repository":
        service.repo = "other/disposable"
    else:
        git(repo, "commit", "--allow-empty", "-m", "New HEAD")
    assert client.post(endpoint, json={"confirmed": True}).status_code == 409
    assert store.delivery_plan(pid, plan["id"])["state"] == "rejected"
    assert service.writes == 0


def test_access_and_authentication_errors_are_explicit(mesh, monkeypatch):
    _, _, _, pid, _, service, client = mesh
    path = f"/api/projects/{pid}/delivery/github"
    service.can_push = False
    assert client.post(path + "/plan", json={}).status_code == 403
    real = GitHubDelivery()
    monkeypatch.setattr(api, "github_delivery", real)
    monkeypatch.setattr(real, "repository", lambda *_: "fixture/disposable")
    monkeypatch.setattr(shutil, "which", lambda command: None)
    result = client.get(path + "/access")
    assert result.status_code == 503 and result.json()["detail"]["code"] == "missing_cli"


def test_remote_syntax_cannot_embed_credentials_or_change_host():
    assert github_https_repo("https://github.com/fixture/disposable.git") == "fixture/disposable"
    for value in ("https://user:credential@github.com/fixture/disposable.git", "https://example.invalid/fixture/disposable",
                  "https://github.com/fixture/disposable?token=fixture"):
        with pytest.raises(DeliveryError) as exc:
            github_https_repo(value)
        assert "credential@" not in str(exc.value)


def test_commit_credential_filter_leaves_files_and_index_intact(mesh):
    repo, _, _, pid, _, _, client = mesh
    file = repo / "config.txt"
    file.write_text("client_secret=not-a-real-test-credential\n", encoding="utf-8")
    result = client.post(f"/api/projects/{pid}/delivery/commit", json={
        "paths": [file.name], "message": "A selected change", "confirmed": True,
    })
    assert result.status_code == 409 and "not-a-real-test-credential" not in result.text
    assert file.is_file() and git(repo, "diff", "--cached", "--name-only") == ""


def test_unicode_worktree_can_checkpoint_without_touching_project(tmp_path):
    folder = tmp_path / "space and café"
    folder.mkdir()
    repo = project_at(folder / "application")
    trees = Worktrees(repo, folder / "worker trees")
    worktree = trees.create("test", 1)
    name = "résumé 日本語.txt"
    (Path(worktree["path"]) / name).write_text("Unicode works", encoding="utf-8")
    result = trees.commit_checkpoint(worktree["path"], base_commit=worktree["base_commit"])
    assert result["files"] == [name]
    assert git(repo, "status", "--porcelain") == ""


def test_v6_delivery_history_migrates_to_v7(tmp_path):
    db = tmp_path / "coordinator.db"
    v6 = Store(db)
    project = v6.create_project("Existing project", str(tmp_path))["id"]
    v6.save_delivery(project, "commit", {"commit": "before-migration"})
    with sqlite3.connect(db) as connection:
        connection.execute("DROP TABLE github_delivery_plans")
        connection.execute("PRAGMA user_version=6")
    migrated = Store(db)
    assert migrated.delivery_history(project)[0]["details"]["commit"] == "before-migration"
    assert migrated.latest_delivery_plan(project) is None
    backup, = tmp_path.glob("coordinator.db.pre-v7-*.bak")
    with sqlite3.connect(backup) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (6,)


@pytest.mark.skipif(os.getenv("AGENTMESH_APPROVE_DISPOSABLE_PUSH") != "1"
                    or not os.getenv("AGENTMESH_LIVE_GITHUB_REPO"), reason="Live GitHub test needs an approved disposable HTTPS remote")
def test_live_github_delivery_uses_agentmesh_routes(tmp_path, monkeypatch):
    url = os.environ["AGENTMESH_LIVE_GITHUB_REPO"]
    if github_https_repo(url).casefold() == "aadityapandey1109-dot/agentmesh":
        pytest.fail("Use a disposable GitHub repository, not the AgentMesh repository.")
    repo = project_at(tmp_path / "project")
    git(repo, "remote", "add", "origin", url)
    store = Store(tmp_path / "store.db")
    pid = store.create_project("Disposable delivery", str(repo))["id"]
    monkeypatch.setattr(api, "TOKEN", "live-fixture")
    monkeypatch.setattr(api, "store", store)
    monkeypatch.setattr(api, "github_delivery", GitHubDelivery())
    monkeypatch.setattr(api, "delivery", Delivery())
    branch = "agentmesh-check-" + uuid.uuid4().hex[:12]
    with TestClient(api.app, headers={"Authorization": "Bearer live-fixture"}) as client:
        response = client.post(f"/api/projects/{pid}/delivery/branch", json={"name": branch, "confirmed": True})
        assert response.status_code == 200, response.text
        plan, endpoint = planner(client, pid)
        assert client.post(endpoint, json={}).status_code == 409
        published = client.post(endpoint, json={"confirmed": True})
        assert published.status_code == 200, published.text
        assert published.json()["outcome"]["commit"] == plan["commit"]
        assert store.delivery_history(pid)[0]["details"]["commit"] == plan["commit"]


def test_preparation_refuses_externally_committed_credential_pattern(mesh):
    repo, _, _, pid, _, service, client = mesh
    secret_like_fixture = "client_secret=not-a-real-test-credential"
    (repo / "historical.txt").write_text(secret_like_fixture, encoding="utf-8")
    git(repo, "add", "historical.txt")
    git(repo, "commit", "-m", "Commit made outside AgentMesh")
    result = client.post(f"/api/projects/{pid}/delivery/github/plan", json={})
    assert result.status_code == 409 and result.json()["detail"]["code"] == "credential_filter"
    assert secret_like_fixture not in result.text and service.writes == 0
