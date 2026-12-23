# V3 test results

Tested implementation commit `6cd2227` on macOS arm64, Python 3.14.7, Chromium through Playwright, December 23–24, 2026 (Asia/Kolkata).

Fresh baseline before changes · 30 passed, 0 failed, 6 skipped. See [baseline log](baseline.log). The first full V3 suite passed after fixing the isolated fixture setup.

Each row is a fresh `AGENTMESH_BROWSER_SMOKE=1 python -m pytest -q -rs --disable-warnings` process followed by a fresh `PYTHONPATH=. python tests/smoke_store.py` process.

| Run | Purpose | Passed | Failed | Skipped | Pytest seconds | Smoke passed | Smoke seconds | Logs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | Initial | 40 | 0 | 7 | 25.59 | 15 | 1.703 | [pytest](run-1-pytest.log) · [smoke](run-1-smoke.log) |
| 2 | Independent repeat | 40 | 0 | 7 | 26.83 | 15 | 1.558 | [pytest](run-2-pytest.log) · [smoke](run-2-smoke.log) |
| 3 | Persistence and restart | 40 | 0 | 7 | 27.29 | 15 | 1.522 | [pytest](run-3-pytest.log) · [smoke](run-3-smoke.log) |
| 4 | Failure and recovery | 40 | 0 | 7 | 25.82 | 15 | 1.563 | [pytest](run-4-pytest.log) · [smoke](run-4-smoke.log) |
| 5 | Final regression | 40 | 0 | 7 | 25.7 | 15 | 1.519 | [pytest](run-5-pytest.log) · [smoke](run-5-smoke.log) |

Three Windows-only tests, an optional Vite case, the optional existing-calculator case, live Codex and live Ollama were skipped in each repeated suite. Live cases were tested separately against disposable projects.

- [Live Codex](live-codex.log) · 1 passed using the signed-in CLI against a disposable calculator.
- [Live Ollama](live-ollama-final.log) · 1 passed using `qwen2.5:3b` against a disposable Git repository.
- Gemini · Blocked for live execution. The command and structured result contract were checked without a Gemini CLI or credentials.
- Windows · Blocked for runtime verification. Workflow source is prepared. No completed Windows jobs were observed.
- Application GitHub delivery · Blocked on a separately authorized disposable external remote with credentials. The local bare-remote case passed.

The repeated runs cover startup, browser interactions, project planning, concurrency, dependencies, scoped context, continuation, Git review and recovery, schema migrations, static preview and authorization. The [failure analysis](FAILURE_ANALYSIS.md) records fixture and environment issues.
