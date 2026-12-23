# Worker protocol

Workers are registered under one project with a display name, provider name, and capability strings. A worker claims tasks through `POST /api/projects/{project_id}/claim` with `{worker_id, lease_seconds}` or receives one explicitly through `/assign` with `task_id`. Claim responses include `lease_token`, monotonically increasing `version`, and `lease_until`.

Every worker mutation must carry `{worker_id, lease_token, version}`. A worker renews through `POST /api/tasks/{task_id}/heartbeat`; an expired, mismatched, or superseded lease is rejected. Workers should stop provider work when renewal fails. The built in `simulated` provider writes a deterministic fixture file and needs no external account. Real adapters use their existing local CLI sign-in and do not receive coordinator credentials from AgentMesh.

Workers use isolated Git worktrees outside the project directory. They must not push, merge, deploy, access secrets, or mutate the project's primary checkout. A worker submits a checkpoint then transitions to `VALIDATING`; completion belongs to a human reviewer. The current executable worker is a polling process and handles one assignment at a time.
