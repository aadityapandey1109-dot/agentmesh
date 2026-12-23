# Architecture

AgentMesh V2.2 runs as one local coordinator process. FastAPI serves the bearer protected API and a static dashboard. SQLite stores projects, workers, task state, dependency edges, leases, checkpoints, event history, and restoration records. Project events fan out through bounded in-memory queues to authenticated WebSocket subscribers. The durable event log lets clients reconcile after reconnect.

Task claims are transactional. Each claim increments a version and issues a random lease token and deadline. Worker mutation requires a matching lease; expiry permits reassignment and a bounded retry count. Dependencies must be completed before a downstream task can become ready. A worker can submit a checkpoint and request validation, while human review controls completion.

Each worker task uses a Git worktree outside the authorized project root. Checkpoint commits use Git plumbing with a fixed AgentMesh identity and update only the worker branch reference. The persisted artifact contains a textual patch and untracked text files for review. The secret scan is heuristic. Restoration verifies a clean primary project checkout, then makes a new branch/worktree at the chosen checkpoint commit so the existing checkout is not reset.

Provider adapters invoke locally installed CLIs. They do not install providers or manage account credentials. The simulated adapter writes a deterministic fixture file for demos and local integration. AgentMesh does not merge, push, or deploy.

See [protocol contracts](docs/contracts/README.md). The runtime is single-process: WebSocket fanout is in memory and SQLite is the durable source of state. Do not run multiple coordinator instances against this design.
