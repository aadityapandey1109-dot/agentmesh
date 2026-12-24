# V4 security and reliability review

| Boundary | Implemented safeguard | Remaining limitation |
| --- | --- | --- |
| Account and transport | Use GitHub CLI authentication, GitHub HTTPS host validation, matching fetch/push repository, non-interactive Git, HTTPS-only Git transport and no HTTP redirects for the delivery operation. | The operator trusts the installed CLI, system credential store and Git configuration. External authentication acceptance is pending. |
| Confirmation and retries | Plans bind repository, login, branch, SHA and a remote observation. No force push. Remote readback is required for the receipt. Retry after timeout checks the same branch before any new write. | Concurrent changes outside AgentMesh can invalidate a plan. Protected branches can still reject a confirmed push, as expected. |
| Credential handling | No secret value is read from a dashboard form, stored in a plan or returned in network error detail. Credential-like commit messages, paths and added text are blocked. Diff previews use a credential filter. | Pattern matching does not detect every credential, particularly encoded or binary content. Human review still matters. |
| Local API | Inherited bearer auth and scoped WebSocket/lease checks. Plans are retrieved by project ID plus plan ID. Fixture tests reject a cross-project publish and an unconfirmed push. | Single-machine, shared local operator trust remains. |
| File and worker handling | Git worktree path checks, isolated worktrees, versioned checkpoints, retained recovery snapshots, validated Gemini model argument, and existing provider execution controls. | Full OS containment of arbitrary project scripts and trusted generic CLIs is outside this audit. |
| Installation and persistence | SQLite pre-v7 backup and old delivery history preservation were tested. Wheel contains a single packaged dashboard. | Current Windows V4 process handling and an independent security/dependency audit are still pending. |

Verification is a defensive source and behavior review. No independent penetration test or vulnerability scan was run.

## Cloud checkpoint

- Project creation reserves a new path before Git initialization and rejects an existing path. The API and Chromium tests cover existing-file preservation and worktree-ready initialization in a path with spaces and Unicode.
- The GitHub transport sends the reviewed branch ref only, bypasses local push hooks, disables tag and submodule sends, requires HTTPS certificate verification and discards configured extra HTTP headers. Its environment keeps GitHub credentials out of provider, preview and ordinary Git subprocesses. Confirmed retries still use the saved candidate and require remote SHA readback.
- Vite previews now stop the process group on Unix and use the existing process-tree shutdown path on Windows. A Linux test reproduced an orphaned server before the fix and asserts that the old port stops responding after the fix.
- SQLite migration backup connections close deterministically. On Windows the prior connections held the original database file open until garbage collection. The checkpoint fixture verifies exact CRLF preservation.
- `pip-audit` scanned the isolated Linux wheel environment. The initial scan found advisories in the environment's bundled pip 25.0.1. After upgrading pip to 26.3.1, the scan reported zero known vulnerabilities in that environment. `pip check` confirmed dependency consistency. The scan covers published Python advisories for that installed environment.
- Trusted local scripts and configured generic executables continue to run under the local user's permissions. App delivery still relies on the operator's GitHub CLI and credential store. The filter and code review provide bounded coverage. Independent assessment, abrupt Windows parent-process loss, and authenticated remote publication remain open.
