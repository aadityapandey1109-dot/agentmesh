# Windows verification

**Verified on a native Windows 11 host on 24 December 2026.**

Environment: Windows 11 (win32), Python 3.11.9 (project venv), Git 2.56.0.windows.2, Node 24.20.0 / npm 11.19.0, Playwright Chromium 1260, Codex CLI 0.180.0 (signed in), GitHub CLI 2.103.3 (signed in with `repo` scope), Ollama CLI installed.

## Five independent Windows runs

Each run used a new pytest process and separate temporary databases. Logs are in `reports/v4/windows-host-run-N.log` and `reports/v4/windows-host-smoke-N.log`; the summary is [windows-host-runs-summary.txt](windows-host-runs-summary.txt).

| Run | Pytest | Failed | Skipped | Pytest time | Smoke | Smoke time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 · Initial | 59 passed | 0 | 5 | 244.39 s | 15 passed | 13 s |
| 2 · Independent repeat | 59 passed | 0 | 5 | 262.01 s | 15 passed | 12 s |
| 3 · Persistence and restart | 59 passed | 0 | 5 | 243.65 s | 15 passed | 12 s |
| 4 · Failure and recovery | 59 passed | 0 | 5 | 220.63 s | 15 passed | 14 s |
| 5 · Final regression | 59 passed | 0 | 5 | 219.00 s | 15 passed | 14 s |

Test command (with `AGENTMESH_BROWSER_SMOKE=1`, `PLAYWRIGHT_BROWSER_PATH`, `AGENTMESH_VITE_CLI` and `AGENTMESH_CALCULATOR_SOURCE` set):

```sh
python -m pytest -q -rs --disable-warnings
python -m unittest discover -s tests -p smoke_store.py -v
```

The five skips are: live Gemini (opt-in), live Codex (opt-in, run separately and passed), live Ollama (opt-in), live GitHub push (opt-in, run separately and passed), and the Windows symlink-creation fixture check (privilege-dependent). Skipped tests are not counted as passed.

## Verified on the native Windows host

- **PowerShell launcher** `scripts/start-agentmesh.ps1 -Port 8123`: `/health` -> 200 with `api_version 2.6` and scheduler running; dashboard `/` -> 200; unauthenticated `/api/projects` -> 401; authenticated request -> 200. A second launcher call reported the running instance. Process-tree shutdown freed the port.
- **Wheel install outside the checkout**: `pip wheel` produced `agentmesh-0.1.0-py3-none-any.whl`; installed in a fresh venv; started on port 8124; health 200, dashboard 200, authenticated API 200.
- **SQLite persistence**, migrations, backup handle cleanup and CRLF checkpoint bytes (store smoke suite).
- **Git worktrees** with paths containing spaces and Unicode, isolated checkpoint commits, original project left clean.
- **Preview** start, stop, restart, port allocation, HTTP reachability and Vite preview shutdown; Chromium dashboard smoke.
- **Worker process cancellation**, failure detection, retry, handoff and recovery.
- **Live Codex task**: the signed-in Codex CLI edited `D:/AgentMesh/demo-project/index.html` inside an isolated worktree; review, approval, apply, preview, Chromium keyboard check and commit all passed (`1 passed in 69.52s`). Log: [live-codex-windows.log](live-codex-windows.log).
- **Live GitHub delivery**: two reviewed commits pushed through AgentMesh's own HTTP routes to a disposable private GitHub repository; both remote SHAs verified; unconfirmed publish refused. See [GITHUB_DELIVERY_VERIFICATION.md](GITHUB_DELIVERY_VERIFICATION.md).
- **Gemini** was installed in an isolated temp prefix and detected. The headless probe exited 41 because no authentication was configured. This is an external credential blocker, not a code failure.
- **Ollama** server started and returned `{"models":[]}`. No local model is installed, so live Ollama execution is blocked by the missing model.

## Hosted CI

The hosted Windows job ([run 51556874064](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064)) previously passed on `bd3e514` with 58 pytest passes, 6 skips and 15 store smoke passes, including the PowerShell launcher under paths with spaces and Unicode. Ubuntu passed; the macOS job was cancelled before runner assignment by GitHub capacity constraints.

## Remaining limits

Not covered in this checkpoint: administrator-restricted accounts, multiple drives, long-path policy stress, Windows Vite shutdown inside hosted CI, and live Gemini/Ollama execution (external prerequisites).
