# V4 release readiness

**BUILDABLE WITH BLOCKERS**

The V4 package builds and serves the dashboard and authenticated API when installed outside the source checkout. Five independent macOS runs each passed 53 pytest cases and all 15 smoke checks with 10 pytest skips. Chromium exercised the dashboard, and separate live Codex and Ollama tests used disposable projects.

V4 fixes the setup mismatch identified in the published V3 Windows run, but the V4 Windows job has not run. Gemini live execution lacked an installed, authenticated CLI. AgentMesh's GitHub workflow is implemented and exercised across authorization, confirmation, retries and receipt generation with a disposable bare remote and a fixture GitHub boundary. There was no live authenticated external GitHub delivery.

The [requirements matrix](REQUIREMENTS_GAP_MATRIX.md) separates implemented behavior from external verification. V4 stays on its local branch until explicitly approved for publication. No release has been made.
