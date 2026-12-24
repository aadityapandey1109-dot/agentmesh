# MVP Windows verification

Verified on a native Windows 11 host on 24 December 2026 (Python 3.11.9, Git 2.56.0.windows.2, Node 24.20.0, Chromium via Playwright, Codex CLI 0.180.0 signed in, GitHub CLI 2.103.3 signed in).

- **Five independent pytest runs** each passed **59 cases** with **5 skips** and **0 failures**. The skips are four opt-in live integrations plus one Windows symlink fixture check.
- **Five independent store smoke runs** each passed **15 cases**, including raw CRLF preservation, migration backup-handle release and cleanup without Windows file locks.
- **PowerShell launcher** `scripts/start-agentmesh.ps1 -Port 8123`: `/health` returned 200 (`api_version 2.6`, scheduler running), dashboard returned 200, unauthenticated API returned 401, authenticated API returned 200, the second launcher call detected the running instance, and forced shutdown freed the port.
- **Wheel install** outside the checkout: built `agentmesh-0.1.0-py3-none-any.whl`, installed into a fresh venv, started on port 8124, health 200, dashboard 200, authenticated API 200.
- **Git worktrees, paths with spaces and Unicode, SQLite persistence, preview start/stop, Vite preview, process cancellation** passed inside the suites.
- **Live Codex task** passed on Windows: the signed-in CLI edited `index.html` in an isolated worktree; review, approval, application, preview, Chromium check and commit succeeded (69.5 s).
- **Live GitHub delivery** passed on Windows: two reviewed commits were pushed through AgentMesh routes to a disposable private GitHub repository and both remote SHAs were verified.
- **Live Gemini** was attempted and is blocked at authentication (exit 41). **Live Ollama** is blocked because no local model is installed.

The hosted Windows and Ubuntu GitHub Actions jobs also passed on implementation `bd3e514`; see the [V4 Windows report](../v4/WINDOWS_VERIFICATION.md). Remaining limits: administrator-restricted accounts, long-path policy stress, Windows Vite shutdown under CI, and live Gemini/Ollama execution.
