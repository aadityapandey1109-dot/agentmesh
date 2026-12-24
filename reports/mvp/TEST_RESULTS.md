# MVP test results

**Native Windows 11 checkpoint — 24 December 2026.** Five independent pytest runs each passed 59 cases with 5 skips and 0 failures; five independent store smoke runs each passed 15 cases. The skips are opt-in live provider/GitHub checks and one Windows symlink fixture check.

Separate live checks: Codex passed (real worktree edit, review, apply, preview, Chromium check, commit) and GitHub delivery through AgentMesh passed (two reviewed commits pushed to a disposable private repository with verified remote SHAs). Gemini is blocked at authentication; Ollama is blocked because no local model is installed.

The earlier Linux checkpoint also exercised the end-to-end Local Notes app with two deterministic generic CLI workers, real scheduler, worktrees, reviews, commits, Node tests, Vite preview, Chromium interaction and restart persistence. Hosted Windows and Ubuntu CI passed on `bd3e514`.

See the [V4 test results](../v4/TEST_RESULTS.md) and [Windows verification](../v4/WINDOWS_VERIFICATION.md) for logs and details.
