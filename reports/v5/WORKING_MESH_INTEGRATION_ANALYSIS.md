# AgentMesh V5 — repository analysis and integration plan

Date: 24 December 2026. Branch: `codex/agentmesh-v5-integration` (from V4 `af67d42`).

## Repositories analysed

| Repository | Branch | Role | License |
| --- | --- | --- | --- |
| `aadityapandey1109-dot/agentmesh` | `codex/agentmesh-v4-release-blockers` | Local-first coordinator: projects, tasks, scheduler, worktrees, checkpoints, review/apply, preview, GitHub delivery, Codex/Gemini/Ollama, dashboard, packaging | Apache-2.0 |
| `aarav-pb02/AgentMesh` | `working_mesh` | Trusted-LAN multi-device prototype: host + device connectors, participant keys/invitations/revocation, agent messaging, Git worktree guards, Codex runtime diagnostics, Antigravity ACP, rich docs and assets | Apache-2.0 |

Both use Python/FastAPI, SQLite and a React-style dashboard, but they are **different architectures**:
- V4 is a single-host coordinator with one deployment bearer token, local workers and one authoritative SQLite store (`agentmesh/`).
- `working_mesh` is a LAN host/connector system with projects, seats (participant bearer keys hashed in SQLite), a device/worker WebSocket protocol, room-scoped events and a separate connector process (`backend/`, `server/`, `connector/`, `client/`).

Do **not** merge the two databases, schedulers, task models or auth layers. Use `working_mesh` as a source of proven components and design ideas.

## What V4 already does better

- Worktree-backed task execution with versioned checkpoints, review, approval, rejection, apply and rollback.
- Project request planning, dependency gates and automatic assignment.
- Preview manager, project verification, Chromium dashboard checks.
- GitHub delivery with review plans, confirmation, remote SHA verification and delivery history.
- Codex/Gemini/Ollama adapters, scoped context, continuation contracts, handoff, resource checks.
- Wheel packaging, CI matrix, five-run test protocol and release reports.

## What `working_mesh` has that V4 lacks (ranked)

| # | Component (source) | Value | Size / risk | Decision |
| --- | --- | --- | --- | --- |
| 1 | Git hardening: `core.longpaths=true`, `core.hooksPath=NUL`, credential redaction in Git errors, short worktree directory names (`connector/workspace.py`) | High — Windows reliability and security | Small / low | **Ported now** |
| 2 | Codex runtime: resolve native `codex.exe` / npm package / Node entry without a shell; read `codex exec --help`; add `--no-subagents` only when supported; require a completed turn and final message; clear recovered intermediate errors; redacted local diagnostics under `.agentmesh/diagnostics/` (`connector/codex_runtime.py`, `connector/providers.py`) | High — fixes AM-017 class bugs and avoids a silent false success | Medium / low | **Ported now** |
| 3 | Participant identity, invitations, hashed keys, access-file download, key renewal and revocation (`backend/store.py` join/authorize/revoke, `server/credentials.py`, `docs/AUTHENTICATION.md`, `docs/participant-authentication.md`) | High for LAN/team use | Large / architectural | Deferred — needs a V4 identity model |
| 4 | Multi-device connector WebSocket protocol, registration, leases, replay cursor, heartbeats, room isolation (`connector/session.py`, `backend/api.py`, `shared/protocol.py`) | High for multi-laptop product goal | Large / architectural | Deferred — plan below |
| 5 | Agent-to-agent project mailbox at assignment boundaries (`connector/mail.py`, `send_message`, `history`) | Medium | Medium / data-model change | Deferred to P1 |
| 6 | Antigravity ACP adapter with explicit permission handling, session cancel and pipe cleanup (`connector/acp.py`, `tests/test_antigravity_acp.py`, `docs/antigravity-acp.md`) | Medium — real headless Antigravity path | Medium / needs async transport and a live CLI | Deferred |
| 7 | Single-invocation marker per assignment version (`Workspace.claim_invocation`) | Medium — duplicate execution guard | Small / scheduler coupling | Deferred; V4 has lease + version checks |
| 8 | Multi-worker profile export, connection wizard, participant access page, network view (`frontend/src/ConnectionWizard.tsx`, `ConnectorAccess.tsx`, `Network.tsx`) | Medium | Medium | Deferred with identity/LAN |
| 9 | Release privacy/secret scan and doc-link check (`scripts/check_release.py`) | Medium — release hygiene | Small / needs path allowlist for V4 reports | Deferred |
| 10 | Troubleshooting guides AM-001…AM-017 and visual assets | Medium — operator usability | Low | Reuse the relevant guides when docs are refreshed |
| 11 | Legacy `/ws` terminal chat room service (`server/app.py`, `server/rooms.py`, `client/`) | Low — separate protocol, not part of V4 | — | Do not port |

## Ported in this checkpoint (V5 start)

