# Integration diagnosis

Project registration stores the local repository root. Assignment starts a worker in a separate Git worktree and branch based on the project's HEAD. The worker records a checkpoint commit and stores its hash, branch, file list and review artifact in SQLite. The original working tree remains unchanged by design.

The previous approval path changed the task and checkpoint review statuses only. It never merged or applied the checkpoint to the registered working tree. The checkpoint's commit and branch therefore remained available in the same Git repository, while the user saw no changes in the project folder. A restoration created another worktree, which also left the original folder unchanged.

V2.4 separates review from application. Integration resolves the recorded commit and base, checks the repository root and checkpoint branch, and calculates the Git diff. Apply requires approval, the recorded target branch and a clean target. Git checks and applies the binary-capable diff to the target working tree. The application records the outcome in SQLite. Repeating a successful apply returns the recorded result.

The target is deliberately left uncommitted for review and testing. The separate delivery action creates a commit only after the user selects files and confirms. A push requires its own confirmation.
