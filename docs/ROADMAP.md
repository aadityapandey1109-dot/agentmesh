# Roadmap

## V2.2 single machine

- SQLite task and checkpoint persistence with migration from schema v1.
- Local bearer token API and dashboard; project scoped in-memory WebSocket events.
- Isolated polling workers, explicit leases, simulated provider, and local CLI adapters.
- Human checkpoint and task review plus separate worktree restoration.

## Next work

- Run the complete optional API suite in a supported Python environment and browser interaction checks.
- Validate provider CLI invocation against current installed versions with disposable repositories.
- Add restart recovery tests for worker leases and frontend stream reconciliation.
- Improve checkpoint review diffs for binary files and artifact comparison.
- Package a local installer and add accessibility review.

LAN access, device enrollment, TLS, and multi-device orchestration are outside the V2.2 target.
