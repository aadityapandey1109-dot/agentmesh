# Hackathon workflow

1. Install AgentMesh and set a local coordinator token as described in [INSTALLATION.md](../INSTALLATION.md).
2. Open `http://127.0.0.1:8000`, enter the token, and create a project for an existing local Git repository.
3. Register the built in simulated worker first to verify the full local workflow without provider credentials. Start it using `python -m agentmesh.worker --project PROJECT_ID --worker WORKER_ID --provider simulated --repository /path/to/repo --worktrees /path/outside/repo --once`.
4. Create a small task with clear acceptance criteria. Assign or let the worker poll for it. Inspect and review the checkpoint before approving the task.
5. If you need to restore a checkpoint, preview it first. Confirmation creates a separate branch and worktree; inspect that worktree before deciding whether to integrate its changes.

Keep all work local. AgentMesh does not merge, push, or deploy worker changes.
