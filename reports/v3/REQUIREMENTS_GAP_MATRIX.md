# V3 requirements gap matrix

This matrix maps the prior requirements and V3 priorities to observable acceptance criteria. Scoped execution is not the same as full acceptance.

| ID | Priority | Criterion | Status | Evidence and remaining scope |
| --- | --- | --- | --- | --- |
| 01 | P0 | Launch on macOS and reach the authenticated dashboard | VERIFIED | Coordinator subprocess and Chromium browser smoke. |
| 02 | P0 | Current Windows runtime and clean startup | BLOCKED | PowerShell checks and CI workflow prepared. No Windows host or completed Windows CI run. |
| 03 | P0 | Register and inspect a project without modifying it | VERIFIED | Inventory API and browser control exercise the Git branch, tracked languages and fixtures. |
| 04 | P0 | Preserve existing tasks and prevent duplicate assignment | VERIFIED | V1 concurrency and lifecycle acceptance suite, rerun in V3. |
| 05 | P0 | Persist and recover coordinator state across restart | VERIFIED | SQLite migration, task state, pre-apply restoration and continuation reopen tests. |
| 06 | P0 | Review the exact completed execution and checkpoint | VERIFIED | Current attempt tests and review checkpoint match on the apply path. |
| 07 | P0 | Apply approved Git changes and retain a pre-apply recovery snapshot | VERIFIED | Integration, conflict, rollback and concurrent worktree acceptance cases. |
| 08 | P0 | Bound credential paths and authenticate local APIs | VERIFIED | Authenticated REST/WebSocket, no remote worker URI, scoped context and child environment tests. |
| 09 | P0 | Verify all execution backends under OS sandbox and dependency security review | PARTIAL | Local guards and editing checks pass. Project and generic commands remain trusted, with no independent threat or dependency scan. |
| 10 | P0 | Exercise authenticated AgentMesh delivery against GitHub | BLOCKED | Bare remote fixture verifies delivery and explicit confirmation. No authorized disposable GitHub application delivery fixture. |
| 11 | P0 | Record confirmed Git delivery with durable history | VERIFIED | Local commit/push acceptance tests show history only after successful operations. |
| 12 | P1 | Run a real Codex worker and review its output | VERIFIED | Separate live calculator test passed on the tested implementation. |
| 13 | P1 | Run a real Gemini coding worker | BLOCKED | Sandboxed adapter and JSON contract checked. Gemini executable and headless credentials unavailable. |
| 14 | P1 | Run a real local Ollama worker through checkpoint generation | VERIFIED | Installed qwen2.5:3b model wrote marker.txt in a disposable project on the tested implementation. |
| 15 | P1 | Accept an operator-configured generic CLI safely | PARTIAL | Fixed executable and stdin contract implemented. A separate live compatible generic CLI was not configured. |
| 16 | P1 | Execute parallel deterministic simulations in isolated worktrees | VERIFIED | Two independent tasks overlap via a barrier, using different worktrees. |
| 17 | P1 | Complete a manual contribution from the dashboard | PARTIAL | Manual registration, leases and checkpoint APIs work. Dashboard submission remains incomplete. |
| 18 | P1 | Plan a full stack request and gate verification on applied prerequisites | VERIFIED | Dashboard plan preview and API test for approval, prerequisite application, commit and dependency release. |
| 19 | P1 | Compose a scoped and inspectable context record per attempt | VERIFIED | Bounded tracked blob retrieval, checkpoint summaries, and durable read API exercised with a disposable repository. |
| 20 | P1 | Project-wide persistent decisions and context search | PARTIAL | Attempt evidence and approved related summaries persist. No editable decision knowledge base, vector search or ContextForge runtime. |
| 21 | P1 | Resume a failed execution through a verified snapshot | VERIFIED | Failure, confirmed resume, duplicate prevention, moved-base rejection and preservation of both worktrees pass. |
| 22 | P1 | Gate automatic fallback on explicit provider authorization | VERIFIED | Fixture tests show an empty allowlist prevents switching and an eligible allowed alternate receives a verified continuation. |
| 23 | P1 | Exercise live external provider quota/outage fallback | MOCKED | Normalized classifications and fallback are exercised with fixture failures. No live provider outage was induced. |
| 24 | P1 | Show provider availability and worker lifecycle | PARTIAL | Provider health shows configuration and availability. Per-worker model, language/category profile and richer health history remain. |
| 25 | P1 | Show resource measurements and guard dispatch | VERIFIED | Resource API, live browser control and disk admission warnings. Optional psutil exposes RAM. |
| 26 | P1 | Measure and display provider usage and cost | PARTIAL | Real usage is preserved when provided. Prices, attribution and per-provider cost dashboard remain. |
| 27 | P1 | Review, reject, and request additional work with selective acceptance | PARTIAL | Exact checkpoint approval/rejection is verified. Selective patch application and threaded review remain. |
| 28 | P2 | Verify Chromium dashboard controls and local static preview | VERIFIED | Five live Chromium suites exercised the planner, inspection, resource panel and static preview. |
| 29 | P2 | Verify Vite project startup and termination | BLOCKED | Optional Vite fixture was not configured; static preview and process checks were separate. |
| 30 | P2 | Searchable execution history and advanced dependency UI | PARTIAL | Event/result history and task prerequisites are available. No cross-attempt search or graph editor. |
| 31 | P2 | Prepare PRs/releases and display GitHub CI in the dashboard | MISSING | No in-app PR or release submission/draft workflow or CI status dashboard. |
| 32 | P2 | Configuration import/export and backup restore UX | MISSING | Automatic DB backups exist, but there is no import/export or database recovery UI. |
| 33 | P3 | Remote distributed workers, node identity and networking | MISSING | Deferred by the local-first release scope. |
