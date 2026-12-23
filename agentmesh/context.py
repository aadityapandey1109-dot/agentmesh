"""Collect bounded, inspectable context from tracked Git blobs at an execution commit."""
from pathlib import PurePosixPath
import json
import re

from .integration import git_bytes
from .security import contains_potential_secret

INSTRUCTIONS = ("AGENTS.md", "README.md")
MAX_FILE_BYTES = 8_192
MAX_CONTEXT_BYTES = 32_000


def safe_relative_path(name):
    if not name or "\\" in name or ":" in name or any(ord(ch) < 32 for ch in name):
        return False
    path = PurePosixPath(name)
    if path.is_absolute() or path.as_posix() != name or not path.parts:
        return False
    if any(part.startswith(".") or part.endswith((" ", ".")) or PurePosixPath(part).stem.upper() in
           {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}
           for part in path.parts):
        return False
    return not contains_potential_secret(name)


def execution_context(repo, commit, task):
    raw = git_bytes(repo, "ls-tree", "-r", "-l", "-z", commit)
    words = set(re.findall(r"[\w-]{3,}", " ".join(
        task[key] for key in ("title", "description", "acceptance")
    ).casefold()))
    candidates = []
    visible_paths = []
    for row in raw.split(b"\0"):
        if not row:
            continue
        metadata, encoded = row.split(b"\t", 1)
        mode, kind, oid, size = metadata.decode("ascii").split()
        name = encoded.decode("utf-8", "replace")
        if "\ufffd" in name or not safe_relative_path(name) or mode not in {"100644", "100755"} or kind != "blob":
            continue
        visible_paths.append(name)
        score = len(words.intersection(re.findall(r"[\w-]{3,}", name.casefold().replace("_", " "))))
        if (name in INSTRUCTIONS or score) and int(size) <= MAX_FILE_BYTES:
            candidates.append((name not in INSTRUCTIONS, -score, name, oid))

    context = {"schema_version": 1, "source_commit": commit, "paths": sorted(visible_paths)[:200], "files": []}
    for _, _, name, oid in sorted(candidates):
        if len(context["files"]) >= 8:
            break
        blob = git_bytes(repo, "cat-file", "blob", oid)
        if b"\0" in blob:
            continue
        try:
            content = blob.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if contains_potential_secret(content):
            continue
        document = {"path": name, "blob": oid, "text": content}
        context["files"].append(document)
        if len(json.dumps(context).encode("utf-8")) > MAX_CONTEXT_BYTES:
            context["files"].pop()
    while len(json.dumps(context).encode("utf-8")) > MAX_CONTEXT_BYTES and context["paths"]:
        context["paths"].pop()
    return context
