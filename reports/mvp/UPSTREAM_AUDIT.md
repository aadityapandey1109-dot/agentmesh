# MVP upstream audit

The five pinned upstream checkouts were inspected again and their GitHub remotes answered read-only queries during V4. The [detailed V3 upstream audit](../v3/UPSTREAM_REPOSITORY_AUDIT.md) records their source locations, language/toolchain, persistence, tests and license findings.

| Upstream | Inspected revision | License/reuse boundary |
| --- | --- | --- |
| agent-orchestrator | `e2fb529` | Apache-2.0. Adapter and worktree patterns inform the existing coordinator. |
| Multica | `eb6e63c` | Multica License; enterprise paths have separate terms. Collaboration ideas only. |
| ContextForge | `1fe2171` | MIT. Scoped context design informs AgentMesh's Git and SQLite implementation. |
| Relay | `b272286` | Apache-2.0. Continuation and recovery design informs the verified handoff. |
| Google Agent Mesh | `fc9fccb` | Apache-2.0. Distributed infrastructure stays outside the V4 runtime. |

No upstream product source was imported. Upstream builds, release compatibility and licensing of future redistribution were not revalidated in V4.
