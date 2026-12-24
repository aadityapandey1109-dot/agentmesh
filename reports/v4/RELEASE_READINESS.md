# V4 release readiness

**BUILDABLE WITH BLOCKERS**

The wheel installed and served the dashboard and authenticated API from outside the checkout. Five independent Linux runs each passed 56 pytest cases and 15 smoke checks. Hosted Windows and Ubuntu verification passed. AgentMesh built and reviewed a disposable full-stack Notes project using two deterministic generic CLI workers. Chromium exercised the app through its backend and the coordinator recovered its state after restart.

Live Gemini coding is blocked by headless authentication. Live GitHub access validation succeeded, but the integration account cannot create the disposable remote needed for the app's confirmed push and independent SHA receipt. The test using a bare remote exercised that path with a fixture transport. Both the signed-in Codex CLI and installed Ollama CLI needed writable runtime state outside the workspace. The expanded runtime access requests were denied. Historical live Codex and Ollama passes are preserved in the prior V4 reports.

The [requirements gap matrix](REQUIREMENTS_GAP_MATRIX.md) and [MVP progress](../mvp/PROGRESS.md) track further feature work. The development branch was pushed. No release was made.
