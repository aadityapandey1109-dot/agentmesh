# MVP requirements matrix

Verification reflects this checkpoint. A passing subcase applies to the scope recorded in its row. Earlier live provider results are recorded as historical evidence.

| # | Requirement | Implementation | Verification | Scope |
| --- | --- | --- | --- | --- |
| 1 | Project registration and inspection | IMPLEMENTED | PASSED | API, browser and disposable Git project. |
| 2 | Project creation and project-specific settings | PARTIAL | PASSED | Dashboard and API initialize a new Git project or preserve an existing directory. Project-specific environment settings remain partial. |
| 3 | Worker registration and lifecycle | PARTIAL | PASSED | Registration, leases, assignment and restart pass. Provider readiness and worker health/history are only partially represented. |
| 4 | Task creation and priorities | IMPLEMENTED | PASSED | Store and dashboard/API acceptance. |
| 5 | Natural-language task decomposition | PARTIAL | PASSED | Working full stack request template; open-ended decomposition is outside this checkpoint. |
| 6 | Dependency scheduling | IMPLEMENTED | PASSED | Prerequisite approval, application and verification gating. |
| 7 | Automatic and manual assignment | IMPLEMENTED | PASSED | Capability and priority ordering and concurrency tests. |
| 8 | Concurrent execution and isolated worktrees | IMPLEMENTED | PASSED | Simulated and deterministic external CLI workers ran concurrently in isolated worktrees. |
| 9 | Execution logs and checkpoints | IMPLEMENTED | PASSED | Versioned checkpoints, event history and task UI. |
| 10 | Review and approval | IMPLEMENTED | PASSED | Exact current attempt and checkpoint; rejection and approval tested. |
| 11 | Integration and rollback | IMPLEMENTED | PASSED | Clean target checks, conflict handling and pre-apply recovery worktree. |
| 12 | Selective application and change requests | PARTIAL | PASSED | Full checkpoint review tested; selective commit staging exists, but selective checkpoint application and threaded change requests remain. |
| 13 | Scoped context | IMPLEMENTED | PASSED | Tracked Git blob context, approved evidence and per-attempt inspection. |
| 14 | Persistent project decisions and history search | PARTIAL | PASSED | Attempts and context persist; editable project decisions and search are incomplete. |
| 15 | Provider handoff and retry | IMPLEMENTED | FIXTURE | Explicit handoff uses a verified Git snapshot; external outage and provider failover were exercised with fixtures. |
| 16 | Codex execution | IMPLEMENTED | BLOCKED | Historical live pass. Current signed-in CLI failed to initialize because its Cloud runtime could not write its state directory. |
| 17 | Gemini execution | IMPLEMENTED | BLOCKED | Gemini CLI 0.74.1 was detected; the headless probe required authentication before a coding task could succeed. |
| 18 | Ollama execution | IMPLEMENTED | BLOCKED | Historical live local model pass. Ollama 0.40.25 installed; the server key could not be created in the read-only home directory. |
| 19 | Generic CLI and manual contribution | PARTIAL | FIXTURE | Two real generic CLI subprocesses ran scripted tasks to build Notes. Full dashboard manual submission is incomplete. |
| 20 | Preview and project tests | PARTIAL | PASSED | Static and Vite previews, project tests, build and Chromium checks passed. Other project launchers remain incomplete. |
| 21 | Persistence and restart | IMPLEMENTED | PASSED | SQLite migration, worktree recovery and restart smoke. |
| 22 | Reviewed GitHub branch delivery and history | IMPLEMENTED | FIXTURE | Live GitHub identity and repository access passed. Confirmed push and receipt used a bare remote fixture; disposable GitHub creation returned HTTP 403. |
| 23 | PR preparation and release workflow | PARTIAL | SKIPPED | Verified state renders a compare link. PR submission and release workflow are absent. |
| 24 | Security and credential protection | PARTIAL | PASSED | Bearer auth, scoped APIs, credential filtering, exact GitHub ref scope and child environment tested. OS containment and independent review remain. |
| 25 | Windows compatibility and published CI | IMPLEMENTED | PASSED | Hosted Windows and Ubuntu passed. Physical Windows and Windows Vite shutdown coverage remain open. |
| 26 | Dashboard and WebSocket updates | IMPLEMENTED | PASSED | Chromium browser and live coordinator API/event checks. |
| 27 | Resource limits and health | IMPLEMENTED | PASSED | Disk checks, provider availability and scheduler concurrency admission. |
| 28 | Installable package and launcher | IMPLEMENTED | PASSED | Installed wheel served dashboard and authenticated API on Linux. Hosted Windows built the wheel and exercised PowerShell startup. |
