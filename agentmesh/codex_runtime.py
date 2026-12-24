"""Codex executable resolution, redacted diagnostics and stream validation.

Adapted from the AgentMesh `working_mesh` branch (Apache-2.0) for the local
V4 coordinator. Uses only local probes; never submits a prompt.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def redact(value, prompt: str = "") -> str:
    text = str(value)
    if prompt:
        text = text.replace(prompt, "[prompt omitted]")
        for line in prompt.splitlines():
            if len(line.strip()) > 20:
                text = text.replace(line, "[prompt omitted]")
    for key, secret in os.environ.items():
        if len(secret) >= 8 and (key.upper().startswith("AGENTMESH_") or
                                 re.search(r"TOKEN|SECRET|PASSWORD|API_KEY|AUTH", key, re.I)):
            text = text.replace(secret, "[redacted]")
    text = re.sub(r"\b(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|AIza[A-Za-z0-9_-]+)", "[redacted]", text)
    text = re.sub(r"(?i)\bBearer\s+\S+", "Bearer [redacted]", text)
    text = re.sub(r"(?i)([\"']?(?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret|key)[\"']?\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;}]+)", r"\1[redacted]", text)
    text = re.sub(r"(https?://)([^/\s@]+@)", r"\1[redacted]@", text)
    text = re.sub(r"(https?://[^\s?#]+)[?#][^\s]*", r"\1?[redacted]", text)
    for home in {str(Path.home()), os.environ.get("USERPROFILE", ""), os.environ.get("HOME", "")}:
        if home:
            text = text.replace(home, "%USERPROFILE%")
            text = text.replace(home.replace("\\", "/"), "%USERPROFILE%")
            text = text.replace(home.replace("\\", "\\\\"), "%USERPROFILE%")
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", text)[-2400:]


def resolve_codex() -> list[str] | None:
    """Resolve Codex without a command shell.

    Respects PATH order. On Windows the npm `.cmd`/`.ps1` shim can hide a
    native `codex.exe`; prefer the bundled native binary, then a Node entry,
    and never run the shim through cmd.exe.
    """
    override = os.getenv("AGENTMESH_CODEX_EXECUTABLE")
    if override:
        path = Path(override)
        if path.is_absolute() and path.is_file() and (os.name != "nt" or path.suffix.lower() == ".exe"):
            return [str(path)]
        return None
    if os.name != "nt":
        executable = shutil.which("codex")
        return [executable] if executable else None
    executable = shutil.which("codex")
    path = Path(executable) if executable else None
    if path is not None and path.suffix.lower() == ".exe":
        return [str(path)]
    if path is None or path.suffix.lower() not in {".cmd", ".ps1"}:
        fallback = executable or shutil.which("codex.exe") or shutil.which("codex.cmd") or shutil.which("codex.ps1")
        if not fallback:
            return None
        path = Path(fallback)
        if path.suffix.lower() == ".exe":
            return [str(path)]
        if path.suffix.lower() not in {".cmd", ".ps1"}:
            return None
    entry = path.parent / "node_modules" / "@openai" / "codex" / "bin" / "codex.js"
    arch = "arm64" if platform.machine().lower() in {"arm64", "aarch64"} else "x64"
    package = f"codex-win32-{arch}"
    roots = [entry.parents[2] / package / "vendor",
             entry.parents[1] / "node_modules" / "@openai" / package / "vendor",
             entry.parents[1] / "vendor"]
    for root in roots:
        for pattern in ("*/codex/codex.exe", "*/bin/codex.exe"):
            binary = next(iter(root.glob(pattern)), None)
            if binary is not None and binary.is_file():
                return [str(binary)]
    node = shutil.which("node.exe")
    if node and entry.is_file():
        return [node, str(entry)]
    return None


def capabilities(prefix: list[str], timeout: int = 8) -> dict:
    """Read local `codex exec --help` only. No prompt or provider session."""
    default = {"no_subagents": False, "supported": False}
    try:
        proc = subprocess.run([*prefix, "exec", "--help"], stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return default
    if proc.returncode:
        return default
    output = (proc.stdout or "") + "\n" + (proc.stderr or "")
    if not all(flag in output for flag in ("--json", "--sandbox", "--ephemeral")):
        return default
    return {"no_subagents": "--no-subagents" in output, "supported": True}


def analyse_stream(stdout: str) -> dict:
    """Parse Codex JSONL events; an intermediate error is cleared by a completed turn."""
    state = {"summary": "", "usage": None, "failure": "", "completed": False, "terminal_failure": False}
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        item = event.get("item") if isinstance(event.get("item"), dict) else {}
        if kind == "item.completed" and item.get("type") == "agent_message":
            text = item.get("text", "")
            if isinstance(text, str):
                state["summary"] = text
            else:
                state["failure"] = "Codex returned a non-text final agent message."
                state["terminal_failure"] = True
        elif kind == "turn.completed":
            if isinstance(event.get("usage"), dict):
                state["usage"] = event["usage"]
            state["completed"] = True
            if not state["terminal_failure"]:
                state["failure"] = ""
        elif kind in {"error", "turn.failed"}:
            error = event.get("error") or event.get("message") or "Unspecified Codex error."
            state["failure"] = redact(error.get("message", error) if isinstance(error, dict) else error)
            if kind == "turn.failed":
                state["terminal_failure"] = True
    return state


def write_diagnostic(record: dict) -> Path | None:
    """Write a bounded, redacted diagnostic under .agentmesh/diagnostics (never follows links)."""
    try:
        private = Path.cwd() / ".agentmesh"
        if private.exists() and private.resolve() != private.absolute():
            raise OSError("Private runtime directory is linked")
        folder = private / "diagnostics"
        folder.mkdir(parents=True, exist_ok=True)
        if folder.resolve() != folder.absolute():
            raise OSError("Diagnostic directory is linked")
        location = folder / f"codex-{uuid4().hex}.json"
        entry = {"timestamp": datetime.now(timezone.utc).isoformat(), "provider": "codex", **record}
        descriptor = os.open(location, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(entry, stream, indent=2)
        return location
    except OSError:
        return None
