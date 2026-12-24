"""Isolated Git worktrees for task execution and integrity checked checkpoints."""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import uuid
from pathlib import Path
from .security import child_environment

class WorktreeError(RuntimeError): pass

def _safe_git_error(text: str) -> str:
    # Never echo credentials embedded in a remote URL back to logs or API responses.
    return re.sub(r"(https?://)[^/\s@]+@", r"\1[redacted]@", text)


def git(repo: Path, *args: str) -> str:
    # Disable repository hooks and allow long paths on Windows (ported from working_mesh).
    options = ("-c", "core.longpaths=true", "-c", "core.hooksPath=NUL") if os.name == "nt" else ("-c", "core.hooksPath=/dev/null")
    proc=subprocess.run(["git",*options,"-C",str(repo),*args],env=child_environment(),encoding="utf-8",
                        errors="replace",capture_output=True,timeout=30)
    if proc.returncode: raise WorktreeError(_safe_git_error(proc.stderr.strip()) or f"git exited {proc.returncode}")
    return proc.stdout.rstrip("\r\n")

class Worktrees:
    def __init__(self, repo: str | Path, root: str | Path):
        self.repo=Path(repo).resolve(); self.root=Path(root).resolve()
        if Path(git(self.repo, "rev-parse", "--show-toplevel")).resolve() != self.repo:
            raise WorktreeError("project path must be the Git repository root")
        if self.repo==self.root or self.repo in self.root.parents or self.root in self.repo.parents:
            raise WorktreeError("worktree storage must be outside the project repository")
        self.root.mkdir(parents=True,exist_ok=True)

    def create(self, task_id: str, version: int, *, continuation=None) -> dict:
        # Keep the directory component short for Windows MAX_PATH while the
        # full task identity stays in the Git branch name.
        safe=re.sub(r"[^a-zA-Z0-9_-]","-",task_id)[:16]
        ident=uuid.uuid4().hex[:8]
        branch=f"agentmesh/{safe}-v{version}-{ident}"
        path=(self.root/f"{safe}-v{version}-{ident}").resolve()
        if self.root not in path.parents: raise WorktreeError("worktree path escaped configured root")
        base=git(self.repo,"rev-parse","HEAD")
        start = base
        if continuation is not None:
            snapshot = continuation["snapshot"]
            start = snapshot["commit"]
            source_branch = snapshot["branch"]
            if (not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", start)
                or not re.fullmatch(r"agentmesh/[a-zA-Z0-9_-]+", source_branch)
                or snapshot["base"] != base
                or git(self.repo, "rev-parse", "--verify", "refs/heads/" + source_branch) != start):
                raise WorktreeError("handoff snapshot no longer matches the repository")
            git(self.repo, "merge-base", "--is-ancestor", base, start)
        git(self.repo,"worktree","add","-b",branch,str(path),start)
        return {"path":str(path),"branch":branch,"base_commit":base,"execution_start":start}

    def _changed_paths(self, work):
        records=iter(git(work,"status","--porcelain=v1","-z","--untracked-files=all").split("\0"))
        paths=[]
        for record in records:
            if not record: continue
            paths.append(record[3:])
            if "R" in record[:2] or "C" in record[:2]:
                next(records,None)
        return paths

    def inspect(self, path: str | Path, base_commit: str | None=None) -> dict:
        work=Path(path).resolve()
        if self.root not in work.parents: raise WorktreeError("worktree is outside the configured directory")
        if Path(git(work,"rev-parse","--show-toplevel")).resolve() != work: raise WorktreeError("invalid worktree")
        changed=self._changed_paths(work)
        if base_commit:
            committed=git(work,"diff","--name-only","-z",base_commit,"HEAD","--").split("\0")
            changed=list(dict.fromkeys(changed+[name for name in committed if name]))
        if any(Path(name).is_absolute() or ".." in Path(name).parts for name in changed): raise WorktreeError("unsafe changed path")
        if len(changed)>500: raise WorktreeError("checkpoint contains too many changed files")
        patch=git(work,"diff","--binary",base_commit or "HEAD","--")
        if patch: patch += "\n"
        untracked=[]
        untracked_paths=set(git(work,"ls-files","--others","--exclude-standard","-z").split("\0"))
        for name in changed:
            target = work / name
            if any(path.is_symlink() for path in (target, *target.parents) if work in path.parents):
                raise WorktreeError("symlink changes need manual review")
            if target.is_file() and name in untracked_paths:
                # Include untracked files in a recoverable unified artifact.
                if target.stat().st_size > 2_000_000: raise WorktreeError("untracked file exceeds checkpoint limit")
                untracked.append((name,target.read_bytes()))
        if len(patch.encode())+sum(len(content) for _,content in untracked)>8_000_000: raise WorktreeError("checkpoint exceeds size limit")
        blob=patch.encode()+b"".join(b"\0"+name.encode()+b"\0"+content for name,content in untracked)
        return {"branch":git(work,"branch","--show-current"),"commit":git(work,"rev-parse","HEAD"),"files":changed,"patch":patch,"untracked":[{"path":n,"content":b.decode("utf-8","replace")} for n,b in untracked],"sha256":hashlib.sha256(blob).hexdigest()}

    def commit_checkpoint(self, path: str | Path, message: str="AgentMesh task checkpoint", base_commit: str | None=None) -> dict:
        work=Path(path).resolve(); inspection=self.inspect(work,base_commit)
        if not inspection["files"]: return {**inspection,"created_commit":False}
        pending=self._changed_paths(work)
        if not pending: return {**inspection,"created_commit":False}
        git(work,"--literal-pathspecs","add","-A","--",*pending)
        parent=git(work,"rev-parse","HEAD")
        tree=git(work,"write-tree")
        commit=subprocess.run(["git","-C",str(work),"-c","user.name=AgentMesh","-c","user.email=agentmesh@localhost","commit-tree",tree,"-p",parent,"-m",message],text=True,capture_output=True,timeout=30)
        if commit.returncode: raise WorktreeError(commit.stderr.strip() or "could not create checkpoint commit")
        new_commit=commit.stdout.strip(); branch=inspection["branch"]
        if not branch: raise WorktreeError("cannot checkpoint a detached worktree")
        git(work,"update-ref",f"refs/heads/{branch}",new_commit,parent)
        # Keep the original diff as the review artifact even though the worktree
        # is clean after committing. The new commit is the restorable snapshot.
        return {**inspection,"commit":new_commit,"created_commit":True}

    def preview_restore(self, commit_hash: str) -> dict:
        if not re.fullmatch(r"[0-9a-fA-F]{40,64}",commit_hash): raise WorktreeError("invalid commit identifier")
        if git(self.repo,"status","--porcelain=v1","--untracked-files=all"): raise WorktreeError("project repository has uncommitted changes; protect them before restoration")
        git(self.repo,"cat-file","-e",f"{commit_hash}^{{commit}}")
        summary=git(self.repo,"show","--stat","--oneline","--format=%H%n%s",commit_hash)
        changed=git(self.repo,"diff-tree","--no-commit-id","--name-only","-r",commit_hash).splitlines()
        return {"commit_hash":commit_hash,"summary":summary,"changed_files":changed,"project_clean":True}

    def inspect_commit(self, commit_hash: str, branch: str | None=None) -> dict:
        if not re.fullmatch(r"[0-9a-fA-F]{40,64}",commit_hash): raise WorktreeError("invalid commit identifier")
        git(self.repo,"cat-file","-e",f"{commit_hash}^{{commit}}")
        if branch:
            if not re.fullmatch(r"[A-Za-z0-9._/-]{1,200}",branch) or branch.startswith("-") or ".." in branch: raise WorktreeError("invalid branch name")
            resolved=git(self.repo,"rev-parse",f"refs/heads/{branch}")
            check=subprocess.run(["git","-C",str(self.repo),"merge-base","--is-ancestor",commit_hash,resolved],capture_output=True,timeout=30)
            if check.returncode:raise WorktreeError("commit is not contained in the selected branch")
        changed=git(self.repo,"diff-tree","--no-commit-id","--name-only","-r",commit_hash).splitlines()
        patch=subprocess.run(["git","-C",str(self.repo),"show","--format=","--binary",commit_hash],text=True,capture_output=True,timeout=30)
        if patch.returncode: raise WorktreeError(patch.stderr.strip() or "could not inspect commit")
        if len(patch.stdout.encode())>8_000_000: raise WorktreeError("checkpoint exceeds size limit")
        return {"commit_hash":commit_hash,"branch":branch or "detached","summary":git(self.repo,"show","-s","--format=%s",commit_hash),"changed_files":changed,"artifact":patch.stdout}

    def restore(self, commit_hash: str) -> dict:
        preview=self.preview_restore(commit_hash)
        return {**preview, **self.restore_to_separate_worktree(commit_hash)}

    def restore_to_separate_worktree(self, commit_hash: str) -> dict:
        """Check out a recovery snapshot without changing the project's files or index."""
        if not re.fullmatch(r"[0-9a-fA-F]{40,64}", commit_hash):
            raise WorktreeError("invalid commit identifier")
        git(self.repo, "cat-file", "-e", f"{commit_hash}^{{commit}}")
        ident=uuid.uuid4().hex[:12]; branch=f"agentmesh/restore/{ident}"; path=(self.root/f"restore-{ident}").resolve()
        if self.root not in path.parents: raise WorktreeError("restoration path escaped configured root")
        git(self.repo,"worktree","add","-b",branch,str(path),commit_hash)
        return {"commit_hash": commit_hash, "branch": branch, "worktree_path": str(path)}

    def cleanup(self, path: str | Path, *, delete_branch=False):
        work=Path(path).resolve()
        if self.root not in work.parents: raise WorktreeError("refusing cleanup outside worktree directory")
        if git(work,"status","--porcelain"):
            raise WorktreeError("worktree has uncommitted changes; preserve it for recovery")
        branch=git(work,"branch","--show-current")
        git(self.repo,"worktree","remove",str(work))
        if delete_branch: git(self.repo,"branch","-d",branch)

