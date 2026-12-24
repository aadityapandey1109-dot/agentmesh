# MVP security review

The V4 checkpoint verified local authorization, changed-target and duplicate publication guards, GitHub credential isolation for child processes, new-project path preservation, preview process teardown, and SQLite handle cleanup. Worktrees isolate Git changes. Generic workers and project scripts still require operator trust at the OS boundary.

See the [V4 security review](../v4/SECURITY_REVIEW.md) for exact coverage and remaining audit work.
