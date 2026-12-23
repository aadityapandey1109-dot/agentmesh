# Fresh test results

macOS, Python 3.14.7. Each run started a new pytest process and a separate smoke process.

| Run | Pytest passed | Failed | Skipped | Smoke passed | Logs |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 30 | 0 | 6 | 15 | [pytest](run-1-pytest.log) · [smoke](run-1-smoke.log) |
| 2 | 30 | 0 | 6 | 15 | [pytest](run-2-pytest.log) · [smoke](run-2-smoke.log) |
| 3 | 30 | 0 | 6 | 15 | [pytest](run-3-pytest.log) · [smoke](run-3-smoke.log) |
| 4 | 30 | 0 | 6 | 15 | [pytest](run-4-pytest.log) · [smoke](run-4-smoke.log) |
| 5 | 30 | 0 | 6 | 15 | [pytest](run-5-pytest.log) · [smoke](run-5-smoke.log) |

Fresh baseline before edits · 23 passed, 0 failed, 6 skipped. Python compile, dashboard JavaScript syntax, and Git whitespace checks passed.

## Separate live and optional checks

The [first live Codex run](live-codex.log) passed using the existing signed-in CLI and a disposable calculator.
The [final live Codex run](live-codex-final.log) passed.

The six skips in each main suite comprise three Windows checks, optional Vite preview, the optional existing-calculator case and the opt-in live Codex case. The opt-in case ran separately. Gemini and Ollama execution have no AgentMesh adapter and have no runtime test. Browser UI, ContextForge and Relay were untested in this pass. Context and handoff have no end-to-end suites to repeat.

## Acceptance workflow

The simulator ran two tasks concurrently, generated isolated checkpoints and diffs, released a dependent task after approval, recovered from a requested failure with an explicit retry, tested and served the disposable project, rejected and applied separate changes, created a pre-apply recovery snapshot, and verified SQLite history after coordinator restart.
