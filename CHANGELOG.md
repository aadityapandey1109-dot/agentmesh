# Changelog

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
- Added thirteen dependency-free smoke checks. Framework, live provider, frontend and multi-device verification remain outstanding.

