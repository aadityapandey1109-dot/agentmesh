"""Application-owned dispatch for explicitly assigned local tasks."""
import asyncio
import logging
import os
import threading

from .providers import PROVIDERS, ProviderError
from .diagnostics import log_event
from .resources import configured_limit, sample_resources
from .worker import run_one
from .worktrees import Worktrees

log = logging.getLogger("agentmesh.scheduler")


class LocalClient:
    def __init__(self, store):
        self.store = store
        self.claimed_version = None

    def progress(self, task_id, lease, stage):
        self.store.execution_event(task_id, lease["worker_id"], "task.progress", {"stage": stage})

    def failure(self, task_id, lease, reason):
        self.store.execution_event(task_id, lease["worker_id"], "task.error", {"reason": reason})

    def worktree(self, task_id, lease, path):
        self.store.execution_event(task_id, lease["worker_id"], "task.worktree", {"path": path})

    def execution_details(self, task_id, lease, kind, details):
        return self.store.record_execution_details(task_id, lease["worker_id"], lease["lease_token"],
                                                   lease["version"], kind, details)

    def dependency_context(self, task_id):
        return self.store.dependency_context(task_id)

    def request(self, method, path, payload=None):
        parts = path.strip("/").split("/")
        if method == "GET" and len(parts) == 3 and parts[1] == "projects":
            return self.store.get_project(parts[2])
        if parts[1] == "projects" and parts[3] == "claim":
            task = self.store.claim(parts[2], payload["worker_id"], payload["lease_seconds"], payload.get("task_id"))
            if task:
                self.claimed_version = task["version"]
            return {"task": task}
        if parts[1] == "tasks":
            task_id, operation = parts[2:]
            p = payload
            lease = (task_id, p["worker_id"], p["lease_token"], p["version"])
            if operation == "transition":
                self.store.transition(*lease, p["state"])
                return {"ok": True}
            if operation == "heartbeat":
                return self.store.heartbeat(*lease, p["lease_seconds"])
            if operation == "checkpoints":
                return self.store.save_checkpoint(*lease, p["branch"], p["commit_hash"], p["artifact"], p["sha256"],
                                                  summary=p["summary"], changed_files=p["changed_files"])
        raise ValueError("unsupported local operation")


class Scheduler:
    def __init__(self, store, worktree_root):
        self.store = store
        self.root = worktree_root
        self.loop_task = None
        self.shutdown = threading.Event()
        self.running = {}
        self.concurrency = configured_limit("AGENTMESH_MAX_WORKERS", 4, minimum=1, maximum=32)

    @property
    def active(self):
        return self.loop_task is not None and not self.loop_task.done()

    def start(self):
        if self.active:
            return
        self.shutdown.clear()
        self.loop_task = asyncio.create_task(self._loop())
        log.info("Scheduler started")
        log_event("scheduler.started")

    async def stop(self):
        if not self.active:
            return
        self.shutdown.set()
        await self.loop_task
        if self.running:
            _, pending = await asyncio.wait(list(self.running.values()), timeout=20)
            if pending:
                log.warning("Some executions are still stopping; their leases will expire")
        log.info("Scheduler stopped")
        log_event("scheduler.stopped")

    def _execute(self, item):
        client = LocalClient(self.store)
        try:
            manager = Worktrees(item["root"], self.root)
            result = run_one(client, item["project_id"], item["worker_id"], item["provider"],
                             manager, task_id=item["id"], shutdown=self.shutdown)
            if result is None:
                self.store.dispatch_failed(item["id"], item["worker_id"], "Task is no longer eligible")
            elif result.get("status") == "FAILED" and not self.shutdown.is_set():
                self._automatic_handoff(item, result)
            return result
        except Exception as exc:
            reason = str(exc) if isinstance(exc, ProviderError) else type(exc).__name__
            log.warning("Task %s worker %s failed: %s", item["id"], item["worker_id"], reason)
            self.store.dispatch_failed(item["id"], item["worker_id"], reason, client.claimed_version)

    def _automatic_handoff(self, item, result):
        configured = os.environ.get("AGENTMESH_AUTO_HANDOFF_PROVIDERS", "")
        allowed = {provider.strip() for provider in configured.split(",")} - {"", "simulated", "manual", "generic"}
        if not allowed or result.get("provider_error") not in {"quota_or_rate_limit", "unavailable", "timeout"}:
            return
        continuation = self.store.execution_details(item["id"]).get("continuation")
        task = self.store.get_task(item["id"])
        if not continuation or not continuation.get("snapshot") or continuation["attempt_version"] != task["version"]:
            return
        required = set(task["capabilities"])
        for worker in self.store.list_workers(item["project_id"]):
            provider = worker["provider"]
            if (provider == item["provider"] or provider not in allowed or provider not in PROVIDERS
                or worker["status"] != "idle" or not required <= set(worker["capabilities"])):
                continue
            info = PROVIDERS[provider].info()
            if not info.executable or (info.authenticated is not True and provider != "ollama"):
                continue
            try:
                self.store.handoff(item["id"], worker["id"], continuation["attempt_version"])
                return
            except ValueError:
                continue

    async def _loop(self):
        while not self.shutdown.is_set():
            try:
                for key, future in list(self.running.items()):
                    if future.done():
                        try:
                            future.result()
                        except Exception as exc:
                            log.error("Execution cleanup failed for %s: %s", key, type(exc).__name__)
                        finally:
                            del self.running[key]
                self.store.recover_expired()
                candidates = self.store.dispatch_candidates()
                if candidates and len(self.running) < self.concurrency and sample_resources(self.root)["warnings"]:
                    candidates = []
                for item in candidates:
                    if len(self.running) >= self.concurrency:
                        break
                    if item["id"] not in self.running:
                        self.running[item["id"]] = asyncio.create_task(asyncio.to_thread(self._execute, item))
            except Exception as exc:
                log.error("Scheduler iteration failed: %s", type(exc).__name__)
            await asyncio.sleep(0.5)
