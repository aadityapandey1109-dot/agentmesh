# MVP integration matrix

| Area | Existing AgentMesh implementation used in V4 | Current evidence |
| --- | --- | --- |
| Execution | Existing provider registry, scheduler, Git worktrees and leases | Parallel simulated and deterministic CLI acceptance. Historical live Codex and Ollama runs; current Cloud provider blockers are tracked in the test report. |
| Collaboration | Existing task and checkpoint review dashboard; new GitHub delivery review | Chromium smoke and fixture-based approval, rejection and receipt checks |
| Context | Scoped Git evidence and SQLite records | Context inspection and restart replay in local acceptance |
| Handoff | Failed worktree and verified snapshot preserved; explicit copy into a new worktree | Fixture failure, recovery, moved-base refusal and replacement execution |
| Distributed workers | Loopback-only coordinator and local authenticated worker protocol | Scoped transport tests; distributed networking out of scope for V4 |

See [upstream audit](UPSTREAM_AUDIT.md) and [requirements matrix](REQUIREMENTS_MATRIX.md).
