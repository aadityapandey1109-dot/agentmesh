# AgentMesh

AgentMesh is a local-first, single-machine coordinator for authorized coding workers. It provides a browser dashboard and authenticated HTTP API for planning work, assigning local workers, reviewing isolated changes, applying approved changes to a project, testing and previewing that project, and delivering explicit Git commits or pushes.

The current API reports version **2.6**. SQLite schema **v7** adds reviewed GitHub delivery plans. The default service address is `http://127.0.0.1:8000`.

## Current checkpoint

The [V4 handoff](reports/v4/FINAL_REPORT.md) records the published branch, verification results, and remaining blockers. The [MVP progress chart](reports/mvp/PROGRESS_CHART.html) tracks implementation and verification coverage. Earlier results are in the [V3 build report](reports/v3/FINAL_REPORT.md).

## What it does

### Projects and task planning

- Register an existing local Git repository or initialize a new project in a folder that does not exist yet.
- Create task plans with a unique key, title, description, acceptance criteria, required capabilities, and dependencies on other tasks in the same plan.
- Set each task priority to `critical`, `high`, `normal`, or `low`. Tasks with higher priority are considered first while preserving creation order among equal priorities.
- Edit tasks before execution, cancel active work, retry failed or blocked tasks, and inspect task status, activity, results, and worker logs.
- Dependencies prevent a task from becoming ready until its prerequisites complete. Invalid dependencies and duplicate task keys are rejected.

### Workers and scheduling

- Use the deterministic `simulated` provider for a local demo, `manual` workers for an external operator, or configured Codex, Claude Code, Antigravity, Gemini CLI, Ollama, and generic CLI workers.
- Workers declare capabilities. Assignment checks that a worker has every capability required by the task.
- Assign a task manually or use **Auto assign**. Automatic assignment picks the highest priority ready task that has a compatible online, idle worker.
- The coordinator scheduler starts assigned local workers. Leases, heartbeats, retries, worker online/offline state, concurrency checks, cancellation, and recovery are persisted or reconciled through SQLite.
- If a lease expires before execution starts, the same online worker can claim the assignment again if the attempt limit allows it. If a lease expires during execution or checkpointing, the task fails and requires an explicit retry.

### Isolated work and human review

- Coding workers work in separate Git worktrees, with task branches based on the registered project's current commit. The project checkout stays separate while a task is running.
- A worker checkpoint records its commit, branch, summary, changed files, and review state. Task details expose the result, diff, and worktree path.
- Checkpoint content is checked for common credential patterns and sensitive file paths before persistence. This is heuristic filtering, not a guarantee that content contains no secrets.
- Review and application are separate steps. Approving a checkpoint allows **Apply to Project**; the integration checks the target branch and working tree and records its outcome. Conflicts stop application and preserve independent target edits. Applied changes remain uncommitted for inspection.
- Restoration creates a separate worktree from a checkpoint. After applying an integration, **Open Pre-Apply Snapshot** creates a separate worktree at the recorded target commit so you can inspect the project as it was before application.

### Preview, verification, and delivery

- Start, stop, restart, and inspect local project previews. Static projects and detected Vite projects are supported. Previews bind to loopback and report their local URL and logs.
- **Test Project** runs available project checks, such as JavaScript build/test scripts or Python syntax and configured pytest checks. HTTP and browser checks are reported separately; browser automation depends on an installed Playwright browser.
- Git Delivery shows the current branch, working tree, selected file changes, and commit history. A local commit requires selected files, a message, and confirmation.
- Push requires a separate explicit confirmation. The operation checks the configured remote and current branch and refuses to push when the remote is ahead. AgentMesh does not force-push or automatically push worker results.

### Persistence and live updates

- SQLite stores projects, tasks, workers, leases, events, checkpoints, integration/review state, verification results, and restoration records.
- Database upgrades create a backup beside the database before migration. The context and handoff view shows the last captured context, its source commit, and the continuation snapshot when one exists.
- Project-scoped WebSocket updates complement the durable HTTP event log. API writes require the coordinator bearer token.

## Requirements

- Python 3.11 or newer
- Git
- A local browser for the dashboard
- Optional: the provider CLI you plan to use, installed and authenticated in the same local user environment
- Optional: Node and a project's installed JavaScript dependencies for Vite previews or JavaScript checks
- Optional: Playwright and a supported browser for browser automation

AgentMesh does not provide an OS-level sandbox for provider processes. Provider CLIs run with the local user's permissions. Use a trusted or disposable repository and review changes before applying or delivering them.

## Install and run

### macOS and Linux

```sh
git clone --branch codex/agentmesh-v4-release-blockers https://github.com/aadityapandey1109-dot/agentmesh.git
cd agentmesh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[test]'
export AGENTMESH_TOKEN="replace-with-a-long-random-secret"
python -m agentmesh
```

