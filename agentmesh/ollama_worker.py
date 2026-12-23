"""Local Ollama transport with a bounded file-edit response contract."""
import http.client
import json
import os
from tempfile import NamedTemporaryFile
from pathlib import Path

from .context import safe_relative_path
from .security import contains_potential_secret

MAX_RESPONSE = 128_000
MAX_EDITS = 12
FORMAT = {
    "type": "object",
    "required": ["files"],
    "properties": {
        "files": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["path", "content"],
                "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            },
        },
    },
}


def request(method, endpoint, data=None, timeout=5):
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        connection.request(method, endpoint, body=None if data is None else json.dumps(data),
                           headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Local Ollama returned HTTP {response.status}")
        payload = response.read(MAX_RESPONSE + 1)
        if len(payload) > MAX_RESPONSE:
            raise ValueError("Local Ollama response exceeds the size limit")
        return json.loads(payload)
    finally:
        connection.close()


def installed_models():
    return {
        entry["name"] for entry in request("GET", "/api/tags")["models"]
        if not entry.get("remote_host") and not entry.get("remote_model")
        and not entry["name"].lower().endswith(("-cloud", ":cloud"))
    }


def apply_edits(workspace, body, cancelled):
    document = json.loads(body)
    edits = document.get("files") if isinstance(document, dict) else None
    if not isinstance(edits, list) or not 1 <= len(edits) <= MAX_EDITS:
        raise ValueError("Ollama must return at least one bounded file edit")
    prepared = {}
    names = set()
    for entry in edits:
        name = entry.get("path") if isinstance(entry, dict) else None
        content = entry.get("content") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not safe_relative_path(name) or not isinstance(content, str):
            raise ValueError("Ollama returned an invalid file edit")
        parts = name.split("/")
        normalized = tuple(part.casefold() for part in parts)
        if any(normalized[:len(other)] == other or other[:len(normalized)] == normalized for other in names):
            raise ValueError("Ollama returned overlapping file edits")
        names.add(normalized)
        if len(content.encode("utf-8")) > 50_000 or contains_potential_secret(content):
            raise ValueError("Ollama returned a file exceeding the size or credential policy")
        target = workspace.joinpath(*parts)
        for candidate in (target, *target.parents):
            if candidate == workspace:
                break
            if candidate.is_symlink() or candidate.exists() and not (
                candidate.is_file() if candidate == target else candidate.is_dir()
            ):
                raise ValueError("Ollama returned an unsupported filesystem edit")
        prepared[target] = content

    if cancelled is not None and cancelled.is_set():
        raise ValueError("cancelled after lease loss")
    for target, content in prepared.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as scratch:
            scratch.write(content)
        try:
            if target.exists():
                os.chmod(scratch.name, target.stat().st_mode & 0o777)
            os.replace(scratch.name, target)
        finally:
            Path(scratch.name).unlink(missing_ok=True)
    return [path.relative_to(workspace).as_posix() for path in prepared]
