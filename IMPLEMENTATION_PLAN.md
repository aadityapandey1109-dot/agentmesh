# Implementation plan

The independent implementation is proceeding in small verifiable steps because the primary repository contains no application source and its development source was not present in the available workspace.

1. **Foundation (implemented):** SQLite state, dependency/capability scheduler, assignment leases, task transitions, local token API, isolated worktree helper.
2. **Worker execution:** deterministic subprocess worker, provider interface, bounded process lifecycle, output capture, cancellation. Provider adapters and a polling worker loop are implemented; deterministic testing and live provider verification remain.
3. **Checkpoint recovery:** persist worktree artifacts, verify/restore checkpoints, stale worker rejection on reassignment.
4. **Git integration:** diff review, tests, approval, conflict reporting, protected-branch policy. API review can approve or return a task to `READY`; UI and branch integration remain.
5. **Realtime dashboard:** React/TypeScript UI backed by actual API and WebSocket events.
6. **Provider adapters:** verify current official CLI interfaces and test each provider separately with explicit usage authorization.
7. **Networking:** device enrollment, short lived credentials, TLS, reconnection and replay, then multi-device testing.
8. **Hardening and release:** migrations, auth/security tests, reproducible installation, failure tests, sample project and documentation.

No later phase is represented as complete. The current workspace lacks framework packages and network access, which blocks FastAPI integration tests and dependency installation in this session.

