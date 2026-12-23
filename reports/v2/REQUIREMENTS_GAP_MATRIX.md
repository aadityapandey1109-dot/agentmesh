# V1 requirements gap matrix

**Verified completion** · 15/29 audit areas (51.72%).

The denominator is the 29 audit areas in the completion brief. A partial category contributes zero. Simulation is verified as a simulation feature. It does not count as live provider evidence.

| # | Requirement | Status | Implementation path and evidence |
| --- | --- | --- | --- |
| 1 | Project management | VERIFIED | Dashboard Project picker and New Project → /api/projects → Store.create_project, projects table. API smoke and parallel acceptance register, read and use a disposable project. |
| 2 | Worker registration and lifecycle | VERIFIED | Dashboard Project tools → workers CRUD/online/offline routes → Store worker rows and release logic. test_worker_lifecycle_and_restart covers offline assignment, restart and deletion. |
| 3 | Codex integration | VERIFIED | Provider picker → scheduler → CodexProvider exec and worker checkpoint → SQLite history. Separate live test edits and applies a disposable calculator using a signed-in Codex CLI. |
| 4 | Gemini integration | MISSING | No dashboard option, registered Gemini provider, scheduler route or provider persistence. Antigravity is a separate CLI adapter. |
| 5 | Ollama integration | MISSING | No dashboard option, provider registration, execution path or persisted Ollama result. |
| 6 | Generic worker adapters | PARTIAL | Provider base class and CoordinatorClient exist. UI and registration store a fixed set of provider names. Runtime plugin registration and provider-specific profile storage are absent. |
| 7 | Manual workers | PARTIAL | Dashboard can register manual workers. Assign/claim, lease and checkpoint APIs persist manual work, and store tests exercise manual leases. The dashboard lacks a manual submission workflow and this audit did not repeat a full external manual submission. |
| 8 | Simulated workers | VERIFIED | Dashboard worker picker → scheduled SimulatedProvider → real worktree and SQLite result. test_simulated_parallel_workflow and smoke cover deterministic outputs and explicit failure. |
| 9 | Task dependency management | VERIFIED | Plan API accepts dependency keys; store saves dependency edges, refuses cycles and gates eligibility. Parallel acceptance and store tests show approval unlocks dependent work. Dashboard supports one task per plan. |
| 10 | Priority-aware scheduling | VERIFIED | Dashboard priority and Auto assign controls → create/edit/assign/claim → SQLite schema v5. Fresh tests cover migration and backup, validation, default, priority order, equal timestamps, persistence, no match and concurrent allocation. |
| 11 | Parallel execution | VERIFIED | Assignments feed Scheduler._loop (up to four threads). Two workers reached a synchronization barrier concurrently in the acceptance test; distinct task worktrees and event history were verified. |
| 12 | Git worktree isolation | VERIFIED | Task Details links to the worktree recorded by the worker. Worktrees creates task branches outside the repository and checks path boundaries. Acceptance verifies the project stayed clean during both worker runs. |
| 13 | Checkpoint management | VERIFIED | Dashboard lists checkpoints and results → checkpoint/diff/restore routes → SQLite checkpoint and restoration rows. Acceptance and smoke verify snapshots, integrity and preserved original files. |
| 14 | Diff generation | VERIFIED | View Changes → checkpoint integration diff → Git compares stored source/base commits. Integration tests and acceptance assert expected file changes and distinct content. |
| 15 | Review and approval | VERIFIED | Approve/Reject → review routes → checkpoint_reviews and task completion. Acceptance rejects one result, approves another, and verifies rejection cannot apply. A separate test refuses checkpoint-free approval. |
| 16 | Safe integration and rollback | VERIFIED | Apply to Project → Integrations → SQLite integration state and clean/branch checks. Open Pre-Apply Snapshot creates a separate worktree at the saved target commit. Acceptance verifies both applied files and the rollback snapshot; conflict tests preserve edits. |
| 17 | Context retrieval | PARTIAL | Worker prompt includes tracked file names and AGENTS.md. No context query API, selection UI, or searchable project memory. |
| 18 | Context persistence | PARTIAL | Tasks, events and checkpoint artifacts persist in SQLite. No scoped context collection, provenance model or retrieval index. |
| 19 | Provider failover | MISSING | Retry API can restart or reassign work after a failure. No provider quota classification, automatic compatible fallback or persisted provider handoff. |
| 20 | Continuation contracts | MISSING | Existing lease and checkpoint contracts describe AgentMesh execution. No import/export protocol or stored provider continuation payload. |
| 21 | WebSocket event synchronization | VERIFIED | Dashboard connects per project and refreshes via REST. WebSocket authentication, two subscribers, reconnect and durable history are covered by test_local_flow[stream]. Browser event handling is a separate dashboard gap. |
| 22 | Dashboard functionality | PARTIAL | Static UI uses the real API and serves the expected Auto assign control; JavaScript syntax check passed. Browser interaction, responsive layout and rollback button interaction were not exercised here. |
| 23 | Preview and testing | PARTIAL | Dashboard Run Project/Test Project → preview/verify API → project_runs. Fresh acceptance runs fixture pytest and launches static HTTP. Vite and browser automation were unavailable in this pass. |
| 24 | GitHub delivery | PARTIAL | Git Delivery → status/commit/push → Git; no dedicated delivery history table. The disposable bare remote test verifies explicit confirmation and push. No external application-delivery push was conducted. |
| 25 | Database recovery | VERIFIED | SQLite stores leases, integration and history; backup/migrations and restart tests cover reconstruction. Acceptance reopens the coordinator and verifies state, review decisions, events and last verification. |
| 26 | Security | PARTIAL | Bearer auth, leases, review, literal staging, guarded preview and checkpoint filtering have local evidence. Shared-token trust, unsigned local subprocesses and heuristic credential detection leave limits; see Security Review. |
| 27 | Windows compatibility | BLOCKED | PowerShell launcher and wrapper tests exist. Historical Windows evidence predates this audit; three platform-specific cases skip on macOS. |
| 28 | Resource monitoring | MISSING | Diagnostics log events and worker status, but there is no provider resource monitoring, alerting UI or time series storage. |
| 29 | Installation and startup | VERIFIED | Python editable setup is present in the macOS virtual environment, and test_local_flow repeatedly launches the CLI and checks health. Windows execution is tracked separately. |

