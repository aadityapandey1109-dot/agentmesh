import sqlite3

from agentmesh.store import Store


def test_migration_preserves_existing_records(tmp_path):
    path = tmp_path / "mesh.sqlite3"
    store = Store(path)
    project = store.create_project("Existing", str(tmp_path))["id"]
    worker = store.register_worker(project, "Existing worker", "simulated", [])
    task = store.create_tasks(project, [{"key": "a", "title": "Existing task"}])[0]
    # Reproduce the previous schema in this disposable database.
    with sqlite3.connect(path) as db:
        db.execute("ALTER TABLE workers DROP COLUMN deleted")
        db.execute("PRAGMA user_version=2")
    migrated = Store(path)
    assert migrated.get_worker(project, worker["id"])["name"] == "Existing worker"
    assert migrated.get_task(task["id"])["title"] == "Existing task"
    backups = list(tmp_path.glob("*.pre-v3-*.bak"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2


def test_interrupted_execution_requires_explicit_retry(tmp_path):
    path = tmp_path / "mesh.sqlite3"
    store = Store(path)
    project = store.create_project("Recovery", str(tmp_path))["id"]
    worker = store.register_worker(project, "Worker", "simulated", [])["id"]
    task = store.create_tasks(project, [{"key": "a", "title": "Interrupted"}])[0]["id"]
    store.assign_task(project, worker, task)
    claim = store.claim(project, worker, task_id=task)
    store.transition(task, worker, claim["lease_token"], claim["version"], "RUNNING")
    with store.db() as db:
        db.execute("UPDATE tasks SET lease_until='2000-01-01T00:00:00+00:00' WHERE id=?", (task,))
    restarted = Store(path)
    restarted.recover_expired()
    assert restarted.get_task(task)["status"] == "FAILED"
    assert restarted.get_task(task)["attempts"] == 1
