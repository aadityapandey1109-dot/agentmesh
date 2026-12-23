# Failure analysis

The first full suite run inside the restricted sandbox reported 3 failures and 2 setup errors. All five traces were `PermissionError: [Errno 1] Operation not permitted` while binding local TCP sockets for scheduler/preview tests. This was an environment permission boundary rather than an application assertion failure. Rerunning with approved localhost socket access passed.

A separate older smoke script had assertions tied to stale behavior: it expected a lease timeout to auto-reassign, schema version 2, and a plain-text simulation digest. The current implementation intentionally marks an expired lease failed pending explicit retry, uses schema v4 before this change (v5 after), and writes JSON simulation output. The smoke checks were updated to match the present contract.

The suite reports deprecation warnings from FastAPI `on_event` and Starlette's `httpx` integration. They do not fail current tests, but should be addressed in a future dependency/lifecycle cleanup.
