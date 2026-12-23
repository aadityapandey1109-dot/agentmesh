# AgentMesh V4 handoff

## Delivered locally

- Preserved V3 and created `codex/agentmesh-v4-release-blockers` from published V3 commit `bff6ed6`.
- Diagnosed and addressed the Windows CI environment mismatch, added a PowerShell launch and restart test for paths containing spaces and Unicode, and prepared CI evidence artifacts.
- Added app-owned GitHub branch delivery with CLI account checks, exact commit confirmation, validation against changed targets, verified remote receipts, duplicate prevention, and retry after a network interruption.
- Added Gemini readiness details and an opt-in execution test. Packaged the dashboard inside the wheel and verified installed startup.
- Reused the existing coordinator, database, scheduler, worktrees and upstream-inspired adapters. No competing runtime or scheduler was added.

Implementation commit: `02e145b` on the separate local V4 branch. The wheel is available in the workspace outputs as `agentmesh-v4-dist/agentmesh-0.1.0-py3-none-any.whl`.

## What ran and what remains

The [test results](TEST_RESULTS.md) record five independent local runs, an actual calculator enhancement with Codex verified in Chromium, and a separate live Ollama task. The [MVP progress](../mvp/PROGRESS.md) measures implementation and verification separately.

The release decision is **BUILDABLE WITH BLOCKERS**. The next release checks are V4 Windows CI, live Gemini with authorized local credentials, and application GitHub delivery to an expressly approved disposable GitHub repository. The main V3 branch is unchanged by this work. No V4 push, pull request or release was performed.
