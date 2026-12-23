# Recovery test report

The repository recovery tests exercise lease expiry, explicit retry, worker lifecycle, persisted state and SQLite upgrade preservation. The local changes add schema v5 migration for task priority while retaining pre-upgrade database backup behavior. `tests/smoke_store.py` now checks that expired leases become failed before explicit retry and that legacy migration reaches version 5.

The full test suite is run five separate times; see `run-1.log` through `run-5.log`. Each successful run must show its own pass/skip counts. Windows recovery behavior was not executed on this macOS host.
