# Architecture review

The static dashboard calls the FastAPI coordinator. A project is the scope for workers, dependency graphs, execution records and events. A single scheduler starts up to four assigned local workers in threads. Workers claim tasks through the store or HTTP, maintain a versioned lease, and write checkpoint records. Manual workers use the HTTP protocol and have no scheduler subprocess. SQLite stores state and event history. WebSocket notifications are in memory, and the dashboard refreshes durable state after reconnect.

## Assignment and recovery

Assignment now acquires SQLite's write reservation before reading task and worker eligibility. Manual and automatic assignment write through one helper. Automatic assignment checks project membership, dependencies, online/deleted/busy state and all required capabilities. It selects a single task per call. The priority query orders critical, high, normal then low, followed by timestamp and insertion row ID. Claim and dispatch use the same ordering. Expiry, retries, worker lifecycle and review updates serialize their state checks with writes.

Schema v5 adds the priority column and defaults existing tasks to normal. A SQLite backup is created before upgrading older databases. Execution restart reconciliation depends on lease expiration and a bounded reclaim policy. In-memory preview process IDs are not trusted across restarts.

## Git lifecycle

The worker checks out an independent branch and records its base and checkpoint commit. Integration resolves the recorded commit, verifies project and branch identity, requires an approved checkpoint and a clean target, then checks and applies the patch. The recorded target commit can be opened in a separate recovery worktree while the applied files stay available. Git delivery stages selected files literally and uses the local repository remote after confirmation. It is separate from applying a change.

## Remaining architecture boundaries

Provider adapters are a fixed registry. External manual workers have an API contract. Cross-provider continuation, provider selection after a failure, and scoped context ingestion/retrieval need separate designs. Current prompt construction includes a bounded tracked filename list and repository instructions. Checkpoint records are durable execution evidence rather than a searchable context store. Resource telemetry and browser-level reconnect testing remain open.
