# V4 test results

Implementation commit `02e145b`, macOS arm64, Python 3.14.7 and Chromium. The V3 local baseline before changes was 40 passed and 7 skipped. Each V4 run used a fresh pytest process and a separate store smoke process.

Commands: `AGENTMESH_BROWSER_SMOKE=1 python -m pytest -q -rs --disable-warnings` and `PYTHONPATH=. python tests/smoke_store.py`.

| Run | Purpose | Passed | Failed | Skipped | Pytest seconds | Smoke passed | Logs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | Initial | 53 | 0 | 10 | 30.97 | 15 | [pytest](run-1-pytest.log) · [smoke](run-1-smoke.log) |
| 2 | Independent repeat | 53 | 0 | 10 | 29.02 | 15 | [pytest](run-2-pytest.log) · [smoke](run-2-smoke.log) |
| 3 | Persistence and restart | 53 | 0 | 10 | 29.6 | 15 | [pytest](run-3-pytest.log) · [smoke](run-3-smoke.log) |
| 4 | Failure and recovery | 53 | 0 | 10 | 29.51 | 15 | [pytest](run-4-pytest.log) · [smoke](run-4-smoke.log) |
| 5 | Final regression | 53 | 0 | 10 | 29.78 | 15 | [pytest](run-5-pytest.log) · [smoke](run-5-smoke.log) |

## Separate live and blocked checks

- [Codex](live-codex.log) · 1 passed. A signed-in CLI added a C clear shortcut to a disposable calculator. AgentMesh checkpointed, approved, applied, previewed and committed the change. Chromium verified both addition and the new keyboard shortcut.
- [Ollama](live-ollama.log) · 1 passed. The installed qwen2.5:3b model created the expected file and an isolated checkpoint.
- [Gemini](GEMINI_LIVE_VERIFICATION.md) · Blocked. No CLI or headless credential configuration.
- [GitHub](GITHUB_DELIVERY_VERIFICATION.md) · The AgentMesh route is covered by a GitHub account/transport fixture with real local Git refs. Live authenticated delivery is blocked.
- [Windows](WINDOWS_VERIFICATION.md) · Published V3 real run had 41 passes and two launcher failures. V4 runtime requires a fresh Windows run.
- [Wheel installation](wheel-install.log) · The wheel was installed outside the source checkout. Coordinator startup, the packaged dashboard and the local bearer auth boundary passed.

Ten skips in each macOS suite: four Windows-only checks, optional Vite and legacy calculator fixtures, and four opt-in live checks (Codex, Ollama, Gemini and GitHub). Live tests are reported separately. Five framework deprecation warnings were present per run.
