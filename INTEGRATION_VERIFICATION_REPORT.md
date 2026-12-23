# V2.4 verification report

## Results

The Windows backend suite passed 25 tests with the existing Vite CLI and Edge browser enabled. The dashboard smoke test passed in Edge. A separate live Codex run passed against a disposable copy of the existing calculator.

| Acceptance | Evidence |
| --- | --- |
| A — New files | A worker fixture created a stylesheet and modified the entry point. Review and application succeeded. |
| B — Existing project | Live Codex edited the existing calculator's index.html to add a C clear shortcut and update the keyboard hint. The reviewed change was applied and committed in the disposable repository. |
| C — Conflict | Independent target edits and a changed target branch blocked application. The independent file was preserved. |
| D — Preview | Static and Vite previews returned working localhost URLs. Edge checked calculator arithmetic, keyboard input, clear and division by zero. |
| E — Lifecycle | Repeated starts reused the running preview. Stop and restart succeeded for static and Vite projects. |
| F — Restart | SQLite integration state survived reopening the store. Existing coordinator restart tests passed. |
| G — Delivery | A disposable local bare remote accepted the explicitly confirmed commit and push. Remote branch comparison reported zero divergence afterward. |

The live calculator test used Codex CLI 0.180.0. Its disposable project is under .agentmesh/test-v24-live/test_live_codex_calculator0/project. The original demo-project still has its pre-existing untracked index.html and was left untouched.

## Running checks

Run the Python test suite with the project virtual environment. The Vite test requires AGENTMESH_VITE_CLI to point to an installed Vite CLI. The live Codex test requires AGENTMESH_LIVE_CODEX=1 and an authenticated CLI. Set AGENTMESH_BROWSER_SCRIPT to the absolute path of tests/calculator-browser.cjs and provide Playwright and PLAYWRIGHT_BROWSER_PATH to run the calculator browser checks.

The dashboard smoke test is tests/dashboard-smoke.cjs and requires Playwright and a Chromium browser. Browser checks use an installed Edge executable in the Windows verification run.

## Limitations

Preview browser automation in the dashboard requires Python Playwright and its Chromium installation. Abrupt coordinator termination can leave a Vite process running. Inspect it before starting another preview. Checkpoint application leaves changes uncommitted for review. GitHub delivery depends on the user's existing Git authentication and network access.
