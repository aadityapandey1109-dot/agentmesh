# MVP requirements matrix

Verification reflects the V4 checkpoint on 24 December 2026. A passing subcase applies to the scope recorded in its row. Earlier live provider results are recorded as historical evidence.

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
| 16 | Codex execution | IMPLEMENTED | PASSED | Live on native Windows: the signed-in Codex CLI edited the calculator in an isolated worktree; review, approval, apply, preview, Chromium check and commit passed. |
| 17 | Gemini execution | IMPLEMENTED | BLOCKED | Gemini CLI 0.74.1 was installed and detected on Windows. The headless probe exited 41 because no authentication was configured; the AgentMesh task failed honestly with `execution_failed`. |
| 18 | Ollama execution | IMPLEMENTED | BLOCKED | Ollama is installed on Windows, but its server reports zero installed models. Live model execution needs a local model. |
| 19 | Generic CLI and manual contribution | PARTIAL | FIXTURE | Two real generic CLI subprocesses ran scripted tasks to build Notes. Full dashboard manual submission is incomplete. |
| 20 | Preview and project tests | PARTIAL | PASSED | Static and Vite previews, project tests, build and Chromium checks passed on native Windows. Other project launchers remain incomplete. |
| 21 | Persistence and restart | IMPLEMENTED | PASSED | SQLite migration, worktree recovery and restart smoke. |
| 22 | Reviewed GitHub branch delivery and history | IMPLEMENTED | PASSED | Live on Windows: AgentMesh routes refused an unconfirmed publish, pushed two reviewed commits to a disposable private GitHub repository, and verified both remote SHAs. |
| 23 | PR preparation and release workflow | PARTIAL | SKIPPED | Verified state renders a compare link. PR submission and release workflow are absent. |
| 24 | Security and credential protection | PARTIAL | PASSED | Bearer auth, scoped APIs, credential filtering, exact GitHub ref scope and child environment tested. Live delivery logs contained no credentials. OS containment and independent review remain. |
| 25 | Windows compatibility and published CI | IMPLEMENTED | PASSED | Native Windows 11 host passed five independent runs, the PowerShell launcher, wheel install outside the checkout, live Codex and live GitHub push. Hosted Windows and Ubuntu CI passed. |
| 26 | Dashboard and WebSocket updates | IMPLEMENTED | PASSED | Chromium browser and live coordinator API/event checks. |
| 27 | Resource limits and health | IMPLEMENTED | PASSED | Disk checks, provider availability and scheduler concurrency admission. |
| 28 | Installable package and launcher | IMPLEMENTED | PASSED | Wheel built and installed on Windows outside the checkout; host, dashboard and authenticated API responded. PowerShell launcher verified on Windows. |
