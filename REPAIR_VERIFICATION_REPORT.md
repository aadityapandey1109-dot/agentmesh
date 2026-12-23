# V2.3 repair verification

## Outcome

The local simulated worker now runs automatically after assignment. The scheduler runs in the coordinator process and continues when the dashboard is closed. Tasks still require human approval after reaching VALIDATING.

The original failure was a mismatch between assignment and claiming. The old assignment endpoint created a lease immediately, while the separate worker only looked for READY tasks. There was no application scheduler. Worker deletion only changed availability, and lease recovery ran only during a claim.

## Changes

- `agentmesh/store.py` separates assignment from claim, persists worker availability and deletion, records task events after transaction commit and recovers expired leases.
- `agentmesh/scheduler.py` owns dispatch during application startup and shutdown. It runs explicitly assigned tasks with the existing worker and checkpoint implementation.
- `agentmesh/worker.py` records progress and failures and supports targeted claims. `agentmesh/providers.py` provides deterministic report, echo and failure modes for the simulated worker.
- `agentmesh/api.py` exposes worker details, edits, online/offline, deletion, task logs and health counts. `agentmesh/diagnostics.py` records structured operational logs. `agentmesh/__main__.py` enables logging.
- `frontend/index.html` shows scheduler state, worker controls, task logs and backend errors. `scripts/start-agentmesh.ps1` checks for an existing instance.
- Tests and README cover the updated workflow. See [REPAIR_DIAGNOSIS.md](REPAIR_DIAGNOSIS.md) for the initial diagnosis.

## Persistence and recovery

Schema version 3 adds a worker deletion flag and dispatch index. Before upgrading an existing database, the application creates a SQLite backup next to it with a `.pre-v3-….bak` suffix. Deletion retains the worker row for historical references.

Offline or deleted workers cannot receive new assignments. Unstarted assignments are released; active work is marked failed and its worktree is retained. An expired running lease is marked failed for explicit retry to avoid repeating partially executed work. Expired assignments that never started can be dispatched again within the attempt limit. A retry reuses an eligible previous worker when available.

For rollback, stop AgentMesh and preserve the current database and worktrees. Use the pre-upgrade backup with the matching earlier application version in a separate data directory to inspect recovery. Changes made after the backup will not be in that backup.

## Verification

The following functional suite ran on Windows with Python 3.11 and Git. **12 passed, 0 failed, 0 skipped**.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_scheduler.py tests/test_recovery.py tests/test_local_flow.py tests/test_store.py tests/test_worker_failure.py
```

On this machine the test run used a fresh disposable `--basetemp` under `.agentmesh` to avoid Git path-length limits. The launcher test required normal host permissions after a sandboxed PowerShell subprocess was denied.

The tests exercised real HTTP requests, worker offline/online/delete and repeated requests, simulated execution and failure/retry, dependency ordering, checkpoint comparison and isolated restoration, WebSocket delivery and reconnection, database restart, migration backup and interrupted-task recovery. Tests used disposable repositories and databases.

`node tests/dashboard-smoke.cjs` passed in Edge with Playwright. It exercised dashboard assignment, automatic execution, diff preview, restoration, worker controls and an induced API error. The Windows launcher also started and stopped successfully with disposable data.

## Limitations

- Only explicitly assigned tasks are dispatched. Manual workers require an external operator.
- The V2.3 live AI provider path was not verified. A locally installed, signed-in CLI is required for each real provider.
- The full repository test suite was not run. The counts above cover the listed functional suite only.
- Provider execution can leave a worktree requiring review after interruption. The scheduler does not automatically repeat interrupted running work.

## Run on Windows

From the repository root, install dependencies if needed.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\scripts\start-agentmesh.ps1
```

If an older coordinator is running, stop it with Ctrl+C before starting the updated version. Open [http://127.0.0.1:8000](http://127.0.0.1:8000), enter the token shown by the launcher and connect. The health endpoint is [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health).

Create a project using a disposable Git repository with an initial commit. Register a Simulated Worker, create a task and click Assign. The scheduler handles execution. Review the checkpoint and approve the task to complete it.
