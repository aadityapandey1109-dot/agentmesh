# Publication audit

The clean Cloud checkout verified `agentmesh_combined` at `bff6ed679836cedfafc4313971d30200b81ec804`, with tree `e62bddf6f9555b6ed0dd3ebe416cc47fe661b77c`. The default `main` branch was at `9224a241ec3eef6325b09a24d515a6e09841d47e`. The older local-only identifiers `874f247` and `af94caf` were absent from this checkout. The published branch contains the V3 implementation and reports, and the prior publication audit recorded that the unpublished V3 identifier had the same tree.

GitHub already contained `codex/agentmesh-v4-release-blockers` at `1e7186e`, a descendant of V3. This checkpoint continued from that branch and pushed the requested commits there. The remote V3 and default branch tips were checked again after the code pushes.

- `6a7fd9d` fixes cross-platform CI commands and adds the Linux job.
- `5c58001` adds safe project initialization, browser configuration, Vite process-tree cleanup and GitHub release-scope safeguards.
- `bd3e514` closes SQLite migration backup handles, exercises exact CRLF checkpoint content and enables the enumerated CI artifacts.

See the [branch history](https://github.com/aadityapandey1109-dot/agentmesh/commits/codex/agentmesh-v4-release-blockers/) and [CI audit](CI_VERIFICATION.md). No pull request, release or deployment was performed.
