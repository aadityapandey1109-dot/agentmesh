# Project integration

1. Start AgentMesh and connect to the coordinator. Register an existing local Git repository using its absolute root directory.
2. Create a task with a description and acceptance criteria, then assign an available worker. The worker receives the original project path, isolated working directory, branch, tracked file list and root AGENTS.md instructions when present.
3. Open the task details and select **View Changes**. Review the source commit, target branch and file list. A real provider that makes no changes fails the task.
4. Select **Approve Changes** or **Reject Changes**. Approval completes the task review. It does not update the original project.
5. Select **Apply to Project**. AgentMesh checks the target branch and working tree, applies the Git diff and records the result. Inspect the target files and Git diff.
6. Run and test the project, then use **Git Delivery** to select files and create a commit.

## Conflicts and recovery

Apply stops when the target is dirty, on a different branch, or the Git patch cannot be applied. Preserve your changes and resolve the reported conflict before retrying. AgentMesh does not reset or clean the repository. A completed integration cannot be applied twice.

If the coordinator stops during application, the integration is marked failed on restart. Inspect the target working tree and checkpoint before taking further action. Create a fresh task if the original integration cannot be safely resumed. Checkpoint branches and worktrees remain available for inspection.

Older checkpoints without a recorded base use the checkpoint commit's first parent. A moved or missing checkpoint branch requires manual investigation.
