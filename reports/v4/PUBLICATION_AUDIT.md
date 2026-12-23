# Publication audit

The verified GitHub branch `agentmesh_combined` pointed to [V3 commit bff6ed6](https://github.com/aadityapandey1109-dot/agentmesh/commit/bff6ed679836cedfafc4313971d30200b81ec804) at the start of V4. The fetched Git tree `e62bddf6f9555b6ed0dd3ebe416cc47fe661b77c` was identical to local V3 commit `874f2473ab353b7838abca4fd2ce50e9ee2cd298`. The published change includes the V3 worker, scoped context and handoff implementation, CI workflow and all V3 reports. The working tree had no uncommitted changes.

V4 started from the published V3 commit on `codex/agentmesh-v4-release-blockers`. The V3 branch was preserved. No V4 code was pushed.

The published [Actions run 51410626848](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51410626848) completed with a failure after the prior report was written. Windows ran the integration suite and failed two launcher tests. The macOS job was cancelled without a job step summary. This audit records observed CI status rather than reproducing the earlier queued state.

The five prior upstream checkouts were inspected again and each configured remote answered a read-only default-branch query. Their commits and integration decisions are carried forward in [the MVP upstream audit](../mvp/UPSTREAM_AUDIT.md).