## Original 58 requirement cross-reference

The original tracker includes upstream audit, documentation, and release work at a finer level. Its completion figure is separate from the 29 area score.

| # | Original requirement | Status | Current evidence |
| --- | --- | --- | --- |
| 1 | Clone five upstream repositories locally | VERIFIED | Pinned checkouts in the preserved source audit workspace and UPSTREAM_AUDIT.md. |
| 2 | Inspect selected metadata, root trees, README, manifests, source and tests | PARTIAL | Historical source sampling is documented. A full audit of each upstream codebase was not repeated. |
| 3 | Complete source, dependency, security and Windows audit | BLOCKED | No current Windows host or comprehensive upstream dependency and security pass. |
| 4 | Produce initial license and reuse decisions | VERIFIED | UPSTREAM_AUDIT.md records the licenses and design-only reuse decisions. |
| 5 | SQLite task and project persistence | VERIFIED | Audit areas 1 and 25. |
| 6 | Atomic single-owner task claims and lease validation | VERIFIED | Audit areas 10 and 25. Current activation and lease state are transactional. |
| 7 | Versioned schema migration with retained checkpoint data | VERIFIED | Audit area 25. v4 to v5 migration and SQLite backup tested. |
| 8 | Launch packaged application on Windows | BLOCKED | Audit areas 27 and 29. Windows packaging and startup were not run. |
| 9 | Deterministic local simulated provider | VERIFIED | Audit area 8. |
| 10 | Bounded provider CLI process and cancellation fixture | VERIFIED | Smoke process timeout and lease cancellation; separate live Codex test. |
| 11 | Live provider authentication and execution | PARTIAL | Live Codex executed. Other providers remain unverified or lack adapters. |
| 12 | Manual human worker profile and lifecycle | VERIFIED | Store tests use manual registration, lifecycle and claim. Full manual contribution is tracked separately. |
| 13 | Provider health/performance profiles and metrics | MISSING | Audit area 28. |
| 14 | Dependency gates and cycle rejection | VERIFIED | Audit area 9. |
| 15 | Priority-aware task selection | VERIFIED | Audit area 10. |
| 16 | Automatic capability and idle-worker selection | VERIFIED | Audit area 10. Concurrent calls select a single compatible idle worker. |
| 17 | Cancellation invalidates lease; retry and duplicate prevention | VERIFIED | Audit areas 10 and 25. Smoke tests and the failure/retry acceptance path. |
| 18 | Stuck-task and repeated-failure detection with backoff | PARTIAL | Lease timeout and bounded retry exist. Configurable backoff and stuck-work monitoring are absent. |
| 19 | Task worktree isolation outside project root | VERIFIED | Audit area 12. |
| 20 | Checkpoint commit and recoverable artifact | VERIFIED | Audit area 13. |
| 21 | Separate worktree restoration without resetting source project | VERIFIED | Separate checkpoint restoration covered by the smoke suite. |
| 22 | Dirty worktree preservation and path checks | VERIFIED | Smoke refuses dirty cleanup; acceptance checks registered root and changed symlink paths. |
| 23 | Conflict/overlap detection, approved merge and rollback | PARTIAL | Reviewed Git patch application, conflict prevention and separate recovery are verified. Merge/cherry-pick is not exposed. |
| 24 | Scoped durable ContextForge memory integration | MISSING | ContextForge remains a design reference with no AgentMesh runtime integration. |
| 25 | Task-specific context evidence and inspectable payload | PARTIAL | Prompt reads a bounded file list and root instructions. No dedicated payload inspection. |
| 26 | Versioned compact continuation contract | MISSING | Audit area 20. |
| 27 | Avoid resending unchanged files/logs with measured savings | MISSING | No retained context cache or model token savings measurement. |
| 28 | Lease expiry preserves task eligibility for bounded reassignment | VERIFIED | Recovery suite and expired-lease smoke cases cover bounded recovery. |
| 29 | Relay continuation contract import/export | MISSING | No Relay continuation import/export adapter. |
| 30 | Provider quota/service failure classification | MISSING | Failures are generic apart from defined simulated modes. |
| 31 | Automatic compatible replacement worker and resume | MISSING | Audit area 19. |
| 32 | Manual contribution and steering workflow | PARTIAL | Manual registration and task/checkpoint API exist. No interactive contribution/steering interface. |
| 33 | Diff-specific review comments and reviewer identity | MISSING | Approval records store a decision and time. No reviewer identity or diff comments. |
| 34 | Selective acceptance and review rationale history | PARTIAL | Review persists acceptance or rejection of a checkpoint. Selective patch acceptance and rationale are absent. |
| 35 | Deterministic synthetic task artifact | VERIFIED | Audit area 8. |
| 36 | Worker cancellation on lost lease | VERIFIED | Smoke covers cancellation after lease loss and bounded provider subprocess execution. |
| 37 | Configurable simulated timeout/failure/checkpoint modes | PARTIAL | Simulation supports report, echo and failure. No configurable timeout or staged checkpoint simulation. |
| 38 | Full-stack parallel worker crash/restart flow | PARTIAL | Parallel execution, deterministic failure, retry and restart are verified. Forced process crash during parallel checkpointing was not exercised. |
| 39 | Backend-connected task/worker/checkpoint controls | PARTIAL | Control wiring and backend behavior inspected. Browser smoke was unavailable. |
| 40 | Project-scoped event stream and reconnect reconciliation | VERIFIED | REST and WebSocket project stream tests with current source. |
| 41 | Browser interaction, accessibility and responsive checks | BLOCKED | No browser automation run in this pass. |
| 42 | Live logs, terminal, file explorer and preview | PARTIAL | Task events, checkpoint changed files and preview are exposed. No integrated terminal/file explorer. |
| 43 | Dashboard-triggered real project test/build runs | VERIFIED | Verified project pytest execution and saved result via the dashboard's verification API. |
| 44 | Local preview with allocated port | VERIFIED | Static preview lifecycle and runtime HTTP response verified. |
| 45 | Generated progress chart from source data | VERIFIED | PROGRESS.html is rendered from the same requirement data as PROGRESS.json. |
| 46 | Five repeated categories including real integrations | PARTIAL | Five independent local executions and separate live Codex execution. No Windows/provider-wide repetition. |
| 47 | Human task/checkpoint approval gate | VERIFIED | Audit area 15. |
| 48 | Approved merge/cherry-pick and rollback workflow | PARTIAL | Audit area 16. Reviewed patch application and separate rollback snapshot exist; no merge/cherry-pick. |
| 49 | GitHub commit/PR/release delivery with explicit approval gate | PARTIAL | Explicit commit and ordinary push passed against a bare remote. PR/release orchestration is absent. |
| 50 | CI status and delivery history | MISSING | Current Git status and recent commits are exposed. No CI or durable delivery history. |
| 51 | Checkpoint credential and sensitive-path heuristic | VERIFIED | Artifact and path filtering covered in store smoke. This is a heuristic requirement. |
| 52 | Worktree root and dirty-data safeguards | VERIFIED | Audit area 12 and worktree cleanup smoke. |
| 53 | Live API auth, websocket isolation and token redaction tests | VERIFIED | API bearer auth, scoped WebSocket flow, and coordinator credential removal checks. |
| 54 | Windows command policy, sandbox and remote threat tests | BLOCKED | Windows command wrappers are skipped here, with no hardened sandbox or remote security acceptance. |
| 55 | Protocol, architecture, security and install documentation | PARTIAL | Current README and audit cover the runtime. Some architecture/contract pages retain historical scope. |
| 56 | Initial audit, reuse, compatibility and integration reports | VERIFIED | Upstream reports and current baseline, risk and change traces are available. |
| 57 | Five-run smoke evidence and failure register | VERIFIED | Five new test and smoke logs with failure analysis. |
| 58 | Windows clean-install runbook and complete release package | BLOCKED | No fresh Windows install validation or release packaging. |
