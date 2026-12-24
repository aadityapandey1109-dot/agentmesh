# V4 release blockers

| Requirement | Implementation | Verification | Remaining gap |
| --- | --- | --- | --- |
| Verify published V3 | Complete | Verified | None for the published branch. Older local-only objects were absent from the Cloud checkout. |
| Run on Windows | Launcher, package and migration/checkout fixes complete | Hosted Windows passed | Independent desktops, multi-drive and long-path stress, Windows Vite shutdown and live provider runs. |
| Execute a real Gemini coding task | Sandboxed adapter, readiness details and opt-in test implemented | CLI detected; authenticated task blocked | Authorized headless account, trusted disposable worktree and eligible model. |
| Deliver from inside AgentMesh | Account access, local branch, exact review plan, confirmation, remote SHA verification, retry and history implemented | Real account and access check passed; bare-remote fixture passed | GitHub integration account cannot create the disposable remote required for an external push and receipt. |
| Check published CI | Workflow installed the Python environment, browser and dashboard, and built/tested the wheel | Windows and Ubuntu passed | macOS was cancelled before a hosted runner acquired the job. |
| Audit security and reliability | Scoped auth, filtered child environment, process shutdown and SQLite handle fixes | Local and hosted regressions passed | Independent assessment and OS containment of arbitrary project scripts. |
| Package local MVP | Runnable wheel and dashboard bundled | Installed and run outside checkout; Windows CI built the wheel and ran the launcher | Authenticated provider and delivery evidence remains a release prerequisite. |

The [MVP matrix](../mvp/REQUIREMENTS_MATRIX.md) tracks product criteria beyond these release checks.