### 1. Git and worktree hardening — `agentmesh/worktrees.py`
Adapted from `connector/workspace.py` (Apache-2.0):
- All coordinator Git commands pass `-c core.longpaths=true` and disable repository hooks (`core.hooksPath=NUL` on Windows, `/dev/null` elsewhere).
- Git error text redacts credentials embedded in remote URLs.
- Worktree directory names use a 16-character task prefix plus a short identifier, keeping paths short on Windows. The branch keeps the full task stem.

Tests: `tests/test_working_mesh_ports.py`
- A repository `post-checkout` hook does not run during worktree creation.
- Credential-bearing Git error text is redacted.
- A long task ID still creates a short worktree directory name.

### 2. Codex runtime safety — `agentmesh/codex_runtime.py` + `agentmesh/providers.py`
Adapted from `connector/codex_runtime.py` and `connector/providers.py` (Apache-2.0):
- `resolve_codex()` follows PATH order, prefers a native `codex.exe`, searches npm hoisted/nested package layouts, then uses Node with the package entry. No `cmd.exe` or PowerShell shim parses the prompt. `AGENTMESH_CODEX_EXECUTABLE` can select an absolute native executable.
- `capabilities()` runs `codex exec --help` only; `--no-subagents` is passed only when advertised. A missing or incompatible CLI does not run a task.
- Stream validation requires a final agent message and a completed turn. An intermediate `error` event is cleared by a later `turn.completed`; `turn.failed` and nonzero exits stay failures.
- Failures write a bounded, redacted JSON diagnostic under `.agentmesh/diagnostics/codex-*.json` without prompt text or secrets. Diagnostics never follow symlinks and are not written on success.
- Provider readiness (`info()`) uses the resolved prefix for `--version` and `login status`.

Tests cover success with an intermediate error, incomplete turn, terminal failure redaction, conditional `--no-subagents`, credential filtering and executable override validation. The live Codex calculator test is re-run on Windows after this change.

### Verification on this checkpoint

All runs on the native Windows 11 host, commit `323374e`.

- New tests `tests/test_working_mesh_ports.py`: **8 passed, 0 failed** (included in the targeted run below).
- Targeted tests (`test_working_mesh_ports.py`, `test_provider_results.py`, `test_v1_acceptance.py`): **18 passed, 1 skipped** (Windows symlink fixture), 0 failed in 70.66 s (re-run on 24 December 2026).
- Full suite on native Windows 11 with Chromium and Vite fixtures: **67 passed, 5 skipped, 0 failed** in 221.78 s (was 59 passed / 5 skipped before the 8 new tests).
- Live Codex calculator task with the signed-in Codex CLI: **passed** in 79.55 s using the new executable resolution, capability probe and completed-turn validation.
- Store smoke suite (`smoke_store.py`): **15 passed, 0 failed** in 12.31 s.
- `compileall`: passed.
- Known behavior change: a Codex stream without `item.completed` (agent message) and `turn.completed` now fails with a redacted diagnostic instead of being treated as success. The old Windows fake-wrapper test only checked raw stdout and still passes, but its fake output would now be rejected by the worker.

## Staged integration plan for the deferred items

### Stage A — Identity and revocation for the existing local coordinator (no LAN)
1. Add `seats` (participant id, name, role, hashed key, digest algorithm) to the V4 store, with migration and backup.
2. Add invite creation/rotation, participant join, access-file download and key revocation endpoints. Keep the deployment bearer token for the operator.
3. Scope existing bearer checks to participant + project. Reuse `server/credentials.py` rotation pattern (stop-server check, backup, atomic `.env` rewrite, Windows ACL via `icacls`).
4. Tests: revoked key rejected, rotated invitation only affects future joins, cross-project access denied.

### Stage B — Device connectors for other computers
1. Add a V4 WebSocket endpoint `/api/projects/{id}/live` with device registration, per-device worker ownership, heartbeat and lease renewal.
2. Add a V4 connector process that reuses the V4 `worker.run_one` and `Worktrees` inside the existing protocol instead of importing `working_mesh`'s `connector/`.
3. Keep loopback/private bind restriction. TLS is a separate, required item before any nontrusted network.
4. Reuse `working_mesh` tests as behavioral references, not its database.

### Stage C — Collaboration and providers
1. Port the assignment-boundary mailbox (`connector/mail.py`) into V4 task context.
2. Port the Antigravity ACP adapter as an optional provider with explicit permission events and session cancel. Validate with a live `agy` CLI before claiming support.
3. Port `scripts/check_release.py` with a V4 allowlist for documented test paths.

## Rules kept
- One coordinator, one SQLite database, one scheduler, one task lifecycle.
- No blind repository merge; no duplicated LAN server.
- No credentials in logs, diffs or reports.
- Ported code keeps Apache-2.0 attribution in file headers.
