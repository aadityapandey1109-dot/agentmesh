"""Explicit local Git commits and ordinary, non-forced delivery."""
from __future__ import annotations

import re
from pathlib import Path

from .integration import git_bytes
from .worktrees import WorktreeError, git


class Delivery:
    def __init__(self):
        import threading
        self.lock = threading.RLock()

    def status(self, root, remote="origin", refresh=False):
        root = Path(root).resolve()
        if not re.fullmatch(r"[A-Za-z0-9._-]+", remote) or remote.startswith("-"):
            raise ValueError("Invalid remote name.")
        branch = git(root, "branch", "--show-current")
        if not branch:
            raise WorktreeError("Project is on a detached HEAD.")
        remotes = git(root, "remote").splitlines()
        status = {"branch": branch, "remotes": remotes, "remote": remote,
                  "working_tree": git(root, "status", "--short", "--untracked-files=all"),
                  "staged_diff": git(root, "diff", "--cached", "--stat"),
                  "working_diff": git(root, "diff", "--stat"),
                  "recent_commits": git(root, "log", "-5", "--oneline").splitlines(),
                  "remote_checked": False, "ahead": None, "behind": None}
        if remote in remotes:
            from urllib.parse import urlsplit
            url = git(root, "remote", "get-url", remote)
            parsed = urlsplit(url)
            if parsed.scheme and parsed.netloc:
                status["remote_url"] = parsed.scheme + "://" + (parsed.hostname or "") + (":" + str(parsed.port) if parsed.port else "") + parsed.path
            else:
                status["remote_url"] = re.sub(r"^[^/@]+@", "", url)
        names = git(root, "diff", "--name-only", "-z").split("\0")
        names += git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0")
        status["selectable_files"] = list(dict.fromkeys(n for n in names if n))
        status["staged_patch"] = git(root, "diff", "--cached", "--")[:100000]
        status["working_patch"] = git(root, "diff", "--")[:100000]
        if refresh:
            if remote not in remotes:
                raise ValueError("Remote is not configured.")
            refs = git(root, "ls-remote", "--heads", remote, "refs/heads/" + branch)
            if refs:
                git(root, "fetch", "--no-tags", remote, "refs/heads/" + branch)
                counts = git(root, "rev-list", "--left-right", "--count", "HEAD...FETCH_HEAD").split()
                status.update(ahead=int(counts[0]), behind=int(counts[1]))
            else:
                status.update(remote_branch_missing=True)
            status["remote_checked"] = True
        return status

    def commit(self, root, paths, message, confirmed):
        if not confirmed or not message.strip() or not paths:
            raise ValueError("Confirm the commit and select files and a message.")
        with self.lock:
            root = Path(root).resolve()
            if git(root, "diff", "--cached", "--name-only"):
                raise WorktreeError("The index already contains staged changes. Review and commit them separately.")
            changed = set(git(root, "diff", "--name-only", "-z").split("\0"))
            changed.update(git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0"))
            if any(not p or p not in changed or Path(p).is_absolute() or ".." in Path(p).parts for p in paths):
                raise ValueError("Select individual changed files from the project.")
            git(root, "add", "-A", "--", *paths)
            git(root, "commit", "-m", message.strip())
            return {"commit": git(root, "rev-parse", "HEAD"), "status": self.status(root)}

    def push(self, root, remote, branch, confirmed):
        if not confirmed:
            raise ValueError("Explicit confirmation is required to push.")
        with self.lock:
            status = self.status(root, remote, refresh=True)
            if branch != status["branch"]:
                raise WorktreeError("Selected branch must be the current local branch.")
            if status.get("behind", 0):
                raise WorktreeError("Remote has commits absent locally. Review and integrate them before pushing.")
            git(Path(root), "push", remote, "HEAD:refs/heads/" + branch)
            return self.status(root, remote, refresh=True)
