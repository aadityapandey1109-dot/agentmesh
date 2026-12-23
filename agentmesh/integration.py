"""Apply reviewed Git snapshots to their original project working tree."""
from __future__ import annotations

import re
import subprocess
import threading
from pathlib import Path

from .security import child_environment
from .worktrees import WorktreeError, Worktrees, git


def git_bytes(repo, *args, data=None):
    result = subprocess.run(["git", "-C", str(repo), *args], input=data, env=child_environment(),
                            capture_output=True, timeout=60)
    if result.returncode:
        raise WorktreeError(result.stderr.decode("utf-8", "replace").strip() or "Git operation failed")
    return result.stdout


class Integrations:
    def __init__(self, store):
        self.store = store
        self.lock = threading.RLock()

    def describe(self, checkpoint_id):
        cp = self.store.get_checkpoint(checkpoint_id)
        if not cp:
            raise KeyError("checkpoint not found")
        project = self.store.get_project(cp["project_id"])
        root = Path(project["root"]).resolve()
        commit = cp["commit_hash"] or ""
        if not re.fullmatch(r"[0-9a-fA-F]{40,64}", commit):
            raise WorktreeError("checkpoint has no valid Git commit")
        if Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
            raise WorktreeError("registered project must be the repository root")
        git(root, "cat-file", "-e", commit + "^{commit}")
        branch = cp["branch"] or ""
        if not branch or git(root, "rev-parse", "--verify", "refs/heads/" + branch) != commit:
            raise WorktreeError("checkpoint branch no longer points to its recorded commit")
        import json
        try:
            artifact = json.loads(cp["artifact"])
        except ValueError:
            artifact = {}
        base = artifact.get("base_commit") if isinstance(artifact, dict) else None
        base = base or git(root, "rev-parse", commit + "^")
        if not re.fullmatch(r"[0-9a-fA-F]{40,64}", base):
            raise WorktreeError("invalid checkpoint base")
        git(root, "merge-base", "--is-ancestor", base, commit)
        fields = git_bytes(root, "diff", "--name-status", "-z", "-M", base, commit, "--").decode("utf-8", "replace").split("\0")
        files = []
        i = 0
        while i < len(fields) and fields[i]:
            status, name = fields[i:i+2]
            i += 2
            entry = {"status": status, "path": name}
            if status.startswith(("R", "C")):
                entry.update(old_path=name, path=fields[i])
                i += 1
            files.append(entry)
        worktree = None
        current = None
        for line in git(root, "worktree", "list", "--porcelain").splitlines():
            if line.startswith("worktree "):
                current = line[9:]
            elif line == "branch refs/heads/" + branch:
                worktree = current
        return cp, root, {"source_commit": commit, "source_branch": branch, "source_worktree": worktree,
                          "base_commit": base, "files": files}

    def get(self, checkpoint_id):
        with self.lock:
            record = self.store.integration_record(checkpoint_id)
            if record:
                cp = self.store.get_checkpoint(checkpoint_id)
                if record["state"] == "pending_review" and cp["review_status"] in {"approved", "rejected"}:
                    self.store.save_integration(checkpoint_id, cp["project_id"], cp["review_status"], record)
                    return self.store.integration_record(checkpoint_id)
                return record
            cp, root, details = self.describe(checkpoint_id)
            details.update(target_branch=git(root, "branch", "--show-current"), project_root=str(root))
            state = {"approved": "approved", "rejected": "rejected"}.get(cp["review_status"], "pending_review")
            self.store.save_integration(checkpoint_id, cp["project_id"], state, details)
            return self.store.integration_record(checkpoint_id)

    def review(self, checkpoint_id, decision):
        with self.lock:
            record = self.get(checkpoint_id)
            if record["state"] != "pending_review":
                raise WorktreeError("integration has already been reviewed")
            if decision == "approve" and not record["files"]:
                raise WorktreeError("Checkpoint contains no file changes.")
            cp = self.store.get_checkpoint(checkpoint_id)
            if cp["review_status"] == "pending":
                task = self.store.get_task(cp["task_id"])
                latest = self.store.latest_checkpoint(cp["task_id"])
                if task["status"] == "VALIDATING" and latest["id"] == checkpoint_id:
                    self.store.review(cp["task_id"], decision, checkpoint_id=checkpoint_id)
                else:
                    self.store.review_checkpoint(checkpoint_id, decision)
            state = "approved" if decision == "approve" else "rejected"
            self.store.save_integration(checkpoint_id, cp["project_id"], state, record)
            return self.store.integration_record(checkpoint_id)

    def apply(self, checkpoint_id):
        with self.lock:
            record = self.get(checkpoint_id)
            if record["state"] == "applied":
                return record
            if record["state"] not in {"approved", "conflict"}:
                raise WorktreeError("approve changes before applying")
            cp, root, details = self.describe(checkpoint_id)
            if cp["review_status"] != "approved":
                raise WorktreeError("checkpoint is not approved")
            def save(state, **extra):
                self.store.save_integration(checkpoint_id, cp["project_id"], state, {**record, **extra})
                return self.store.integration_record(checkpoint_id)
            if record["project_root"] != str(root) or any(
                record[key] != details[key] for key in ("source_commit", "base_commit", "source_branch")
            ):
                return save("conflict", message="Checkpoint or project no longer matches the reviewed change.")
            if not record["target_branch"] or git(root, "branch", "--show-current") != record["target_branch"]:
                return save("conflict", message="Target branch changed or is detached.")
            status = git(root, "status", "--porcelain=v1", "--untracked-files=all")
            if status:
                return save("conflict", message="Target has uncommitted changes. Preserve them before applying.", working_tree=status)
            patch = git_bytes(root, "diff", "--binary", "--full-index", details["base_commit"], details["source_commit"], "--")
            if not patch:
                return save("failed", message="Checkpoint has no file changes.")
            try:
                git_bytes(root, "apply", "--check", "--binary", "-", data=patch)
            except WorktreeError as exc:
                return save("conflict", message=str(exc))
            target_head = git(root, "rev-parse", "HEAD")
            save("applying", message="Applying reviewed changes.", target_head=target_head)
            try:
                git_bytes(root, "apply", "--binary", "-", data=patch)
            except WorktreeError as exc:
                return save("failed", message=str(exc), target_head=target_head)
            return save("applied", message="Changes applied to the project working tree.",
                        working_tree=git(root, "status", "--porcelain=v1", "--untracked-files=all"),
                        target_head=target_head)

    def rollback_worktree(self, checkpoint_id, worktree_root):
        with self.lock:
            record = self.store.integration_record(checkpoint_id)
            if not record:
                raise KeyError("integration not found")
            if record["state"] not in {"applied", "failed"} or not record.get("target_head"):
                raise WorktreeError("No pre-application commit recorded for this integration.")
            if record.get("rollback_worktree"):
                return record["rollback_worktree"]
            checkpoint = self.store.get_checkpoint(checkpoint_id)
            project = self.store.get_project(checkpoint["project_id"])
            root = Path(project["root"]).resolve()
            if str(root) != record["project_root"]:
                raise WorktreeError("Project no longer matches the recorded integration.")
            restored = Worktrees(root, worktree_root).restore_to_separate_worktree(record["target_head"])
            self.store.save_integration(
                checkpoint_id, checkpoint["project_id"], record["state"],
                {**record, "rollback_worktree": restored},
            )
            return restored

    def diff(self, checkpoint_id):
        _, root, details = self.describe(checkpoint_id)
        return {"diff": git_bytes(root, "diff", "--binary", "--full-index", "-M",
                                  details["base_commit"], details["source_commit"], "--").decode("utf-8", "replace")}

    def recover(self):
        with self.lock, self.store.db() as db:
            rows = db.execute("SELECT checkpoint_id,project_id,details FROM integrations WHERE state='applying'").fetchall()
        import json
        for row in rows:
            self.store.save_integration(row["checkpoint_id"], row["project_id"], "failed",
                {**json.loads(row["details"]), "message": "Application stopped during integration. Inspect the target working tree before retrying."})
