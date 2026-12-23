# AgentMesh V1 baseline audit

The requested GitHub branch, `origin/agentmesh_combined`, was fetched at `7ca2ce09cd225d0d1909fd0ee0e8b9e3e8c417f0`. Its latest commit updates README setup examples. The local `agentmesh_combined` branch started at `8bfd1de` with a clean working tree. Previous GitHub connector commits used different metadata, so the local and remote commit IDs differ. `git diff --exit-code HEAD origin/agentmesh_combined` confirmed identical file contents and `git log --left-right --cherry-mark` matched all three patches above their common base, `0d77d86`. The audit continued in the existing checkout.

The published priority change is `ba20002` and its local counterpart is `4e5961c`. Both add schema v5 priority storage, high-first ordering, a capability filter, a project API endpoint and the dashboard button. The fresh baseline produced **23 passed, 6 skipped and 5 warnings** before any source changes. The six skips cover Windows, an opt-in live provider and unavailable optional Vite and calculator fixtures.

## Discrepancies found

| Earlier claim or gap | Current evidence |
| --- | --- |
| Architecture says push and application are absent | Reviewed application, local commits, ordinary confirmed push and preview have existed since `0d77d86`. Application delivery tests use a disposable bare remote. |
| Provider compatibility says simulation is absent and describes a previously blocked live run | Simulation is implemented. The Windows integration report records a historical live pass. A fresh macOS live result is tracked separately. |
| Older requirements JSON says manual workers and local verification are missing | API manual registration/leases, simulated workers, FastAPI tests and static preview are implemented. |
| Older progress shows 21/58 verified | The older outputs snapshot measures different requirement units against older code. The new progress file uses the 29 current audit areas and counts only those with fresh evidence. |
| Prior task assignment coverage verifies basic priority and a busy worker | Manual assignment and auto-assignment could read eligibility before acquiring a write lock. Equal timestamps lacked an explicit tie-break. The new suites exercise contention, migration and restart. |
| Baseline lifecycle tests only create one plan per project | Creating another plan could reset existing running, cancelled, or completed tasks. A new regression check verifies existing status and lease preservation. |
| Earlier recovery notes generalize all expired leases to failed | An unstarted assignment can be reclaimed by the same available worker for a bounded number of attempts. Interrupted running work fails and needs explicit retry. |

Reviewed architecture, provider compatibility, integration verification, prior upstream/reuse, security and release reports, and the older `reports/progress/requirements.json` and `PROGRESS.json` in the previous outputs snapshot. Reports are treated as historical evidence unless backed by current source and a fresh check.
