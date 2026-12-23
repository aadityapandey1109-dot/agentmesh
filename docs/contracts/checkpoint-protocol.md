# Checkpoint protocol

A checkpoint retains a JSON artifact containing the recoverable textual patch and untracked text files, a SHA-256 digest, task and project IDs, branch and commit ID, changed paths, summary, parent checkpoint, review status, and timestamp. Artifacts are capped and checked against common credential patterns before persistence. This is heuristic protection and does not guarantee all secrets are detected.

Task checkpoints are created by a worker while it owns the task lease. Manual checkpoints can be registered through the project endpoint. Checkpoints are immutable snapshots; review records are append only. A reviewer can inspect a checkpoint and approve or reject it. Task completion review is a separate task level action.

Restoration preview requires the project's primary checkout to be clean and the commit to exist. Confirmed restoration creates a new branch and worktree under `AGENTMESH_WORKTREES`; it does not reset or overwrite the project checkout. The restoration record stores the branch and path for later operator use.