### Windows PowerShell

Install Python 3.11+ and Git, then open PowerShell:

```powershell
git clone --branch codex/agentmesh-v4-release-blockers https://github.com/aadityapandey1109-dot/agentmesh.git
cd agentmesh
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\scripts\start-agentmesh.ps1
```

After starting AgentMesh on either platform, open [the local dashboard](http://127.0.0.1:8000) and enter the configured token. The PowerShell launcher displays a temporary token when it creates one. Stop the coordinator with Ctrl+C.

Authenticated routes require a configured token. Keep the token private and run the service on loopback.

### Optional data locations

By default, coordinator data is stored in `./.agentmesh`, with worker worktrees under `./.agentmesh/worktrees`. Set these before starting the service to use other locations:

```sh
export AGENTMESH_DATA="$PWD/.agentmesh"
export AGENTMESH_WORKTREES="$PWD/.agentmesh/worktrees"
```

For isolation, choose a worktree directory outside the registered project repository. SQLite migration backups are kept next to the database.

### Provider setup and resource limits

| Setting | Use |
| --- | --- |
| `AGENTMESH_OLLAMA_MODEL` | Select an installed local Ollama model, for example `qwen2.5:3b`. The local service must be running on port 11434. |
| `AGENTMESH_GEMINI_MODEL` | Optional model selection for the installed Gemini CLI. Configure its official headless authentication and sandbox first. |
| `AGENTMESH_GENERIC_EXECUTABLE` | Absolute path to a trusted executable that accepts a task on stdin and writes changes in its current worktree. Use a native executable on Windows. |
| `AGENTMESH_AUTO_HANDOFF_PROVIDERS` | Optional comma-separated list of alternate providers approved for automatic handoff. Leave unset to confirm the replacement manually. |
| `AGENTMESH_MAX_WORKERS` | Coordinator scheduler concurrency limit. Defaults to 4. |
| `AGENTMESH_MIN_FREE_DISK_MB`, `AGENTMESH_MIN_FREE_MEMORY_MB` | Optional scheduler admission limits. Disk defaults to 256 MiB and memory defaults off. Install `.[monitoring]` to enable RAM measurements. |

**Provider health** shows availability or configuration problems. **Inspect project** shows tracked languages, manifests and Git status. **Plan a request** previews service, UI and verification tasks for a full stack request. Commit both applied prerequisite changes before assigning the verification task.

## First task

1. Open the dashboard, enter the coordinator token, and create a project pointing to an existing Git repository with an initial commit.
2. Under **Project tools**, register a **Simulated Worker**.
3. Create a task and enter its title, description, acceptance criteria, and priority. Use the API example below to create a plan with dependencies or required capabilities.
4. Click **Assign** to choose an idle worker, or **Auto assign** to select a ready task and compatible idle worker by priority.
5. Inspect the task details and checkpoint. Approve or reject the changes. After approval, use **Apply to Project** to apply them to the registered checkout.
6. Review and test the applied diff. Use **Git Delivery** if you want to create a commit or push the current branch; each action asks for confirmation.

The simulated worker supports these task-description directives:

```text
simulation: report
```

This is the default and writes a deterministic report. `simulation: echo` writes the text supplied by a separate `message: ...` line. `simulation: fail` produces a controlled failure for testing recovery and retry.

## Running workers from the command line

The coordinator scheduler starts assigned local workers automatically. You can also run a worker process explicitly. Use the project and worker IDs returned by the API/dashboard:

```sh
AGENTMESH_TOKEN="$AGENTMESH_TOKEN" python -m agentmesh.worker \
  --project PROJECT_ID --worker WORKER_ID --provider simulated --once \
  --repository /absolute/path/to/project \
  --worktrees /absolute/path/outside/project/worktrees
```

Replace `simulated` with `codex`, `claude`, or `antigravity` to use the corresponding installed and authenticated provider CLI. Provider behavior depends on that CLI's version, sign-in state, and local permissions. A coding provider that exits successfully without changing files is treated as a failed task.

## API overview

All mutating API routes require:

```http
Authorization: Bearer <AGENTMESH_TOKEN>
Content-Type: application/json
```

`GET /health` is the service check. Common authenticated routes include:

| Purpose | Route |
| --- | --- |
| List/create projects | `GET /api/projects`, `POST /api/projects` |
| List/create workers | `GET /api/projects/{project_id}/workers`, `POST /api/projects/{project_id}/workers` |
| Create tasks | `POST /api/projects/{project_id}/tasks` |
| Edit/read task details | `PATCH /api/tasks/{task_id}`, `GET /api/tasks/{task_id}/result` |
| Manually assign / automatically assign | `POST /api/projects/{project_id}/assign`, `POST /api/projects/{project_id}/auto-assign` |
| Claim a task as a worker | `POST /api/projects/{project_id}/claim` |
| Review checkpoint integration | `POST /api/checkpoints/{checkpoint_id}/integration/review` |
| Apply approved integration | `POST /api/checkpoints/{checkpoint_id}/integration/apply` |
| Open a pre-apply snapshot | `POST /api/checkpoints/{checkpoint_id}/integration/rollback-worktree` |
| Preview and verification | `/api/projects/{project_id}/preview`, `/api/projects/{project_id}/verify` |
| Git delivery | `/api/projects/{project_id}/delivery`, `/api/projects/{project_id}/delivery/commit`, `/api/projects/{project_id}/delivery/push` |

An example task payload with priority and a capability requirement:

```json
{
  "tasks": [
    {
      "key": "update-readme",
      "title": "Document the project",
      "description": "Update the README with current usage.",
      "acceptance": "Setup and test commands are documented.",
      "capabilities": ["coding"],
      "depends": [],
      "priority": "high"
    }
  ]
}
```

Send `{}` to `POST /api/projects/{project_id}/auto-assign` to select an eligible task by priority. Send `{"task_id":"..."}` to target a specific ready task. If no ready task can be matched to a compatible idle worker, the response contains `"task": null`.

## Security and operating boundaries

- AgentMesh is designed for one machine and binds to `127.0.0.1` by default. It does not provide LAN enrollment, TLS, multi-device operation, user roles, or a hardened process sandbox.
- API routes use bearer-token authentication; WebSocket clients authenticate in their first frame. Never put the token in source control.
- Provider workers receive instructions to work in their task worktree, avoid secrets, and avoid external side effects. These instructions do not constrain an untrusted CLI at the operating-system level.
- Secret checks use patterns and sensitive-path heuristics and can miss credentials. Review checkpoints and diffs before applying them.
- Applying a checkpoint does not commit it. Commit and push are separate, confirmed actions. Push is ordinary Git push and is never automatic or forced.
- Use trusted repositories and review task-generated changes before integrating them.

## Testing and validation

Install the test dependencies with `python -m pip install -e '.[test]'`, then run:

```sh
python -m pytest -q
PYTHONPATH=. python tests/smoke_store.py
```

Optional checks may be skipped when their prerequisites are absent. The Vite check requires `AGENTMESH_VITE_CLI` and npm; Windows-only checks require Windows PowerShell; live Codex testing is opt-in with `AGENTMESH_LIVE_CODEX=1`; the calculator/browser checks require a provided calculator fixture and Playwright/browser installation.

In the local macOS verification for this branch, five separate full-suite runs each reported **23 passed, 6 skipped**. The standalone smoke suite reported **15 passed**. Python compilation and dashboard inline JavaScript syntax checks passed. The skipped cases covered Windows-only behavior, optional Vite/calculator fixtures, and opt-in live provider execution. See the [test logs](reports/testing/) and [release readiness report](reports/release/RELEASE_READINESS.md) for the recorded scope and limitations.

## Project documentation and reports

- [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Testing](TESTING.md)
- [Installation and API walkthrough](INSTALLATION.md) · [Provider compatibility](PROVIDER_COMPATIBILITY.md)
- [Worker and event contracts](docs/contracts/README.md) · [Project integration guide](PROJECT_INTEGRATION_GUIDE.md)
- [Preview guide](LOCAL_PREVIEW_GUIDE.md) · [Git delivery guide](GITHUB_DELIVERY_GUIDE.md)
- [Troubleshooting](TROUBLESHOOTING.md) · [Roadmap](docs/ROADMAP.md)
- [Upstream audit](reports/audit/UPSTREAM_AUDIT.md) · [Security review](reports/audit/SECURITY_REVIEW.md) · [Edge-case matrix](reports/audit/EDGE_CASE_MATRIX.md)
- [Final build report](reports/FINAL_REPORT.md)
- [Earlier V1 completion audit](reports/v2/BASELINE_AUDIT.md) · [Earlier V1 test results](reports/v2/TEST_RESULTS.md)
- [V3 integration architecture](reports/v3/INTEGRATION_ARCHITECTURE.md) · [Upstream audit](reports/v3/UPSTREAM_REPOSITORY_AUDIT.md) · [Release readiness](reports/v3/RELEASE_READINESS.md)
- [Apache 2.0 license](LICENSE)

Upstream projects were audited for design and license compatibility; no upstream source was copied into AgentMesh. Multica's additional custom license terms were a reason not to reuse its code. Go, npm, and pnpm were unavailable in the audit environment, so upstream Go/Node builds were not run. Windows runtime validation, dependency vulnerability scanning, and penetration testing remain outside the local verification scope.
