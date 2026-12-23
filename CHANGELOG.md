# Changelog

## 0.2.0 — 2026-12-23

- Added a local dashboard with project, worker, task, checkpoint, review, and restoration controls.
- Added authenticated project-scoped WebSocket streams and durable event log polling.
- Added checkpoint lineage and review records, schema v2 migration, checkpoint comparison, and separate worktree restoration.
- Added deterministic simulated provider and worktree Git checkpoint commits.
- Added worker lifecycle controls, task editing, cancellation, retry, and direct assignment.
- Added protocol contracts, local hackathon workflow, contributor guidance, and a single-machine roadmap.
- Expanded dependency-free smoke checks to fifteen cases, including simulated provider and restore flow.

## 0.1.0 — 2026-12-23

- Began an independent implementation after source recovery confirmed that the primary repository contains documentation only and the owner authorized proceeding from the published design.
- Added SQLite project, worker, task, dependency, event, lease and checkpoint tables.
- Added capability and dependency aware assignment, version/token validation, task transitions and lease expiration handling.
- Added a bearer-token protected FastAPI API and loopback-only launcher.
- Added isolated Git worktree creation and checkpoint inspection with integrity digest.
- Added official CLI adapter scaffolding and a lease-renewing worker loop that stores a task result summary and worktree artifacts for review.
- Added explicit approve/reject API review; workers cannot self-mark tasks complete.
- Added task acceptance criteria and a SQLite schema version 1 migration.
- Added a conservative checkpoint credential scan; provider logs are not copied into saved artifacts.
- Added fifteen dependency-free smoke checks. Framework API tests and live provider execution remain unverified in the authoring environment.

