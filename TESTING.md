# Testing

Dependency free smoke checks:

```sh
PYTHONPATH=. python3 tests/smoke_store.py
```

Optional API suite after installing `.[test]`:

```sh
python -m pytest -q
```

Current smoke coverage includes SQLite migration and scheduling, dependencies, concurrent claims, lease heartbeat and expiration, task review, checkpoint integrity and secret blocking, provider process bounds and cancellation, and Git worktree preservation. The API suite requires FastAPI, Pydantic, and httpx. Live provider tasks and browser automation need a suitable local installation and are not implied by the smoke checks.

No LAN, multi-device, deployment, or external merge workflow is part of V2.2.
