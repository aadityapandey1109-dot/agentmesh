# Baseline and current test report

## Primary repository baseline

There is no application source or test suite in the primary repository, so no primary project tests could be executed. Baseline result: **not runnable; source absent**.

## Independent implementation smoke suite

Command: `PYTHONPATH=. python3 tests/smoke_store.py`

Result: **13 passed**. Coverage: dependency gating and completion unlock, stale lease rejection, heartbeat extension, concurrent single-owner claims, cyclic plan rollback, capability mismatch, Git worktree checkpoint inspection and dirty worktree preservation, checkpoint integrity, lease expiry reassignment, bounded provider subprocess output capture, cancellation after lease loss, reviewer-only completion with rejected-review retry, acceptance-column migration, blocking common secret patterns/sensitive file paths from checkpoints, and documented provider command modes.

One earlier run exposed an immediate foreign-key failure on forward dependency insertion. The implementation now inserts all task rows before dependency rows; the final run passed.

## Blocked checks

`python3 -m pytest -q` could not start because pytest is not installed. FastAPI, uvicorn and httpx are also unavailable, so API integration, browser, frontend, provider, network and full end-to-end tests have not run. An attempted GitHub clone failed with DNS resolution error; no dependencies were installed. No live provider, cross-device, recovery-after-process-crash or security penetration test has been performed.

