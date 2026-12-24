# GitHub delivery verification

**Status: live delivery from AgentMesh verified on Windows (24 December 2026).**

## Real Windows host result

The signed-in GitHub CLI account (`DikshantDuggal`, OAuth token with `repo` scope) created a disposable private repository:

`DikshantDuggal/agentmesh-disposable-delivery-1798119623`

The opt-in live test `tests/test_v4_delivery.py::test_live_github_delivery_uses_agentmesh_routes` ran against that HTTPS remote with `AGENTMESH_APPROVE_DISPOSABLE_PUSH=1` and `AGENTMESH_LIVE_GITHUB_REPO=https://github.com/DikshantDuggal/agentmesh-disposable-delivery-1798119623.git`. It used the real AgentMesh HTTP routes (`/api/projects/{id}/delivery/branch`, `/delivery/github/plan`, `/publish`), the real `GitHubDelivery` transport, the real GitHub CLI credential helper and a real Git push.

| Observation | Result |
| --- | --- |
| Account and repository access check | Passed: resolved the signed-in account, write permission and repository metadata |
| Unconfirmed publish request | Rejected with HTTP 409 (no remote write) |
| Confirmed publish | Passed: AgentMesh pushed the approved local commit |
| Remote branch ref read back | Verified through GitHub API and AgentMesh `ls-remote` |
| Delivery history | Recorded one verified receipt for the approved commit |
| Live test log | [live-github-delivery-windows.log](live-github-delivery-windows.log) — `1 passed` in 22.80 s |

Two independent confirmed runs produced two remote branches on the disposable repository. Each branch SHA was independently read from GitHub after the push:

| Remote branch | Verified remote SHA |
| --- | --- |
| `agentmesh-check-36d518964a5d` | `331a2428e5a156f210249da9aa96006181b27174` |
| `agentmesh-check-38cdf2ebbc5e` | `60334df0ef3bf00f1e390bae96537fe57cc80dfe` |

The disposable repository is private and separate from the AgentMesh repository. The production repository was not used for the push test.

## AgentMesh workflow (as implemented)

1. Install and sign in with the local GitHub CLI. AgentMesh uses the active CLI session read-only to identify the account and validate repository access. Terminal sign-in takes place outside the dashboard through the official [GitHub CLI browser login](https://cli.github.com/manual/gh_auth_login).
2. Open **Git Delivery**, create a local delivery branch, inspect/select the changes and make a reviewed commit.
3. Use **Check GitHub Access** and **Prepare GitHub Push** for a credential-free GitHub HTTPS remote. The application examines the exact local commit, checks the remote branch/base and runs a Git push dry run. It persists a plan with repository, account, branch, commit SHA and observed remote tip.
4. Confirm the reviewed plan. The backend rechecks the account and target, pushes the exact SHA using the GitHub CLI credential helper, independently reads the remote branch ref, and writes a receipt only after verification. The verified view can open GitHub's compare page to prepare a pull request.
5. If the connection drops, resume the saved plan. If the exact SHA is already on the remote, AgentMesh verifies and records it without another push. Changed account, target, branch or local SHA requires a fresh review.

## Fixture and negative-path coverage

`tests/test_v4_delivery.py` exercises the real AgentMesh endpoints, durable SQLite plans, real local Git objects and a disposable bare Git repository with a fixture transport for the GitHub identity boundary. It covers an unapproved request, project scope, repository permission failure, credential filtering, stale targets, rejection, interrupted push, repeated confirmation, external changes and restart readback. The local annotated tag stays local even if Git's configuration enables sending tags. GitHub credentials are excluded from worker and project-command environments; only the GitHub delivery subprocess receives the GitHub authentication environment.

## Earlier checkpoints

The earlier Cloud checkpoint could validate the signed-in account, repository permission and remote SHA, but could not create a disposable remote because that integration account returned HTTP 403 (`Resource not accessible by integration`). The signed-in OAuth CLI on this Windows host has repository creation scope, which removed that blocker and enabled the live push and receipt above.

The opt-in live test remains guarded by `AGENTMESH_LIVE_GITHUB_REPO` and `AGENTMESH_APPROVE_DISPOSABLE_PUSH=1`. It refuses the production AgentMesh repository.

Development-branch publication is issued separately through Git and independently verified. No pull request, release or deployment was created by AgentMesh.
