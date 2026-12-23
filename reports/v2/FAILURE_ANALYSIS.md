# Failure analysis

The fresh baseline passed its configured suite, but its coverage missed task plan creation changing existing task statuses, assignment eligibility reads taking place before the write reservation, equal-priority timestamp collisions, and approval without a checkpoint for the current attempt. The changes add regressions for these lifecycle defects. The first repeat batch is retained under [pre-lifecycle-fix](pre-lifecycle-fix/). The final five runs were restarted after the plan-creation fix.

The audit also found a gap between the worktree symlink policy and its path check, broad static preview file access, and coordinator-token inheritance by provider and project children. The implementation checks lexical symlinks, limits the static preview surface, and filters the token from the relevant command environments.

Optional test skips are tracked in [TEST_RESULTS.md](TEST_RESULTS.md). Framework lifecycle and test client deprecations remain visible as warnings. A skipped Windows, Vite, or calculator check does not establish failure or verification.
