# AgentMesh MVP architecture

The FastAPI coordinator remains the sole owner of task scheduling, worker leases, project state, checkpoints, approval, worktree isolation and delivery. SQLite stores authoritative state. The dashboard is packaged with the backend and reads REST and project-scoped WebSocket events.

Provider adapters keep CLI and local-model details behind one interface. Workers operate on execution-specific Git worktrees. Approving a recorded checkpoint authorizes a separate application action. A verified continuation references a preserved commit and branch, and a replacement worker runs in another worktree.

For GitHub, the coordinator records a specific reviewed delivery plan and uses the operator's active CLI account. It sends the exact reviewed commit through a non-forced Git push and independently checks the remote ref before recording success.

See [V3 integration architecture](../v3/INTEGRATION_ARCHITECTURE.md) and [V4 delivery verification](../v4/GITHUB_DELIVERY_VERIFICATION.md).
