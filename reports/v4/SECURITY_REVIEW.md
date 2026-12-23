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
