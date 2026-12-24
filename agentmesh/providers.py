"""Official CLI adapters. This module never installs providers or handles their credentials."""
from __future__ import annotations

import json
import hashlib
import os
import re
import shutil
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from .security import child_environment
from . import codex_runtime

MAX_OUTPUT=2_000_000

@dataclass
class ProviderInfo:
    provider: str
    executable: str | None
    version: str | None
    authenticated: bool | None
    capabilities: list[str]
    model: str | None = None
    detail: str | None = None

@dataclass
class RunResult:
    provider: str
    returncode: int | None
    stdout: str
    stderr: str
    duration_seconds: float
    timed_out: bool
    usage: dict | None
    error: str | None

class ProviderError(RuntimeError): pass

def _capture(command: list[str], cwd: Path, timeout: int, env: dict[str,str] | None=None, cancel: threading.Event | None=None, input_text: str | None=None) -> tuple[int | None,str,str,bool,bool]:
    proc=subprocess.Popen(command,cwd=cwd,env=child_environment(env),stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=os.name!="nt")
    out=bytearray(); err=bytearray()
    def drain(pipe,buf):
        while True:
            data=pipe.read(8192)
            if not data: break
            if len(buf)<MAX_OUTPUT: buf.extend(data[:MAX_OUTPUT-len(buf)])
    threads=[threading.Thread(target=drain,args=(proc.stdout,out),daemon=True),threading.Thread(target=drain,args=(proc.stderr,err),daemon=True)]
    for t in threads:t.start()
    def write_input():
        try:
            proc.stdin.write(input_text.encode("utf-8"))
            proc.stdin.close()
        except (BrokenPipeError,OSError):
            pass
    writer=None
    if input_text is not None:
        writer=threading.Thread(target=write_input,daemon=True)
        writer.start()
    timed_out=False; cancelled=False; deadline=time.monotonic()+timeout
    while proc.poll() is None:
        if cancel and cancel.is_set(): cancelled=True; break
        if time.monotonic()>=deadline: timed_out=True; break
        time.sleep(.2)
    if timed_out or cancelled:
        stop_process_tree(proc)
    rc=proc.returncode
    if writer: writer.join(timeout=3)
    for t in threads:t.join(timeout=3)
    if proc.stdout: proc.stdout.close()
    if proc.stderr: proc.stderr.close()
    return rc,out.decode("utf-8","replace"),err.decode("utf-8","replace"),timed_out,cancelled


def stop_process_tree(proc):
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                           timeout=5, env=child_environment())
        except (OSError, subprocess.TimeoutExpired):
            pass
        if proc.poll() is None:
            proc.kill()
    else:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                break
            if sig == signal.SIGTERM:
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass
    proc.wait()

class Provider:
    name="provider"; candidates=(); capabilities=("coding",)
    stdin_prompt=False
    def locate(self):
        for candidate in self.candidates:
            found=shutil.which(candidate)
            if found:return found
        return None
    def auth_command(self, executable: str) -> list[str] | None: return None
    def info(self) -> ProviderInfo:
        executable=self.locate()
        if not executable:return ProviderInfo(self.name,None,None,False,list(self.capabilities))
        try:
            rc,out,_,_,_= _capture([executable,"--version"],Path.cwd(),5)
            version=(out.strip().splitlines() or [""])[0][:200] if rc==0 else None
        except (OSError,subprocess.SubprocessError):version=None
        auth=None; command=self.auth_command(executable)
        if command:
            try:auth=_capture(command,Path.cwd(),8)[0]==0
            except (OSError,subprocess.SubprocessError):auth=False
        return ProviderInfo(self.name,executable,version,auth,list(self.capabilities))
    def command(self, executable: str, task: str) -> list[str]: raise NotImplementedError
    def usage(self, stdout: str) -> dict | None: return None
    def run(self, task: str, workspace: str | Path, *, timeout=900, cancel: threading.Event | None=None) -> RunResult:
        work=Path(workspace).resolve()
        if not work.is_dir():raise ProviderError("workspace does not exist")
        executable=self.locate()
        if not executable:raise ProviderError(f"{self.name} CLI is unavailable")
        start=time.monotonic()
        try: rc,out,err,timed,cancelled=_capture(self.command(executable,task),work,timeout,cancel=cancel,input_text=task if self.stdin_prompt else None)
        except OSError as exc:return RunResult(self.name,None,"","",time.monotonic()-start,False,None,str(exc))
        error="cancelled after lease loss" if cancelled else ("timed out" if timed else (f"provider exited with status {rc}" if rc else None))
        return RunResult(self.name,rc,out,err,time.monotonic()-start,timed,self.usage(out),error)

