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

Provider adapters have fixture coverage. Live provider execution and the browser UI have not been verified in this environment. Check [BASELINE_TEST_REPORT.md](BASELINE_TEST_REPORT.md) for actual local checks and limitations.

## Quick start

See [INSTALLATION.md](INSTALLATION.md). In brief:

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
