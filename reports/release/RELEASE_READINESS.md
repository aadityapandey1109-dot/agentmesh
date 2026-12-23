# Release readiness

## Ready for local review

- Priority-aware task ordering and automatic matching to an idle capable worker are implemented.
- SQLite schema v5 migration and backup behavior are implemented.
- Python suite: five separate successful runs, each 23 passed and 6 skipped. Standalone store smoke checks: 15 passed. Python compile check passed. Dashboard inline JavaScript passed `node --check`.
- Skips are expected for Windows-only behavior, absent optional Vite setup/calculator fixture, and opt-in live Codex testing.
- Upstream source audit and security review are included in `reports/audit/`.

## Not release validated

- No Windows runtime test, live external provider run, dependency vulnerability scan, signed build, packaging validation, or adversarial penetration test.
- Upstream Go/Node projects were audited but not built because the matching toolchains were unavailable.
- No push, tag, release, deploy, or GitHub publication was performed.

Status: **local MVP review ready; public release not validated**.