class CodexProvider(Provider):
    name="codex"; candidates=("codex",); capabilities=("coding","shell","workspace-write")
    stdin_prompt=True
    def locate(self):
        # Ported from working_mesh: resolve a native executable or Node entry
        # instead of running the npm .cmd/.ps1 shim through a command shell.
        resolved=codex_runtime.resolve_codex()
        return resolved[0] if resolved else None
    def auth_command(self, executable):return [executable,"login","status"]
    def command(self, executable, task):return [executable,"exec","--json","--sandbox","workspace-write","--ephemeral","-"]
    def usage(self, stdout):
        return codex_runtime.analyse_stream(stdout)["usage"]
    def _prefix(self):
        # Respect an instance-level locate override used by tests or callers.
        if "locate" in self.__dict__:
            found=self.locate(); return [found] if found else None
        return codex_runtime.resolve_codex()
    def info(self):
        prefix=codex_runtime.resolve_codex()
        if not prefix:return ProviderInfo(self.name,None,None,False,list(self.capabilities))
        try:
            rc,out,_,_,_=_capture([*prefix,"--version"],Path.cwd(),5)
            version=(out.strip().splitlines() or [""])[0][:200] if rc==0 else None
        except (OSError,subprocess.SubprocessError):version=None
        try:auth=_capture([*prefix,"login","status"],Path.cwd(),8)[0]==0
        except (OSError,subprocess.SubprocessError):auth=False
        return ProviderInfo(self.name,prefix[0],version,auth,list(self.capabilities))
    def run(self, task, workspace, *, timeout=900, cancel: threading.Event | None=None):
        work=Path(workspace).resolve()
        if not work.is_dir():raise ProviderError("workspace does not exist")
        prefix=self._prefix()
        if not prefix:raise ProviderError("codex CLI is unavailable")
        try:support=codex_runtime.capabilities(prefix)
        except (OSError,subprocess.SubprocessError):support={"no_subagents":False,"supported":False}
        args=[*prefix,"exec","--json","--sandbox","workspace-write","--ephemeral",
              *(["--no-subagents"] if support["no_subagents"] else []),"-"]
        start=time.monotonic()
        try:rc,out,err,timed,cancelled=_capture(args,work,timeout,cancel=cancel,input_text=task)
        except OSError as exc:return RunResult(self.name,None,"","",time.monotonic()-start,False,None,str(exc))
        state=codex_runtime.analyse_stream(out)
        error=None
        if cancelled:
            error="cancelled after lease loss"
        elif timed:
            error="timed out"
        elif rc or state["failure"] or not state["completed"] or not state["summary"]:
            if state["failure"]:
                detail=state["failure"]
            elif not state["completed"] or not state["summary"]:
                detail="Codex did not complete a turn with a final agent message."
            else:
                detail=f"Codex exited with status {rc}."
            error=codex_runtime.redact(detail+("\n"+err if err else ""),task)
            codex_runtime.write_diagnostic({
                "stage":"execution","reason":error[:400],"exit_code":rc,
                "executable":codex_runtime.redact(prefix[0]),
                "arguments":[codex_runtime.redact(value) for value in args[len(prefix):]],
                "workspace":codex_runtime.redact(str(work)),
                "detail":codex_runtime.redact(state["failure"] or err or detail,task),
            })
        return RunResult(self.name,rc,out,err,time.monotonic()-start,timed,state["usage"],error)

