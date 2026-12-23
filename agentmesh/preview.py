"""Local project previews and project verification."""
from __future__ import annotations

import functools
import http.server
import json
import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
import webbrowser
from collections import deque
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .security import child_environment, contains_potential_secret


def public_preview_path(root, path):
    if not path.is_relative_to(root):
        return False
    relative = path.relative_to(root)
    if any(part.startswith(".") for part in relative.parts) or contains_potential_secret(relative.as_posix()):
        return False
    return all(not candidate.is_symlink() for candidate in (path, *path.parents) if candidate.is_relative_to(root))


def package_info(root):
    path = root / "package.json"
    if not path.is_file():
        return {}, None
    data = json.loads(path.read_text(encoding="utf-8"))
    manager = ("pnpm" if (root / "pnpm-lock.yaml").exists() else
               "yarn" if (root / "yarn.lock").exists() else
               "bun" if (root / "bun.lock").exists() or (root / "bun.lockb").exists() else "npm")
    return data, manager


def command_for(manager):
    executable = shutil.which(manager)
    if not executable:
        raise ValueError(f"{manager} is not available on PATH")
    return executable


def http_check(url):
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            return {"status": "passed" if 200 <= response.status < 400 else "failed", "http_status": response.status}
    except OSError as exc:
        return {"status": "failed", "message": str(exc)}


class Previews:
    def __init__(self, store):
        self.store = store
        self.lock = threading.RLock()
        self.running = {}

    def status(self, project_id):
        with self.lock:
            item = self.running.get(project_id)
            if item and item.get("process") and item["process"].poll() is not None:
                self.stop(project_id)
                item = None
            if item:
                return {"state": "running", "url": item["url"], "pid": item.get("pid"), "kind": item["kind"]}
            saved = self.store.project_run(project_id, "preview")
            return {"state": "stopped", "url": None, "pid": None, "kind": (saved or {}).get("kind")}

    def start(self, project_id, root):
        with self.lock:
            if self.status(project_id)["state"] == "running":
                return self.status(project_id)
            root = Path(root).resolve()
            package, manager = package_info(root)
            scripts = package.get("scripts", {})
            deps = {**package.get("dependencies", {}), **package.get("devDependencies", {})}
            vite = "vite" in deps or any("vite" in str(s) for s in scripts.values())
            logs = deque(maxlen=300)
            if vite:
                if not (root / "node_modules").is_dir():
                    raise ValueError("Vite dependencies are missing. Install the project's dependencies first.")
                script = "dev" if "dev" in scripts else "preview" if "preview" in scripts else None
                if not script:
                    raise ValueError("Vite project has no dev or preview script.")
                executable = command_for(manager)
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", 0))
                    port = sock.getsockname()[1]
                args = [executable, "run", script]
                if manager == "npm":
                    args.append("--")
                args += ["--host", "127.0.0.1", "--port", str(port), "--strictPort"]
                process = subprocess.Popen(args, cwd=root, env=child_environment(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                           text=True, encoding="utf-8", errors="replace")
                def collect():
                    for line in process.stdout:
                        logs.append(line.rstrip())
                threading.Thread(target=collect, daemon=True).start()
                url = f"http://127.0.0.1:{port}/"
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline and process.poll() is None:
                    if http_check(url)["status"] == "passed":
                        break
                    time.sleep(.25)
                else:
                    if process.poll() is None:
                        process.terminate()
                    self.store.save_project_run(project_id, "preview", {"state": "failed", "logs": list(logs)})
                    raise ValueError("Preview failed to start: " + "\n".join(logs)[-2000:])
                item = {"process": process, "pid": process.pid, "url": url, "kind": "vite", "logs": logs}
            else:
                if not public_preview_path(root, root / "index.html") or not (root / "index.html").is_file():
                    raise ValueError("No index.html entry point or Vite project found.")
                class Handler(http.server.SimpleHTTPRequestHandler):
                    def send_head(self):
                        target = Path(self.translate_path(self.path))
                        if public_preview_path(root, target):
                            if not target.is_dir():
                                return super().send_head()
                            index = next(
                                (target / name for name in ("index.html", "index.htm") if (target / name).is_file()),
                                None,
                            )
                            if index is not None and public_preview_path(root, index):
                                return super().send_head()
                        self.send_error(404)
                        return None

                    def log_message(self, fmt, *args):
                        logs.append(fmt % args)
                server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(root)))
                threading.Thread(target=server.serve_forever, daemon=True).start()
                item = {"server": server, "pid": os.getpid(), "url": f"http://127.0.0.1:{server.server_port}/",
                        "kind": "static", "logs": logs}
            self.running[project_id] = item
            self.store.save_project_run(project_id, "preview", self.status(project_id))
            return self.status(project_id)

    def stop(self, project_id):
        with self.lock:
            item = self.running.pop(project_id, None)
            if item:
                if "server" in item:
                    item["server"].shutdown()
                    item["server"].server_close()
                if "process" in item and item["process"].poll() is None:
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/PID", str(item["process"].pid), "/T", "/F"],
                                       capture_output=True, timeout=10)
                    else:
                        item["process"].terminate()
                    try:
                        item["process"].wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        item["process"].kill()
                        item["process"].wait()
                self.store.save_project_run(project_id, "preview", {"state": "stopped", "kind": item["kind"], "logs": list(item["logs"])})
            return self.status(project_id)

    def logs(self, project_id):
        with self.lock:
            item = self.running.get(project_id)
            return list(item["logs"]) if item else (self.store.project_run(project_id, "preview") or {}).get("logs", [])

    def close(self):
        for project_id in list(self.running):
            self.stop(project_id)

    def open(self, project_id):
        status = self.status(project_id)
        if status["state"] != "running":
            raise ValueError("Start the preview first.")
        return {"opened": webbrowser.open(status["url"]), "url": status["url"]}

    def open_edge(self, project_id):
        status = self.status(project_id)
        if status["state"] != "running":
            raise ValueError("Start the preview first.")
        candidates = [shutil.which("msedge")]
        for variable in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
            if os.environ.get(variable):
                candidates.append(str(Path(os.environ[variable]) / "Microsoft" / "Edge" / "Application" / "msedge.exe"))
        executable = next((p for p in candidates if p and Path(p).is_file()), None)
        if not executable:
            raise ValueError("Microsoft Edge was not found. Use Open Preview to use your default browser.")
        subprocess.Popen([executable, status["url"]])
        return {"opened": True, "url": status["url"]}


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag in {"script", "img", "source"} and values.get("src"):
            self.paths.append(values["src"])
        if tag == "link" and values.get("href"):
            self.paths.append(values["href"])


