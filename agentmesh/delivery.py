"""Explicit local Git commits and ordinary, non-forced delivery."""
from __future__ import annotations

import re
from pathlib import Path

from .github_delivery import is_github_remote, safe_text
from .security import contains_potential_secret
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
        status = {"branch": branch, "head": git(root, "rev-parse", "HEAD"),
                  "remotes": remotes, "remote": remote,
                  "working_tree": safe_text(git(root, "status", "--short", "--untracked-files=all")),
                  "staged_diff": safe_text(git(root, "diff", "--cached", "--stat")),
                  "working_diff": safe_text(git(root, "diff", "--stat")),
                  "recent_commits": [safe_text(item) for item in git(root, "log", "-5", "--oneline").splitlines()],
                  "remote_checked": False, "ahead": None, "behind": None, "github": False}
        if remote in remotes:
            from urllib.parse import urlsplit
            url = git(root, "remote", "get-url", remote)
            status["github"] = any(is_github_remote(value) for value in
                                   git(root, "remote", "get-url", "--push", "--all", remote).splitlines())
            parsed = urlsplit(url)
            if parsed.scheme and parsed.netloc:
                status["remote_url"] = safe_text(parsed.scheme + "://" + (parsed.hostname or "") + parsed.path)
            else:
                status["remote_url"] = re.sub(r"^[^/@]+@", "", url)
        names = git(root, "diff", "--name-only", "-z").split("\0")
        names += git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0")
        status["selectable_files"] = list(dict.fromkeys(n for n in names if n and not contains_potential_secret(n)))
        status["staged_patch"] = safe_text(git(root, "diff", "--cached", "--"))[:100000]
        status["working_patch"] = safe_text(git(root, "diff", "--"))[:100000]
        if refresh:
            if remote not in remotes:
                raise ValueError("Remote is not configured.")
            if status["github"]:
                raise ValueError("Use GitHub access and prepare a reviewed GitHub delivery plan.")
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
        if contains_potential_secret(message) or any(contains_potential_secret(p) for p in paths):
            raise ValueError("Selected files or message match the credential filter.")
        with self.lock:
            root = Path(root).resolve()
            if git(root, "diff", "--cached", "--name-only"):
                raise WorktreeError("The index already contains staged changes. Review and commit them separately.")
            changed = set(git(root, "diff", "--name-only", "-z").split("\0"))
            changed.update(git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0"))
            if any(not p or p not in changed or Path(p).is_absolute() or ".." in Path(p).parts for p in paths):
                raise ValueError("Select individual changed files from the project.")
            git(root, "--literal-pathspecs", "add", "-A", "--", *paths)
            if contains_potential_secret(git(root, "diff", "--cached", "--")):
                git(root, "--literal-pathspecs", "restore", "--staged", "--", *paths)
                raise ValueError("Staged changes match the credential filter. The working files were preserved.")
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

    def create_branch(self, root, name, confirmed):
        if not confirmed:
            raise ValueError("Confirm switching to a new local branch.")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,119}", name):
            raise ValueError("Choose a valid branch name.")
        with self.lock:
            git(root, "check-ref-format", "refs/heads/" + name)
            git(root, "switch", "-c", name)
            return {"branch": name, "commit": git(root, "rev-parse", "HEAD")}