class ClaudeCodeProvider(Provider):
    name="claude"; candidates=("claude",); capabilities=("coding","shell","workspace-write")
    def auth_command(self, executable):return [executable,"auth","status","--text"]
    def command(self, executable, task):return [executable,"-p","--output-format","stream-json","--verbose","--permission-mode","default","--permission-prompts","none","--no-session-persistence",task]
    def usage(self, stdout):
        usage=None
        for line in stdout.splitlines():
            try:event=json.loads(line)
            except ValueError:continue
            if event.get("type")=="result" and isinstance(event.get("usage"),dict):usage=event["usage"]
        return usage

class AntigravityProvider(Provider):
    name="antigravity"; candidates=("agy",); capabilities=("coding","workspace-write")
    def auth_command(self, executable):return [executable,"login","--status"]
    def command(self, executable, task):return [executable,"-p","--output-format","stream-json","--mode","accept-edits",task]


class GeminiProvider(Provider):
    name = "gemini"
    candidates = ("gemini",)
    capabilities = ("coding", "workspace-write")
    stdin_prompt = True

    def info(self):
        info = super().info()
        info.model = os.environ.get("AGENTMESH_GEMINI_MODEL") or None
        if not info.executable:
            info.detail = "Gemini CLI is not installed."
        elif info.version is None:
            info.detail = "Gemini CLI is installed but its version probe failed."
        else:
            info.detail = "Gemini CLI detected. Authentication and model availability require a live task."
        return info

    def command(self, executable, task):
        command = [executable, "--sandbox", "--approval-mode", "auto_edit",
                   "--output-format", "stream-json", "--prompt", "Follow the task from standard input."]
        model = os.environ.get("AGENTMESH_GEMINI_MODEL")
        if model and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}", model):
            raise ProviderError("Invalid AGENTMESH_GEMINI_MODEL name.")
        return command + ["--model", model] if model else command

    def _result_event(self, stdout):
        for line in reversed(stdout.splitlines()):
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict) and event.get("type") == "result":
                return event
        return {}

    def usage(self, stdout):
        stats = self._result_event(stdout).get("stats")
        return stats if isinstance(stats, dict) else None

    def run(self, task, workspace, *, timeout=900, cancel=None):
        result = super().run(task, workspace, timeout=timeout, cancel=cancel)
        if result.returncode == 0 and not result.error:
            event = self._result_event(result.stdout)
            if event.get("status") != "success":
                result.error = "Gemini did not report a successful result"
        return result


class GenericProvider(Provider):
    name = "generic"
    stdin_prompt = True

    def locate(self):
        configured = os.environ.get("AGENTMESH_GENERIC_EXECUTABLE")
        if not configured:
            return None
        executable = Path(configured)
        if not executable.is_absolute() or not executable.is_file():
            return None
        if os.name == "nt" and executable.suffix.lower() != ".exe":
            return None
        return str(executable.resolve()) if os.access(executable, os.X_OK) else None

    def command(self, executable, task):
        return [executable]

    def info(self):
        executable = self.locate()
        return ProviderInfo(self.name, executable, None, None, list(self.capabilities),
                            detail="Operator-configured executable" if executable else "Configure AGENTMESH_GENERIC_EXECUTABLE.")


