# AgentMesh V2.2

AgentMesh is a local first, single machine coordinator for authorized coding workers. It provides a dark local dashboard, durable SQLite task and checkpoint state, isolated Git worktrees, simulated and local CLI workers, project scoped live updates, and explicit human review.

## Features

- Local bearer token API and dashboard at `http://127.0.0.1:8000`.
- Project scoped task plans, dependency gating, worker capabilities, leases, cancellation, retry, and editing.
- SQLite schema v5 with automatic backups before upgrades, task priorities, task history, checkpoint lineage, review records, and restoration records.
- In-memory project isolated WebSocket updates plus a durable HTTP event log.
- Deterministic `simulated` provider plus Codex, Claude Code, and Antigravity CLI adapters using the user's existing sign-in.
- Worktree based checkpoint commits, secret heuristic, checkpoint preview/review, and restoration to a separate worktree.
- Project delivery supports explicit confirmed local commits and Git pushes; it has no deployment, LAN, or multi-device features.

See [REPAIR_VERIFICATION_REPORT.md](REPAIR_VERIFICATION_REPORT.md) for V2.3 verification and [LOCAL_VERIFICATION_REPORT.md](LOCAL_VERIFICATION_REPORT.md) for the earlier Codex trial.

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

For a simulated task, create a project pointing to a disposable Git repository with an initial commit. Register a **Simulated Worker**, create a task and click **Assign** or **Auto assign**. Automatic assignment picks a ready task by priority and an idle worker with matching capabilities. The application scheduler starts the assigned worker automatically. Inspect the task logs and checkpoint, then approve the task to complete it. Keep the coordinator running.

The workspace lists tasks by default. Open **Details** on a task to see its result, changed files, worktree location and activity. Worker, checkpoint and restoration controls are under **Project tools**. Worktrees are stored under `.agentmesh/worktrees` by default. Changes remain in the task worktree until you choose how to integrate them into the project.

Codex receives the task prompt through standard input. A coding task that returns without changing files is marked failed so it can be reviewed and retried. Restart the coordinator and refresh the browser after updating AgentMesh.

The simulated worker accepts `simulation: report` (the default), `simulation: echo` with a separate `message: hello` line, or `simulation: fail` in the task description. It writes a deterministic report in an isolated worktree. A manual worker requires an external operator to claim and handle its assignments through the API. AI workers require their respective locally installed CLI.

Stop the coordinator with Ctrl+C. Restart it after updating the application so the scheduler and dashboard changes take effect. Database upgrades create a backup alongside the existing SQLite file.

Run the local functional checks with the command below. Windows Git installations with short path limits may require a short, disposable pytest base directory. See [LOCAL_VERIFICATION_REPORT.md](LOCAL_VERIFICATION_REPORT.md) for the checks performed.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_scheduler.py tests/test_recovery.py tests/test_local_flow.py tests/test_store.py tests/test_worker_failure.py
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
