# Troubleshooting

- **API reports that `AGENTMESH_TOKEN` is not set:** export a non-empty local bearer token and restart.
- **Project creation returns 422:** the root must already exist and be a directory.
- **Task claim returns no task:** required capabilities may not match, or dependencies may still be incomplete.
- **Transition returns 409:** the lease may be expired/stale or the state transition is invalid. Refresh assignment state before retrying.
- **Git worktree cleanup refuses:** the worktree contains changes. Preserve it and inspect/checkpoint the diff before cleanup.
- **FastAPI tests cannot import:** install `.[test]` in an environment with package access. Framework integration has not been verified in the current workspace.