def verify_project(root, previews, project_id):
    root = Path(root).resolve()
    results = {"build": {"status": "not_run"}, "tests": {"status": "not_run"},
               "http": {"status": "not_run"}, "browser": {"status": "not_run"}}
    def run(args):
        try:
            p = subprocess.run(args, cwd=root, env=child_environment(), capture_output=True, text=True, errors="replace", timeout=180)
            return {"status": "passed" if p.returncode == 0 else "failed", "output": (p.stdout + p.stderr)[-12000:]}
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"status": "failed", "output": str(exc)}
    try:
        package, manager = package_info(root)
        scripts = package.get("scripts", {})
        if package:
            for name, key in (("build", "build"), ("test", "tests")):
                if name in scripts:
                    if not (root / "node_modules").is_dir():
                        results[key] = {"status": "failed", "output": "Project dependencies are missing."}
                    else:
                        results[key] = run([command_for(manager), "run", name])
        elif (root / "pyproject.toml").exists() or (root / "pytest.ini").exists():
            import sys
            errors = []
            for directory, dirs, files in os.walk(root):
                dirs[:] = [d for d in dirs if d not in {".git", ".venv", "venv", "node_modules", "__pycache__", ".agentmesh"}]
                for name in files:
                    if name.endswith(".py"):
                        path = Path(directory) / name
                        try:
                            compile(path.read_bytes(), str(path), "exec")
                        except (SyntaxError, OSError) as exc:
                            errors.append(str(exc))
            results["build"] = {"status": "failed" if errors else "passed",
                                "output": "\n".join(errors) or "Python syntax checks passed."}
            config = (root / "pyproject.toml").read_text(encoding="utf-8") if (root / "pyproject.toml").exists() else ""
            if (root / "pytest.ini").exists() or "[tool.pytest" in config or (root / "tests").is_dir():
                results["tests"] = run([sys.executable, "-m", "pytest"])
        elif (root / "index.html").is_file():
            parser = Assets()
            parser.feed((root / "index.html").read_text(encoding="utf-8"))
            missing = []
            for asset in parser.paths:
                parsed = urlsplit(asset)
                if parsed.scheme or parsed.netloc or not parsed.path:
                    continue
                path = root / unquote(parsed.path.lstrip("/"))
                if not path.is_file():
                    missing.append(asset)
            results["build"] = {"status": "failed" if missing else "passed", "output": "Missing assets: " + ", ".join(missing) if missing else "Entry point and local assets exist."}
        try:
            preview = previews.start(project_id, root)
            results["http"] = http_check(preview["url"])
        except (ValueError, OSError) as exc:
            results["http"] = {"status": "failed", "message": str(exc)}
    except (ValueError, OSError) as exc:
        results["build"] = {"status": "failed", "output": str(exc)}
    if results["http"]["status"] == "passed":
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            results["browser"] = {"status": "not_run", "message": "Browser automation is unavailable. Open the preview to check it."}
        else:
            try:
                with sync_playwright() as playwright:
                    if not Path(playwright.chromium.executable_path).is_file():
                        results["browser"] = {"status": "not_run", "message": "Install Playwright Chromium to run browser checks."}
                        return results
                    browser = playwright.chromium.launch()
                    page = browser.new_page()
                    response = page.goto(previews.status(project_id)["url"], wait_until="load", timeout=15000)
                    browser.close()
                if response is None or not response.ok:
                    results["browser"] = {"status": "failed", "message": "Chromium did not receive a successful page response."}
                else:
                    results["browser"] = {"status": "passed", "message": "Preview loaded in Chromium."}
            except Exception as exc:
                results["browser"] = {"status": "failed", "message": str(exc)}
    return results
