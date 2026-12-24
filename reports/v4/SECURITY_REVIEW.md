# V4 security and reliability review

| Boundary | Implemented safeguard | Remaining limitation |
| --- | --- | --- |
| Account and transport | Use GitHub CLI authentication, GitHub HTTPS host validation, matching fetch/push repository, non-interactive Git, HTTPS-only Git transport and no HTTP redirects for the delivery operation. | The operator trusts the installed CLI, system credential store and Git configuration. Live acceptance passed on Windows with the operator's own CLI session. |
| Confirmation and retries | Plans bind repository, login, branch, SHA and a remote observation. No force push. Remote readback is required for the receipt. Retry after timeout checks the same branch before any new write. | Concurrent changes outside AgentMesh can invalidate a plan. Protected branches can still reject a confirmed push, as expected. |
| Credential handling | No secret value is read from a dashboard form, stored in a plan or returned in network error detail. Credential-like commit messages, paths and added text are blocked. Diff previews use a credential filter. | Pattern matching does not detect every credential, particularly encoded or binary content. Human review still matters. |
| Local API | Inherited bearer auth and scoped WebSocket/lease checks. Plans are retrieved by project ID plus plan ID. Fixture tests reject a cross-project publish and an unconfirmed push. | Single-machine, shared local operator trust remains. |
| File and worker handling | Git worktree path checks, isolated worktrees, versioned checkpoints, retained recovery snapshots, validated Gemini model argument, and existing provider execution controls. | Full OS containment of arbitrary project scripts and trusted generic CLIs is outside this audit. |
| Installation and persistence | SQLite pre-v7 backup and old delivery history preservation were tested. Wheel contains a single packaged dashboard. | Independent security/dependency scan remains recommended before public deployment. |

Verification is a defensive source and behavior review. No independent penetration test or vulnerability scan was run in this checkpoint.

## Native Windows checkpoint (24 December 2026)

- Native Windows 11 host: PowerShell launcher, wheel install outside the checkout, SQLite persistence, Git worktrees, Unicode paths with spaces, preview start/stop, process-tree cancellation and live provider execution were exercised.
- Live GitHub delivery used the operator's GitHub CLI credential helper only inside the delivery subprocess. Worker and project-command environments exclude `GH_TOKEN`, `GITHUB_TOKEN` and related variables, as well as `AGENTMESH_TOKEN`. The live delivery test logs contained no tokens.
- Two live pushes to a private disposable repository were refused without confirmation, pushed only the exact approved commit, and recorded a receipt only after the remote SHA matched.
- The unauthenticated Gemini attempt produced `FAILED` with `execution_failed`, not a false success. No provider credentials were requested or logged.
- Earlier checkpoint findings that remain valid: project creation preserves existing paths; the GitHub transport sends only the reviewed branch ref, bypasses local push hooks, disables tag and submodule sends, requires TLS certificate verification and discards extra HTTP headers; Vite previews stop their process tree on Windows; SQLite migration backup handles are closed deterministically.
- Earlier Linux `pip-audit` after upgrading pip reported zero known vulnerabilities in the isolated wheel environment; `pip check` was clean. This was not re-run on Windows.

## Remaining risk

- Trusted local scripts and configured generic executables run with the local user's permissions. OS-level sandboxing of arbitrary project scripts is not implemented.
- App delivery relies on the operator's GitHub CLI and system credential store.
- Secret detection is pattern-based and bounded.
- Independent penetration testing and abrupt-power-loss recovery testing were not performed.
