"""Read-only inventory for a registered Git project."""
from collections import Counter
from pathlib import Path

from .context import safe_relative_path
from .integration import git_bytes
from .worktrees import WorktreeError, git

LANGUAGES = {
    ".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".cs": "C#", ".go": "Go", ".rs": "Rust", ".java": "Java", ".html": "HTML", ".css": "CSS",
}
MANIFESTS = {
    "pyproject.toml", "package.json", "Cargo.toml", "go.mod", "requirements.txt",
    "Gemfile", "pom.xml", "vite.config.js", "vite.config.ts", "next.config.js",
}


def inspect_project(root):
    repo = Path(root).resolve()
    if Path(git(repo, "rev-parse", "--show-toplevel")).resolve() != repo:
        raise WorktreeError("Project path must be the Git repository root.")
    paths = git_bytes(repo, "ls-files", "-z").decode("utf-8", "replace").split("\0")
    files = [name for name in paths if safe_relative_path(name)]
    languages = Counter(LANGUAGES[Path(name).suffix.lower()] for name in files
                        if Path(name).suffix.lower() in LANGUAGES)
    status = git(repo, "status", "--porcelain=v1", "--untracked-files=normal")
    return {
        "branch": git(repo, "branch", "--show-current"), "head": git(repo, "rev-parse", "HEAD"),
        "dirty": bool(status), "languages": dict(languages.most_common()),
        "manifests": sorted(set(files) & MANIFESTS), "tracked_files": len(files),
        "instructions": "AGENTS.md" if "AGENTS.md" in files else None,
    }
