"""Official CLI adapters. This module never installs providers or handles their credentials."""
from __future__ import annotations

import json
import hashlib
import os
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from .security import child_environment

MAX_OUTPUT=2_000_000

@dataclass
class ProviderInfo:
    provider: str
    executable: str | None
    version: str | None
    authenticated: bool | None
    capabilities: list[str]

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
    proc=subprocess.Popen(command,cwd=cwd,env=child_environment(env),stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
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
        proc.terminate()
        try: proc.wait(timeout=3)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
    rc=proc.returncode
    if writer: writer.join(timeout=3)
    for t in threads:t.join(timeout=3)
    if proc.stdout: proc.stdout.close()
    if proc.stderr: proc.stderr.close()
    return rc,out.decode("utf-8","replace"),err.decode("utf-8","replace"),timed_out,cancelled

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
    def auth_command(self, executable):return [executable,"login","status"]
    def command(self, executable, task):return [executable,"exec","--json","--sandbox","workspace-write","--ephemeral","-"]
    def usage(self, stdout):
        usage=None
        for line in stdout.splitlines():
            try:event=json.loads(line)
            except ValueError:continue
            if event.get("type")=="turn.completed" and isinstance(event.get("usage"),dict):usage=event["usage"]
        return usage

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

PROVIDERS={p.name:p for p in (CodexProvider(),ClaudeCodeProvider(),AntigravityProvider(),SimulatedProvider())}

def provider_info() -> list[ProviderInfo]:return [adapter.info() for adapter in PROVIDERS.values()]
