# AgentMesh V2.2

AgentMesh is a local first, single machine coordinator for authorized coding workers. It provides a dark local dashboard, durable SQLite task and checkpoint state, isolated Git worktrees, simulated and local CLI workers, project scoped live updates, and explicit human review.

## Features

- Local bearer token API and dashboard at `http://127.0.0.1:8000`.
- Project scoped task plans, dependency gating, worker capabilities, leases, cancellation, retry, and editing.
- SQLite schema v2 with v1 migration, task history, checkpoint lineage, review records, and restoration records.
- In-memory project isolated WebSocket updates plus a durable HTTP event log.
- Deterministic `simulated` provider plus Codex, Claude Code, and Antigravity CLI adapters using the user's existing sign-in.
- Worktree based checkpoint commits, secret heuristic, checkpoint preview/review, and restoration to a separate worktree.
- No merge, push, deploy, LAN, or multi-device features.

See [LOCAL_VERIFICATION_REPORT.md](LOCAL_VERIFICATION_REPORT.md) for Windows functional checks, browser verification and the limitations of the live Codex trial.

## Quick start

See [INSTALLATION.md](INSTALLATION.md). In brief:

### Windows PowerShell

Install Python 3.11 or newer and Git, then run these commands from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\scripts\start-agentmesh.ps1
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) and enter the temporary token displayed in the terminal. The launcher uses an existing `AGENTMESH_TOKEN` environment variable if one is set. Press Ctrl+C to stop the coordinator.

For a simulated task, register a simulated worker in the dashboard and run the following in a second terminal with the same token set in `AGENTMESH_TOKEN`.

```powershell
.\.venv\Scripts\python.exe -m agentmesh.worker --project PROJECT_ID --worker WORKER_ID --provider simulated --repository C:\path\to\test-repo --worktrees C:\path\outside-repo\worktrees --once
```

Run the local functional checks with the command below. Windows Git installations with short path limits may require a short, disposable pytest base directory. See [LOCAL_VERIFICATION_REPORT.md](LOCAL_VERIFICATION_REPORT.md) for the checks performed.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_local_flow.py tests/test_store.py -k 'local_flow or cycle_rejected or capability_mismatch'
```

### Other platforms

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e '.[test]'
export AGENTMESH_TOKEN="choose-a-local-token"
python -m agentmesh
```

The service binds to `127.0.0.1` by default. Add a project in the dashboard, register a simulated worker, create a task, and start the worker from a separate terminal:

```sh
python -m agentmesh.worker --project PROJECT_ID --worker WORKER_ID --provider simulated --repository /path/to/repo --worktrees /path/outside/repo --once
```

Provider workers use the same command with `codex`, `claude`, or `antigravity`. They require a locally installed and signed in provider CLI. See [PROVIDER_COMPATIBILITY.md](PROVIDER_COMPATIBILITY.md).

## Documentation

- [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Testing](TESTING.md)
- [Worker and event contracts](docs/contracts/README.md)
- [Hackathon workflow](docs/HACKATHON_WORKFLOW.md) · [Roadmap](docs/ROADMAP.md)
- [Troubleshooting](TROUBLESHOOTING.md)
