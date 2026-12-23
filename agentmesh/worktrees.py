"""Isolated Git worktrees for task execution and integrity checked checkpoints."""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import uuid
from pathlib import Path

class WorktreeError(RuntimeError): pass

def git(repo: Path, *args: str) -> str:
    proc=subprocess.run(["git","-C",str(repo),*args],text=True,capture_output=True,timeout=30)
    if proc.returncode: raise WorktreeError(proc.stderr.strip() or f"git exited {proc.returncode}")
    return proc.stdout.strip()

class Worktrees:
    def __init__(self, repo: str | Path, root: str | Path):
        self.repo=Path(repo).resolve(); self.root=Path(root).resolve()
        if not (self.repo/".git").exists() and not git(self.repo,"rev-parse","--is-inside-work-tree")=="true":
            raise WorktreeError("repository path is not a Git working tree")
        if self.repo==self.root or self.repo in self.root.parents or self.root in self.repo.parents:
            raise WorktreeError("worktree storage must be outside the project repository")
        self.root.mkdir(parents=True,exist_ok=True)

    def create(self, task_id: str, version: int) -> dict:
        safe=re.sub(r"[^a-zA-Z0-9_-]","-",task_id)[:32]
        branch=f"agentmesh/{safe}-v{version}-{uuid.uuid4().hex[:8]}"
        path=(self.root/f"{safe}-v{version}-{uuid.uuid4().hex[:8]}").resolve()
        if self.root not in path.parents: raise WorktreeError("worktree path escaped configured root")
        git(self.repo,"worktree","add","-b",branch,str(path),"HEAD")
        return {"path":str(path),"branch":branch}

    def inspect(self, path: str | Path) -> dict:
        work=Path(path).resolve()
        if self.root not in work.parents: raise WorktreeError("worktree is outside the configured directory")
        if git(work,"rev-parse","--show-toplevel") != str(work): raise WorktreeError("invalid worktree")
        status=git(work,"status","--porcelain=v1","--untracked-files=all")
        changed=[line[3:] for line in status.splitlines() if len(line)>=4]
        if any(Path(name).is_absolute() or ".." in Path(name).parts for name in changed): raise WorktreeError("unsafe changed path")
        patch=git(work,"diff","--binary","HEAD","--")
        untracked=[]
        for name in changed:
            target=(work/name).resolve()
            if work not in target.parents and target!=work: raise WorktreeError("changed path resolves outside worktree")
            if target.is_symlink(): raise WorktreeError("symlink changes need manual review")
            if target.is_file() and name not in patch:
                # Include untracked files in a recoverable unified artifact.
                if target.stat().st_size > 2_000_000: raise WorktreeError("untracked file exceeds checkpoint limit")
                untracked.append((name,target.read_bytes()))
        blob=patch.encode()+b"".join(b"\0"+name.encode()+b"\0"+content for name,content in untracked)
        return {"branch":git(work,"branch","--show-current"),"commit":git(work,"rev-parse","HEAD"),"files":changed,"patch":patch,"untracked":[{"path":n,"content":b.decode("utf-8","replace")} for n,b in untracked],"sha256":hashlib.sha256(blob).hexdigest()}

    def cleanup(self, path: str | Path, *, delete_branch=False):
        work=Path(path).resolve()
        if self.root not in work.parents: raise WorktreeError("refusing cleanup outside worktree directory")
        if git(work,"status","--porcelain"):
            raise WorktreeError("worktree has uncommitted changes; preserve it for recovery")
        branch=git(work,"branch","--show-current")
        git(self.repo,"worktree","remove",str(work))
        if delete_branch: git(self.repo,"branch","-d",branch)

