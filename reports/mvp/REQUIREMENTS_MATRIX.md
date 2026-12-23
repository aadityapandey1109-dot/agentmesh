# MVP requirements matrix

Implementation is assessed separately from test evidence. A passed row attests to the stated scope. Fixture-only provider or GitHub results do not establish a live integration.

| # | Requirement | Implementation | Verification | Scope |
| --- | --- | --- | --- | --- |
| 1 | Project registration and inspection | IMPLEMENTED | PASSED | API, browser and disposable Git project. |
| 2 | Project creation and project-specific settings | PARTIAL | PASSED | Registration and inspection pass; no full new-project scaffold or settings editor. |
| 3 | Worker registration and lifecycle | IMPLEMENTED | PASSED | Scheduler worker status, assignment and restart coverage. |
| 4 | Task creation and priorities | IMPLEMENTED | PASSED | Store and dashboard/API acceptance. |
| 5 | Natural-language task decomposition | PARTIAL | PASSED | Working full stack request template; open-ended decomposition is outside this checkpoint. |
| 6 | Dependency scheduling | IMPLEMENTED | PASSED | Prerequisite approval, application and verification gating. |
| 7 | Automatic and manual assignment | IMPLEMENTED | PASSED | Capability and priority ordering and concurrency tests. |
| 8 | Concurrent execution and isolated worktrees | IMPLEMENTED | PASSED | Parallel simulated workers, kept separate from original project. |
| 9 | Execution logs and checkpoints | IMPLEMENTED | PASSED | Versioned checkpoints, event history and task UI. |
| 10 | Review and approval | IMPLEMENTED | PASSED | Exact current attempt and checkpoint; rejection and approval tested. |
| 11 | Integration and rollback | IMPLEMENTED | PASSED | Clean target checks, conflict handling and pre-apply recovery worktree. |
| 12 | Selective application and change requests | PARTIAL | PASSED | Full checkpoint review tested; selective commit staging exists, but selective checkpoint application and threaded change requests remain. |
| 13 | Scoped context | IMPLEMENTED | PASSED | Tracked Git blob context, approved evidence and per-attempt inspection. |
| 14 | Persistent project decisions and history search | PARTIAL | PASSED | Attempts and context persist; editable project decisions and search are incomplete. |
| 15 | Provider handoff and retry | IMPLEMENTED | FIXTURE | Real Git snapshots and SQLite state; provider failures are injected fixtures. |
| 16 | Codex execution | IMPLEMENTED | PASSED | Live calculator change, reviewed application, Chromium arithmetic and clear control. |
| 17 | Gemini execution | IMPLEMENTED | BLOCKED | Headless adapter and opt-in regression exist. CLI and credentials absent. |
| 18 | Ollama execution | IMPLEMENTED | PASSED | Live local model creates and checkpoints the requested file. |
| 19 | Generic CLI and manual contribution | PARTIAL | FIXTURE | Interfaces exist. No live compatible generic CLI or full dashboard manual submission verified. |
| 20 | Preview and project tests | PARTIAL | PASSED | Static preview, project checks and Chromium verified. Optional Vite remains skipped. |
| 21 | Persistence and restart | IMPLEMENTED | PASSED | SQLite migration, worktree recovery and restart smoke. |
| 22 | Reviewed GitHub branch delivery and history | IMPLEMENTED | FIXTURE | Account/transport fixture with real Git refs through application endpoints. Live GitHub blocked. |
| 23 | PR preparation and release workflow | PARTIAL | SKIPPED | Verified state renders a compare link. PR submission and release workflow are absent. |
| 24 | Security and credential protection | PARTIAL | PASSED | Local scope, auth, filtered changes and no-force delivery covered. OS containment and independent review remain. |
| 25 | Windows compatibility and published CI | IMPLEMENTED | BLOCKED | V3 Windows ran with launcher failures; V4 fixes and goes beyond checks in a new workflow that awaits an approved push. |
| 26 | Dashboard and WebSocket updates | IMPLEMENTED | PASSED | Chromium browser and live coordinator API/event checks. |
| 27 | Resource limits and health | IMPLEMENTED | PASSED | Disk checks, provider availability and scheduler concurrency admission. |
| 28 | Installable package and launcher | IMPLEMENTED | PASSED | Wheel startup and packaged asset verified on macOS. Windows V4 stays separately blocked. |
