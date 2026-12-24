# V4 test results

Checkpoint tested on a **native Windows 11 host** on 24 December 2026. Environment: Python 3.11.9, Git 2.56.0.windows.2, Node 24.20.0 / npm 11.19.0, Playwright Chromium 1260, Codex CLI 0.180.0 (signed in), GitHub CLI 2.103.3 (signed in), Ollama CLI installed (no local model).

Every run used a new pytest process, independent SQLite databases and fixture Git repositories. Each store smoke suite ran in a separate process. Logs: `reports/v4/windows-host-run-{1..5}.log`, `reports/v4/windows-host-smoke-{1..5}.log`, [summary](windows-host-runs-summary.txt).

| Run | Result | Failed | Skipped | Pytest time | Smoke passed | Smoke time |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 · Initial | 59 passed | 0 | 5 | 244.39 s | 15 | 13 s |
| 2 · Independent repeat | 59 passed | 0 | 5 | 262.01 s | 15 | 12 s |
| 3 · Persistence and restart | 59 passed | 0 | 5 | 243.65 s | 15 | 12 s |
| 4 · Failure and recovery | 59 passed | 0 | 5 | 220.63 s | 15 | 14 s |
| 5 · Final regression | 59 passed | 0 | 5 | 219.00 s | 15 | 14 s |

Test commands (with `AGENTMESH_BROWSER_SMOKE=1`, `PLAYWRIGHT_BROWSER_PATH`, `AGENTMESH_VITE_CLI=D:/AgentMesh/frontend/node_modules/vite/bin/vite.js`, `AGENTMESH_CALCULATOR_SOURCE=D:/AgentMesh/demo-project/index.html`):

```sh
python -m pytest -q -rs --disable-warnings
python -m unittest discover -s tests -p smoke_store.py -v
```

The five skips (not counted as passes): live Gemini, live Codex, live Ollama, live GitHub push (each opt-in and run separately below where possible), and a Windows symlink-creation fixture check (privilege-dependent).

## Separate live and platform checks

| Check | Result | Evidence |
| --- | --- | --- |
| Live Codex coding task on Windows | **PASSED** | Signed-in Codex CLI edited the calculator in an isolated worktree; review, approval, apply, preview, Chromium check and commit passed (`1 passed in 69.52s`). [Log](live-codex-windows.log) |
| Live GitHub delivery from AgentMesh on Windows | **PASSED** | Two reviewed commits pushed through AgentMesh routes to disposable private repo `DikshantDuggal/agentmesh-disposable-delivery-1798119623`; remote SHAs `331a2428...` and `60334df0...` independently verified; unconfirmed publish refused. [Report](GITHUB_DELIVERY_VERIFICATION.md), [log](live-github-delivery-windows.log) |
| Live Gemini coding task | **BLOCKED** | CLI 0.74.1 installed and detected; headless probe exited 41 (no authentication configured); AgentMesh task failed honestly with `execution_failed`. [Report](GEMINI_LIVE_VERIFICATION.md), [log](gemini-live-windows.log) |
| Live Ollama coding task | **BLOCKED** | Server started; `GET /api/tags` returned `{"models":[]}`. No local model installed. |
| PowerShell launcher | **PASSED** | Health 200 (`api_version 2.6`), dashboard 200, unauthenticated API 401, authenticated API 200, duplicate-launch detection, clean shutdown. |
| Wheel build and install outside checkout | **PASSED** | `agentmesh-0.1.0-py3-none-any.whl` installed in a fresh venv; health/dashboard/auth API 200 on port 8124. |
| Hosted CI (previous checkpoint `bd3e514`) | Windows + Ubuntu **PASSED** | 58/6 skipped and 54/10 skipped pytest; 15 store smoke each. macOS job cancelled by GitHub capacity. |
| Prior Linux five-run checkpoint (`bd3e514`) | **PASSED** | 56 passed, 8 skipped, 15 smoke each run. |

## End-to-end project (earlier Linux checkpoint, unchanged)

The coordinator initialized a Git project called Local Notes in a path containing spaces and Unicode. The API expanded the request into frontend, backend and dependency-gated verification tasks. Two deterministic generic CLI subprocesses overlapped in separate worktrees. A rejected checkpoint, fresh attempt, approval, individual commits, a failed prerequisite verification, retry, Node tests, Vite preview, Chromium note submission and restart persistence were exercised. The generic CLI workers are fixture-driven; the scheduler, worktrees, filesystem changes, reviews, commits, tests, preview and restart are real.

## Summary of status

- Live Codex on native Windows: **verified**.
- Live GitHub delivery from AgentMesh: **verified**.
- Live Gemini: **blocked on authentication** (external credential).
- Live Ollama: **blocked on missing local model** (external dependency).
- PR submission inside AgentMesh: **not implemented** (compare link provided).