class OllamaProvider(Provider):
    name = "ollama"
    capabilities = ("coding", "workspace-write")

    def info(self):
        from .ollama_worker import installed_models
        model = os.environ.get("AGENTMESH_OLLAMA_MODEL")
        if not model:
            return ProviderInfo(self.name, None, None, None, list(self.capabilities),
                                detail="Set AGENTMESH_OLLAMA_MODEL to an installed local model.")
        try:
            ready = model in installed_models()
        except (OSError, TypeError, KeyError, ValueError):
            ready = False
        return ProviderInfo(self.name, "local:ollama" if ready else None, None, None,
                            list(self.capabilities), model, None if ready else "Start Ollama and install the configured model.")

    def run(self, task, workspace, *, timeout=900, cancel=None):
        from .ollama_worker import FORMAT, apply_edits, request
        start = time.monotonic()
        model = os.environ.get("AGENTMESH_OLLAMA_MODEL")
        try:
            if not model:
                raise ValueError("Ollama model is not configured")
            if cancel is not None and cancel.is_set():
                raise ValueError("cancelled after lease loss")
            payload = request("POST", "/api/chat", {
                "model": model, "stream": False, "format": FORMAT, "options": {"temperature": 0},
                "messages": [
                    {"role": "system", "content": "Return JSON file replacements only. Use files with relative path and complete content. Do not output commands. If blocked, return an empty files list."},
                    {"role": "user", "content": task},
                ],
            }, timeout=min(timeout, 120))
            paths = apply_edits(Path(workspace).resolve(), payload["message"]["content"], cancel)
        except TimeoutError:
            return RunResult(self.name, None, "", "", time.monotonic() - start, True, None, "timed out")
        except (OSError, TypeError, KeyError, ValueError) as exc:
            return RunResult(self.name, 1, "", "", time.monotonic() - start, False, None,
                             str(exc) if type(exc) is ValueError else "Local Ollama request or edit failed")
        usage = {key: payload[key] for key in ("prompt_eval_count", "eval_count")
                 if type(payload.get(key)) is int and payload[key] >= 0}
        summary = f"Ollama proposed {len(paths)} file replacement(s)."
        return RunResult(self.name, 0, summary, "", time.monotonic() - start, False, usage or None, None)

class SimulatedProvider(Provider):
    """Deterministic local fixture for demos and end-to-end development."""
    name="simulated"; candidates=(); capabilities=("coding","simulation")
    def info(self): return ProviderInfo(self.name,"builtin:simulated","1",True,list(self.capabilities))
    def run(self, task, workspace, *, timeout=900, cancel=None):
        work=Path(workspace).resolve()
        start=time.monotonic()
        if not work.is_dir(): raise ProviderError("workspace does not exist")
        if cancel and cancel.is_set(): return RunResult(self.name,None,"","",time.monotonic()-start,False,None,"cancelled after lease loss")
        lines=task.splitlines()
        options={line.split(":",1)[0].strip().lower():line.split(":",1)[1].strip()
                 for line in lines if ":" in line and line.split(":",1)[0].strip().lower() in {"simulation","message"}}
        mode=options.get("simulation","report").lower()
        if mode not in {"report","echo","fail"}:
            return RunResult(self.name,1,"","",time.monotonic()-start,False,None,"unknown simulation mode")
        if mode=="fail":
            return RunResult(self.name,1,"","",time.monotonic()-start,False,{"mode":mode},"requested simulated failure")
        digest=hashlib.sha256(task.encode()).hexdigest()
        result={"mode":mode,"digest":digest}
        if mode=="echo": result["message"]=options.get("message","")[:1000]
        target=work/"agentmesh-simulation.md"
        if target.exists(): raise ProviderError("simulation fixture file already exists; preserving existing work")
        target.write_text("# AgentMesh simulated worker\n\nThis deterministic file demonstrates a completed worker assignment.\n\n" +
                          json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
        return RunResult(self.name,0,json.dumps(result,sort_keys=True),"",time.monotonic()-start,False,result,None)

PROVIDERS={p.name:p for p in (CodexProvider(),ClaudeCodeProvider(),AntigravityProvider(),GeminiProvider(),OllamaProvider(),GenericProvider(),SimulatedProvider())}

def provider_info() -> list[ProviderInfo]:return [adapter.info() for adapter in PROVIDERS.values()]
