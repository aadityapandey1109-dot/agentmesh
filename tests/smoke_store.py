"""Dependency-free smoke checks for the SQLite scheduler core."""
import tempfile
import unittest
import sqlite3
from pathlib import Path
import subprocess
import hashlib
import time
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from agentmesh.store import Store
from agentmesh.worktrees import Worktrees, WorktreeError
from agentmesh.providers import Provider, CodexProvider, ClaudeCodeProvider, AntigravityProvider, SimulatedProvider

class StoreSmoke(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.store=Store(Path(self.temp.name)/"state.sqlite3")
        self.project=self.store.create_project("sample",self.temp.name)["id"]

    def test_dependencies_and_stale_lease(self):
        tasks=self.store.create_tasks(self.project,[
            {"key":"api","title":"API","acceptance":"API test passes","capabilities":["python"]},
            {"key":"ui","title":"UI","depends":["api"],"capabilities":["python"]},
        ])
        self.assertEqual([x["status"] for x in tasks],["READY","PENDING"])
        self.assertEqual(tasks[0]["acceptance"],"API test passes")
        worker=self.store.register_worker(self.project,"manual","simulated",["python"])
        task=self.store.claim(self.project,worker["id"]); self.assertEqual(task["id"],tasks[0]["id"])
        self.store.transition(task["id"],worker["id"],task["lease_token"],task["version"],"RUNNING")
        with self.assertRaises(PermissionError): self.store.transition(task["id"],worker["id"],"stale",task["version"],"VALIDATING")
        artifact = "test checkpoint"
        self.store.save_checkpoint(task["id"], worker["id"], task["lease_token"], task["version"], None, None,
                                   artifact, hashlib.sha256(artifact.encode()).hexdigest())
        self.store.transition(task["id"],worker["id"],task["lease_token"],task["version"],"VALIDATING")
        with self.assertRaisesRegex(PermissionError,"reviewer"):
            self.store.transition(task["id"],worker["id"],task["lease_token"],task["version"],"COMPLETED")
        self.store.review(task["id"],"approve")
        self.assertEqual(self.store.claim(self.project,worker["id"])["id"],tasks[1]["id"])

    def test_cycle_rolls_back_plan(self):
        with self.assertRaisesRegex(ValueError,"cycle"):
            self.store.create_tasks(self.project,[{"key":"a","title":"A","depends":["b"]},{"key":"b","title":"B","depends":["a"]}])
        self.assertEqual(self.store.list_tasks(self.project),[])

    def test_capability_filter(self):
        self.store.create_tasks(self.project,[{"key":"gpu","title":"GPU","capabilities":["gpu"]}])
        worker=self.store.register_worker(self.project,"cpu","simulated",["cpu"])
        self.assertIsNone(self.store.claim(self.project,worker["id"]))
        self.assertEqual(self.store.get_project(self.project)["root"],self.temp.name)

    def test_worktree_checkpoint_is_recoverable_and_cleanup_preserves_dirty(self):
        repo=Path(self.temp.name)/"repo"; repo.mkdir()
        subprocess.run(["git","init","-q",str(repo)],check=True)
        (repo/"README.md").write_text("sample\n")
        subprocess.run(["git","-C",str(repo),"-c","user.name=Test","-c","user.email=test@example.invalid","add","README.md"],check=True)
        subprocess.run(["git","-C",str(repo),"-c","user.name=Test","-c","user.email=test@example.invalid","commit","-qm","initial"],check=True)
        with self.assertRaisesRegex(WorktreeError,"outside"):
            Worktrees(repo,repo/"nested-worktrees")
        manager=Worktrees(repo,Path(self.temp.name)/"worktrees"); info=manager.create("task/one",1)
        work=Path(info["path"]); (work/"result.py").write_bytes(b"value = 3\r\n")
        checkpoint=manager.inspect(work)
        self.assertEqual(checkpoint["files"],["result.py"])
        self.assertEqual(checkpoint["untracked"][0]["content"],"value = 3\r\n")
        self.assertEqual(len(checkpoint["sha256"]),64)
        with self.assertRaisesRegex(WorktreeError,"uncommitted"):
            manager.cleanup(work)

    def test_commit_checkpoint_and_restore_into_separate_worktree(self):
        repo=Path(self.temp.name)/"repo-restore"; repo.mkdir()
        subprocess.run(["git","init","-q",str(repo)],check=True)
        (repo/"README.md").write_text("base\n")
        subprocess.run(["git","-C",str(repo),"-c","user.name=Test","-c","user.email=test@example.invalid","add","README.md"],check=True)
        subprocess.run(["git","-C",str(repo),"-c","user.name=Test","-c","user.email=test@example.invalid","commit","-qm","initial"],check=True)
        manager=Worktrees(repo,Path(self.temp.name)/"restore-worktrees")
        wt=manager.create("restore-task",1); work=Path(wt["path"])
        (work/"result.txt").write_text("checkpoint payload\n")
        checkpoint=manager.commit_checkpoint(work,"test checkpoint")
        self.assertTrue(checkpoint["created_commit"])
        self.assertEqual(checkpoint["files"],["result.txt"])
        self.assertIn("checkpoint payload",checkpoint["untracked"][0]["content"])
        self.assertEqual(manager.inspect(work)["files"],[])
        preview=manager.preview_restore(checkpoint["commit"])
        self.assertTrue(preview["project_clean"])
        restored=manager.restore(checkpoint["commit"])
        self.assertEqual((Path(restored["worktree_path"])/"result.txt").read_text(),"checkpoint payload\n")
        self.assertNotEqual(Path(restored["worktree_path"]),repo)

    def test_simulated_provider_is_deterministic_and_local(self):
        workspace=Path(self.temp.name)/"simulated"; workspace.mkdir()
        provider=SimulatedProvider()
        self.assertTrue(provider.info().authenticated)
        first=provider.run("do a task",workspace)
        content=(workspace/"agentmesh-simulation.md").read_text()
        self.assertEqual(first.returncode,0)
        self.assertIn('"digest":',content)
        with self.assertRaisesRegex(Exception,"already exists"):
            provider.run("do a task",workspace)

    def test_checkpoint_integrity_and_expired_lease_reassignment(self):
        task=self.store.create_tasks(self.project,[{"key":"a","title":"A"}])[0]
        worker=self.store.register_worker(self.project,"one","manual",[])
        other=self.store.register_worker(self.project,"two","manual",[])
        assigned=self.store.claim(self.project,worker["id"],lease_seconds=0.15)
        artifact="patch payload"
        saved=self.store.save_checkpoint(task["id"],worker["id"],assigned["lease_token"],assigned["version"],"branch",None,artifact,hashlib.sha256(artifact.encode()).hexdigest())
        self.assertEqual(self.store.latest_checkpoint(task["id"])["id"],saved["id"])
        time.sleep(.16)
        self.store.set_worker_online(self.project,worker["id"],False)
        self.store.recover_expired()
        self.assertEqual(self.store.get_task(task["id"])["status"],"FAILED")
        self.store.retry_task(task["id"])
        replacement=self.store.claim(self.project,other["id"])
        self.assertEqual(replacement["id"],task["id"])
        with self.assertRaises(PermissionError): self.store.transition(task["id"],worker["id"],assigned["lease_token"],assigned["version"],"RUNNING")
        with self.assertRaises(PermissionError): self.store.save_checkpoint(task["id"],worker["id"],assigned["lease_token"],assigned["version"],"branch",None,artifact,hashlib.sha256(artifact.encode()).hexdigest())

    def test_heartbeat_extends_only_current_lease(self):
        task=self.store.create_tasks(self.project,[{"key":"a","title":"A"}])[0]
        worker=self.store.register_worker(self.project,"one","manual",[])
        assigned=self.store.claim(self.project,worker["id"],lease_seconds=10)
        renewed=self.store.heartbeat(task["id"],worker["id"],assigned["lease_token"],assigned["version"],30)
        self.assertGreater(renewed["lease_until"],assigned["lease_until"])
        with self.assertRaises(PermissionError): self.store.heartbeat(task["id"],worker["id"],"wrong",assigned["version"])

    def test_provider_process_is_bounded_and_collects_output(self):
        class Fixture(Provider):
            name="fixture"; candidates=()
            def locate(self): return sys.executable
            def command(self, executable, task): return [executable,"-c","print('completed')"]
        result=Fixture().run("task",self.temp.name,timeout=5)
        self.assertEqual(result.returncode,0)
        self.assertIn("completed",result.stdout)
        self.assertIsNone(result.error)

    def test_provider_process_cancels_on_lease_loss(self):
        class Fixture(Provider):
            name="fixture"; candidates=()
            def locate(self): return sys.executable
            def command(self, executable, task): return [executable,"-c","import time; time.sleep(10)"]
        cancel=threading.Event(); timer=threading.Timer(.1,cancel.set); timer.start(); self.addCleanup(timer.cancel)
        result=Fixture().run("task",self.temp.name,timeout=5,cancel=cancel)
        self.assertEqual(result.error,"cancelled after lease loss")

    def test_provider_commands_use_documented_bounded_modes(self):
        self.assertIn("--sandbox",CodexProvider().command("codex","task"))
        self.assertIn("--permission-prompts",ClaudeCodeProvider().command("claude","task"))
        self.assertIn("accept-edits",AntigravityProvider().command("agy","task"))

    def test_rejected_review_releases_task_for_retry(self):
        task=self.store.create_tasks(self.project,[{"key":"a","title":"A"}])[0]
        worker=self.store.register_worker(self.project,"one","manual",[])
        assigned=self.store.claim(self.project,worker["id"])
        for state in ("RUNNING","CHECKPOINTING","VALIDATING"):
            self.store.transition(task["id"],worker["id"],assigned["lease_token"],assigned["version"],state)
        reviewed=self.store.review(task["id"],"reject")
        self.assertEqual(reviewed["status"],"READY")
        retry=self.store.claim(self.project,worker["id"])
        self.assertEqual(retry["id"],task["id"])
        self.assertGreater(retry["version"],assigned["version"])

    def test_concurrent_workers_never_share_one_claim(self):
        self.store.create_tasks(self.project,[{"key":"a","title":"A"}])
        workers=[self.store.register_worker(self.project,str(i),"manual",[]) for i in range(2)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            claims=list(pool.map(lambda w:self.store.claim(self.project,w["id"]),workers))
        self.assertEqual(sum(claim is not None for claim in claims),1)

    def test_schema_migration_adds_acceptance(self):
        path=Path(self.temp.name)/"old.sqlite3"
        db=sqlite3.connect(path)
        db.executescript("""
        CREATE TABLE projects(id TEXT PRIMARY KEY,name TEXT NOT NULL,root TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE tasks(id TEXT PRIMARY KEY,project_id TEXT NOT NULL,title TEXT NOT NULL,description TEXT NOT NULL,acceptance TEXT NOT NULL DEFAULT '',capabilities TEXT NOT NULL,depends TEXT NOT NULL,status TEXT NOT NULL,version INTEGER NOT NULL DEFAULT 0,worker_id TEXT,lease_token TEXT,lease_until TEXT,attempts INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL);
        CREATE TABLE checkpoints(id TEXT PRIMARY KEY,task_id TEXT NOT NULL,worker_id TEXT NOT NULL,version INTEGER NOT NULL,branch TEXT,commit_hash TEXT,patch TEXT NOT NULL,sha256 TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE task_dependencies(task_id TEXT NOT NULL,depends_on TEXT NOT NULL,PRIMARY KEY(task_id,depends_on));
        INSERT INTO projects VALUES('legacy-project','Legacy','/legacy','2026-01-01T00:00:00+00:00');
        INSERT INTO tasks VALUES('legacy-task','legacy-project','Keep me','description','criteria','[]','[]','COMPLETED',1,NULL,NULL,NULL,1,'2026-01-01T00:00:00+00:00');
        INSERT INTO checkpoints VALUES('legacy-checkpoint','legacy-task','worker',1,'agentmesh/old','deadbeef','artifact','sha','2026-01-01T00:00:00+00:00');
        PRAGMA user_version=1;
        """);db.commit();db.close()
        Store(path)
        db=sqlite3.connect(path)
        self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],7)
        self.assertEqual(db.execute("SELECT name FROM projects WHERE id='legacy-project'").fetchone()[0],"Legacy")
        self.assertEqual(db.execute("SELECT title FROM tasks WHERE id='legacy-task'").fetchone()[0],"Keep me")
        migrated=db.execute("SELECT project_id,review_status,changed_files FROM checkpoints WHERE id='legacy-checkpoint'").fetchone()
        self.assertEqual(tuple(migrated),("legacy-project","pending","[]"))
        db.close()

    def test_checkpoint_rejects_common_secrets_and_env_paths(self):
        task=self.store.create_tasks(self.project,[{"key":"a","title":"A"}])[0]
        worker=self.store.register_worker(self.project,"one","manual",[])
        assigned=self.store.claim(self.project,worker["id"])
        for artifact in ('{"API_KEY":"sk-abcdefghijklmnopqrstuvwxyz123456"}', '{"path":".env.local","content":"not shown"}'):
            with self.assertRaisesRegex(ValueError,"credentials"):
                self.store.save_checkpoint(task["id"],worker["id"],assigned["lease_token"],assigned["version"],None,None,artifact,hashlib.sha256(artifact.encode()).hexdigest())

if __name__=="__main__": unittest.main(verbosity=2)
