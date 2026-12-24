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

## Fresh Cloud source inspection

All five repositories were cloned for this checkpoint. Source examples below were inspected in the corresponding checkout. AgentMesh retains custody of its own scheduler, Git lifecycle, SQLite state and review decisions.

| Upstream | Fresh revision | Source boundary and reuse |
| --- | --- | --- |
| agent-orchestrator | [`d57e759`](https://github.com/OrchestratorInc/agent-orchestrator/tree/d57e759700354d6218fd408d80fece187ac75d28) | Go SQLite backend and TypeScript desktop. `backend/internal/adapters/agent/gemini/continuation.go` isolates provider session lookup and relocation, including Windows-specific paths. Continue using AgentMesh's native provider adapter and worktree manager. |
| Multica | [`c917fbc`](https://github.com/multica-ai/multica/tree/c917fbceec62f7b65716579cf8f9df8d3f0b0f03) | `apps/collab/src/ticket.ts` and its adjacent server and tests illustrate authorized collaboration. The current license places limits on hosted and commercially embedded distribution, with separate enterprise terms. Retain the native review UI and event log. |
| ContextForge | [`1fe2171`](https://github.com/ginishuh/contextforge/tree/1fe2171) | `src/retrieval/search.js` and the candidate audit modules illustrate retrieval with evidence. Preserve bounded tracked Git blobs and approved dependency summaries in AgentMesh. |
| Relay | [`b272286`](https://github.com/dbisina/relay/tree/b272286) | `packages/daemon-go/internal/worktree/worktree.go` captures and reapplies dirty snapshots alongside Git worktrees. Preserve AgentMesh's versioned continuation that verifies its base and attempt. |
| Google Agent Mesh | [`7ed05ac`](https://github.com/google/agentmesh/tree/7ed05ac63220847cb9a00ad852256288d149da1a) | `sdk/meshnet/server.go` owns network-server and credential lifecycles against a Go and SQLite node. Distributed identity and networking remain outside this local MVP. |

This pass reused architecture patterns and imported no upstream source. Upstream execution and Windows compatibility were reviewed at source level only. The [integration matrix](INTEGRATION_MATRIX.md) identifies where these boundaries appear in the product.
