# Windows verification

## Published V3 evidence

The [Windows job](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51410626848/job/158853541186) installed Python 3.12.10, coordinator/test dependencies and Chromium. Pytest reported **41 passed, 2 failed and 4 skipped**. The configured browser smoke ran. The store smoke step was skipped after the pytest failure.

Both failures came from the PowerShell launcher's requirement for a repository-relative `.venv\Scripts\python.exe`. The workflow installed dependencies into the runner's Python environment. The launcher exited before it could detect a running coordinator or report an incompatible one. The [job excerpt](published-windows-excerpt.log) preserves the errors and summary.

## V4 changes

- CI now creates the repository virtual environment and uses it for installation, compilation, browser setup, wheel build, pytest and the smoke script.
- The launcher probes an existing coordinator first, checks Python version, Git and the packaged dashboard before starting a new process, and accepts an explicit Python executable for an existing environment.
- The Windows-only launcher regression starts PowerShell from a path containing spaces and non-ASCII characters, serves the actual dashboard, registers a Unicode project path, and reads it after restart.
- A cross-platform Git regression checks an execution worktree and encodes a checkpoint with a Unicode filename. This passed on macOS.

**Current V4 Windows status: pending a real run.** V3 passed substantial Windows coverage, but V4 was built locally on macOS. The new workflow must run on the approved V4 branch before claiming the launcher fix and full Windows workflow are verified.
