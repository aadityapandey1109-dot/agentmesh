# AgentMesh V4 checkpoint

**BUILDABLE WITH BLOCKERS**

The implementation is on the [V4 branch](https://github.com/aadityapandey1109-dot/agentmesh/tree/codex/agentmesh-v4-release-blockers). The [publication audit](PUBLICATION_AUDIT.md) identifies the commits and verified V3 and default branch refs. The implementation tested in this report is `bd3e514`.

## Completed

- Added safe Git project creation through the dashboard and API. Existing directories are preserved.
- Fixed Vite process-tree shutdown, Chromium discovery, Windows SQLite backup handle cleanup, checkpoint newline coverage and CI evidence uploads.
- Limited GitHub publication to the approved branch and kept coordinator GitHub credentials out of worker and project-command environments.
- Independently ran five Linux suites with Chromium, Vite and a disposable calculator, and verified the installed package outside the checkout. Windows and Ubuntu GitHub jobs passed.
- Used AgentMesh to build and verify a full-stack Notes application with two deterministic generic CLI workers. Reviewed, rejected, retried and applied real Git changes. The final app passed its tests and Chromium interaction, and coordinator state survived restart.

## Remaining

- Live Gemini needs authorized headless authentication and an eligible model.
- End-to-end authenticated push from AgentMesh needs a disposable GitHub repository writable by its CLI session. The installed app verified the authenticated account, repository permissions and remote SHA, and refused an unconfirmed publish.
- The current Cloud runtime blocked live execution with Codex and Ollama. Both officially installed CLIs failed at read-only runtime state directories, and expanded runtime access was denied. Provider evidence and open engineering criteria are tracked in the [MVP requirements matrix](../mvp/REQUIREMENTS_MATRIX.md).
- [CI verification](CI_VERIFICATION.md) records operating-system coverage. The [security review](SECURITY_REVIEW.md) lists the remaining containment and independent audit work.

Use [test results](TEST_RESULTS.md) for evidence, [release readiness](RELEASE_READINESS.md) for the decision, and [MVP progress](../mvp/PROGRESS.md) for the next checkpoint. No pull request or release was created.
