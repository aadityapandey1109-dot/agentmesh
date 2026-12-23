# Architecture

## Current scope

The coordinator is a Python package. FastAPI provides a bearer-token protected local API, and SQLite stores durable state. A project root must exist before project creation. Tasks have named dependencies and required capabilities; workers can claim only ready tasks they support.

Each claim increments the task version and creates a random lease token and deadline. State changes require all three values to match. A later claim checks expired assignments and either returns them to `READY` or marks them `FAILED` after three claims. Stale workers therefore cannot mutate a reassigned task. Workers cannot mark tasks completed; only the authenticated coordinator review endpoint can approve or reject a task in `VALIDATING`.

The Git worktree manager creates a unique branch and directory for each task version. It refuses cleanup of worktrees with changes. Inspection returns the diff, untracked text artifacts, file names, branch, base commit and an integrity digest. Binary artifacts, size policy, checkout import and restoration still need implementation.

## Planned boundaries

1. API and coordinator state: `agentmesh/api.py`, `agentmesh/store.py`.
2. Worker/provider adapters: not yet implemented.
3. Git isolation and checkpoint artifacts: `agentmesh/worktrees.py` (inspection only).
4. Dashboard and realtime updates: not yet implemented. Review is available through the authenticated API only.
5. Authenticated remote device protocol: not yet implemented.

SQLite is suitable for a single coordinator process at this stage. A schema version 1 migration adds task acceptance criteria, but a general migration framework, WebSockets, TLS, enrollment, human approvals UI and production network use require more work and tests.

