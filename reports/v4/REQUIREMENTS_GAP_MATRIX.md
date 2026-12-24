# V4 release blockers

| Requirement | Implementation | Verification | Remaining gap |
| --- | --- | --- | --- |
| Verify published V3 | Complete | Verified | None for the published branch. Older local-only objects were absent from the Cloud checkout. |
| Run on Windows | Launcher, package and migration/checkout fixes complete | Native Windows 11 host passed five independent runs, PowerShell launcher, wheel install, live Codex and live GitHub push; hosted Windows passed | Administrator-restricted accounts, multi-drive and long-path stress, Windows Vite shutdown under CI. |
| Execute a real Codex coding task | Codex adapter complete | Live on native Windows: worktree edit, review, apply, preview and commit passed | None for the tested task. |
| Execute a real Gemini coding task | Sandboxed adapter, readiness details and opt-in test implemented | CLI 0.74.1 installed and detected on Windows; headless probe exited 41; AgentMesh failed honestly | Authorized headless account and eligible model. |
| Execute a real Ollama coding task | Ollama adapter complete | Ollama server reachable; `GET /api/tags` returned zero installed models | Install a local model and set `AGENTMESH_OLLAMA_MODEL`. |
| Deliver from inside AgentMesh | Account access, local branch, exact review plan, confirmation, remote SHA verification, retry and history implemented | Live on Windows: two reviewed commits pushed through AgentMesh routes to a disposable private GitHub repository; both remote SHAs verified; unconfirmed publish refused | PR submission workflow is not implemented (compare link is provided). |
| Check published CI | Workflow installs Python, browser and dashboard, and builds/tests the wheel | Windows and Ubuntu passed on `bd3e514`; macOS runner was cancelled by hosted capacity | Re-run on the new checkpoint commit. |
| Audit security and reliability | Scoped auth, filtered child environment, process shutdown and SQLite handle fixes | Local, native Windows and hosted regressions passed; live delivery logs contained no credentials | Independent assessment and OS containment of arbitrary project scripts. |
| Package local MVP | Runnable wheel and dashboard bundled | Built and installed on Windows outside the checkout; host, dashboard and auth API verified | Live Gemini authentication and an installed Ollama model remain external prerequisites. |

The [MVP matrix](../mvp/REQUIREMENTS_MATRIX.md) tracks product criteria beyond these release checks.
