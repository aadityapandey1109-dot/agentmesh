# Testing

Dependency free coordinator/worktree smoke checks:

```sh
PYTHONPATH=. python3 tests/smoke_store.py
```

Optional framework suite (after installing `.[test]`):

```sh
python -m pytest -q
```

The smoke suite currently covers SQLite scheduling, dependency transitions, concurrent single-owner claims, lease heartbeat/staleness/expiration, capability matching, checkpoint integrity and secret blocking, Git worktree preservation, subprocess bounds, cancellation, reviewer-only completion, acceptance migration, and provider command construction. It does not cover API routing, broad concurrency stress, live provider execution, UI, TLS, multi-device operation, or full recovery after coordinator restart. See [BASELINE_TEST_REPORT.md](BASELINE_TEST_REPORT.md) for actual results from this workspace.

