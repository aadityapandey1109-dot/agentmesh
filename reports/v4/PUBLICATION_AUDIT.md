# Publication audit

## Remote state verified 24 December 2026

- Repository: `aadityapandey1109-dot/agentmesh` (public).
- `agentmesh_combined` (V3): `bff6ed679836cedfafc4313971d30200b81ec804` — unchanged. The V4 development branch is a descendant of this commit.
- `main` (default): `9224a241ec3eef6325b09a24d515a6e09841d47e` — unchanged.
- `codex/agentmesh-v4-release-blockers`: advanced from `5f2deed` to **`5c4a9d1c0746c8ee5ba1e6c2b403469e4ecbffeb`**.
- Local workspace note: `D:\AgentMesh` was a stale copy of the older `main` tree (`c6995a8`) with no repository metadata. It was left untouched. V4 work was done in a fresh clone at `D:\AgentMesh\agentmesh-v4` on branch `codex/agentmesh-v4-release-blockers`.

## Commit added in this checkpoint

`5c4a9d1` — `docs: verify V4 on native Windows with live Codex and GitHub delivery`

Only report and evidence files changed. Product code is unchanged from the V4 implementation commit `bd3e514`:

- `reports/v4/WINDOWS_VERIFICATION.md`, `TEST_RESULTS.md`, `GEMINI_LIVE_VERIFICATION.md`, `GITHUB_DELIVERY_VERIFICATION.md`, `SECURITY_REVIEW.md`, `REQUIREMENTS_GAP_MATRIX.md`, `RELEASE_READINESS.md`, `FINAL_REPORT.md`
- `reports/mvp/REQUIREMENTS_MATRIX.md`, `FEATURE_STATUS.csv`, `PROGRESS.md`, `PROGRESS.json`, `PROGRESS_CHART.html`, `TEST_RESULTS.md`, `WINDOWS_VERIFICATION.md`, `FINAL_REPORT.md`, `RELEASE_READINESS.md`
- New evidence logs: `windows-host-run-{1..5}.log`, `windows-host-smoke-{1..5}.log`, `windows-host-runs-summary.txt`, `live-codex-windows.log`, `live-github-delivery-windows.log`, `gemini-live-windows.log`, `gemini-probe-windows.err.txt`

## Earlier V4 commits on the branch

- `6a7fd9d` — portable CI commands and Linux job.
- `5c58001` — safe project initialization, browser configuration, Vite process-tree cleanup, GitHub release-scope safeguards.
- `bd3e514` — SQLite migration backup handles, CRLF checkpoint content, CI artifact enumeration.
- `a3e08ec` — reviewed GitHub delivery and release verification.
- `1e7186e`, `d35ac40`, `fc59dcb`, `5f2deed` — V4 evidence and documentation checkpoints.

## CI

Commit `5c4a9d1` triggered GitHub Actions run [51603462708](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51603462708). Results are recorded in [CI_VERIFICATION.md](CI_VERIFICATION.md).

No push to `agentmesh_combined` or `main` was made. No pull request, release, tag or deployment was created.
