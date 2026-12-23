# V3 integration architecture

The local FastAPI coordinator owns projects, plans, worker registration, assigning, leases, task state, context, worktrees, checkpoints, review, application, and delivery history. SQLite remains the authoritative store. Existing REST and WebSocket paths carry results and events. No upstream runtime is embedded.

| Inspiration | AgentMesh boundary | Runtime added |
| --- | --- | --- |
| agent-orchestrator | Provider interface, worktree-specific execution and process ownership | Gemini, Ollama and an operator-configured stdin CLI fit into the existing provider registry. |
| Multica | Keep review and assignment in one dashboard | Project inspection, full stack plan preview and delivery history use existing project state. |
| ContextForge | Reference evidence scoped to a task attempt | Git blob IDs, tracked files, approved direct dependency summaries and per-attempt snapshots are stored in AgentMesh SQLite. |
| Relay | Recover from a versioned verified snapshot | A bounded failure classification and continuation record link a failed attempt to a replacement worker in a separate Git worktree. |
| Google Agent Mesh | Keep remote infrastructure outside the release path | Existing lease protocol remains the future adapter point. The local process starts only on loopback. |

An execution-specific lease identifies the task, worker and version. Context comes from committed blobs at the execution's start commit. Secret-like paths and content are withheld. Context records are capped, and only the lease for that running attempt can write its records. The dashboard reads those records through the bearer-protected API.

Failed workers retain their worktrees. When an inspectable partial change exists, the coordinator commits it on the failed worker's branch as a continuation snapshot. That commit is separate from a valid completion checkpoint. A handoff creates a second worktree only after checking the recorded source branch, commit ancestry and original target base. The second worker must produce a new change before entering review. Automatic handoff defaults off and only considers explicitly configured, compatible alternate providers on timeout, quota/rate limit and unavailable failures.

Ollama uses the local HTTP API and receives a JSON file replacement contract. It cannot submit shell commands through that contract. Gemini uses its installed CLI in sandboxed edit mode. An operator may configure a fixed generic executable in the process environment. API callers cannot choose executable paths or supply shell arguments.

The generated full stack plan creates independent service and UI tasks followed by a verification task. Approval completes the individual execution. The generated verification task becomes eligible only after both approved checkpoints have applied. Commit the applied changes before assigning verification to a new worktree.
