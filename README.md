# AgentMesh

AgentMesh is a local first coordinator for authorized coding workers. This checkout is an independently implemented early MVP foundation, created after the primary repository was confirmed to contain documentation only. It is not yet feature complete and makes no claim of provider or multi-device verification.

## Current implementation

- FastAPI control API protected by a bearer token.
- SQLite project, worker, task, dependency, lease, event, and checkpoint storage.
- Capability matching and dependency-gated assignments.
- Versioned assignment leases, stale response rejection, lease heartbeats, and expiry reassignment (three attempt limit).
- Isolated Git worktree creation and conservative checkpoint inspection.
- Provider CLI discovery and bounded subprocess adapters for Codex, Claude Code, and Antigravity using documented interfaces.
- Polling worker loop that runs one assigned task in an isolated worktree and stores a review checkpoint.
- Loopback-only default startup.

Not implemented yet: dashboard, WebSocket event streaming, deterministic worker process, device enrollment, secure LAN transport, automatic checkpoint restoration, and release packaging. Explicit authenticated API review is implemented, but there is no approval UI. Provider adapter code has fixture coverage only; live execution is unverified.

## Quick start

Python 3.11+, Git, and a virtual environment are required. See [INSTALLATION.md](INSTALLATION.md). Set `AGENTMESH_TOKEN` before startup. The service binds to `127.0.0.1` by default.

There is no project wizard yet. Create a project, register a worker, and add a task plan through the authenticated API. Then run `python -m agentmesh.worker --project PROJECT_ID --worker WORKER_ID --provider codex --repository /path/to/repo --worktrees /path/to/worktrees --once`. Choose `claude` or `antigravity` for those adapters. The worker uses existing provider sign-in and leaves its worktree for review.

## Status

See [SOURCE_AUDIT.md](SOURCE_AUDIT.md), [BASELINE_TEST_REPORT.md](BASELINE_TEST_REPORT.md), [TESTING.md](TESTING.md), and [PROVIDER_COMPATIBILITY.md](PROVIDER_COMPATIBILITY.md). No provider has been run from this checkout.

