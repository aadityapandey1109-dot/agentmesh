# Recovery test report

- A partial provider failure left the task failed and its worktree untouched by the next execution. The continuation referenced a distinct Git snapshot. Reopening SQLite preserved the context, snapshot and attempt association.
- A handoff without confirmation was refused. After confirmation, the eligible replacement ran in another worktree and added its own change before checkpoint review. A duplicate handoff was refused.
- A moved project base blocked re-entry. The worker does not reuse or overwrite the original failed worktree.
- Automatic continuation requires an allowlisted alternate provider and a resumable snapshot. A regression case checks that no switch occurs with an empty allowlist.
- The existing coordinator restart and migration cases exercise task history, review, preview state and database backup. V5 data migrates to V6 without replacing the prior database snapshot.
- The separate pre-apply worktree remains available for inspecting the prior project commit. Windows and forced OS crash recovery beyond the local suites remain independent checks.
