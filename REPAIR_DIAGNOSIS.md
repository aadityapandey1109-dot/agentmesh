# V2.3 repair diagnosis

## Confirmed causes

- The assignment endpoint calls `Store.claim`, which changes a task to ASSIGNED and creates a lease. The separate worker only claims READY tasks, so it cannot pick up the assignment.
- No application-lifetime scheduler launches the existing worker execution path. Registration only inserts a database row.
- The worker DELETE route only deactivates a row. There are no corresponding online, detail or update operations.
- Lease expiration is checked during a claim, so abandoned work can remain visible indefinitely when no worker claims.
- Worker status is derived only from an online flag. It does not distinguish assigned or running work.

## Pipeline and repair

Dashboard assignment → API → SQLite assignment → scheduler → worker claim → existing execution and checkpoint path → SQLite events → WebSocket → dashboard refresh.

The repair separates assignment from claim, adds a local application-lifetime scheduler and persists worker availability. Worker history remains in SQLite. Existing dependency ordering, manual review, Git worktrees, checkpoint records and the static dashboard remain in use.

Affected areas include the store, API, worker, scheduler, dashboard, startup script, tests and documentation. Existing data requires an additive migration. Real provider availability still depends on the locally installed CLI.
