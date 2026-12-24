# GitHub delivery verification

## AgentMesh workflow

1. Install and sign in with the local GitHub CLI. AgentMesh uses the active CLI session read-only to identify the account and validate repository access. Terminal sign-in takes place outside the dashboard through the official [GitHub CLI browser login](https://cli.github.com/manual/gh_auth_login).
2. Open **Git Delivery**, create a local delivery branch, inspect/select the changes and make a reviewed commit.
3. Use **Check GitHub Access** and **Prepare GitHub Push** for a credential-free GitHub HTTPS remote. The application examines the exact local commit, checks the remote branch/base and runs a Git push dry run. It persists a plan with repository, account, branch, commit SHA and observed remote tip.
4. Confirm the reviewed plan. The backend rechecks the account and target, pushes the exact SHA using the GitHub CLI credential helper, independently reads the remote branch ref, and writes a receipt only after verification. The verified view can open GitHub's compare page to prepare a pull request.
5. If the connection drops, resume the saved plan. If the exact SHA is already on the remote, AgentMesh verifies and records it without another push. Changed account, target, branch or local SHA requires a fresh review.

## Earlier macOS checkpoint

The HTTP tests exercised the real AgentMesh endpoints, durable SQLite plans, real local Git objects and a disposable bare Git repository. The GitHub account and transport boundary was a test fixture. Tests covered an unapproved request, project scope, repository permission failure, credential filtering, stale targets, rejection, interrupted push, repeated confirmation, external changes and restart readback. The bare ref's SHA was asserted against the approved SHA, and delivery history was checked for duplicate writes.

The earlier macOS checkpoint lacked an authenticated GitHub CLI. No disposable GitHub repository, credential context or explicit V4 live-push approval was supplied. External publication of V3 through the ChatGPT GitHub connector is separate from this application feature.

The opt-in live test is guarded by `AGENTMESH_LIVE_GITHUB_REPO` and `AGENTMESH_APPROVE_DISPOSABLE_PUSH=1`. It uses an explicitly approved disposable HTTPS remote, creates a unique test branch in a disposable local project, and verifies the remote receipt through AgentMesh. The test refuses the production AgentMesh repository.

## Cloud checkpoint

The installed AgentMesh wheel exercised its authenticated HTTP access and plan routes. It resolved the signed-in GitHub CLI account, read repository write permissions, independently observed the exact remote V4 branch SHA, stored the matching plan and rejected a publish request without confirmation. Both GitHub CLI and REST repository creation were tried for the authorized private disposable fixture. GitHub returned `Resource not accessible by integration` (HTTP 403). No suitable disposable remote was present, so authenticated push and remote receipt through the app remain blocked.

The regression suite exercised confirmed publication and SHA readback against a real bare Git repository through the fixture transport. It also verified that a local annotated tag stays local even if Git's configuration enables sending tags. GitHub credentials are now excluded from worker and project-command environments. Only the GitHub delivery subprocess receives the GitHub authentication environment.

Development-branch publication was issued separately through Git and independently verified. It provides branch and CI evidence for this checkpoint.
