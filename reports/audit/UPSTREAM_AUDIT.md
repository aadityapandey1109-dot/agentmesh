# Upstream audit and reuse decision

Audit date: 2026-12-23. Sources were shallow clones at the recorded commits. No upstream source was copied into the AgentMesh product.

| Repository | Revision | License finding | Relevant design | Decision |
|---|---|---|---|---|
| agent-orchestrator | `e2fb529b117370b7a893290ebc88a837ea7628c9` | Apache-2.0 | Git worktree lifecycle, SQLite, sessions and provider integrations; Go/Electron/TypeScript | Read for architecture; do not embed. Go unavailable on this host. |
| Multica | `eb6e63c54bb738fca82e25c36b7f43728107b646` | Custom Multica License with additional hosted/embedded commercial and branding terms; EE areas have separate terms | TypeScript/Node/Go task board, agents, review, worktrees | Design reference only; no reuse pending legal review. |
| ContextForge | `1fe2171cdff804a752bce91ea92cc6d07db4cc8f` | MIT | Project scoped SQLite memory, evidence and distilled checkpoints | Design reference; no code copied. |
| Relay | `b27228658868d18000709f7ee980609da50a8599` | Apache-2.0 | Continuation contract, quota adapters, worktree snapshots, non-destructive rewind | Design reference; no code copied. |
| Google Agent Mesh | `fc9fccbfe663cc424258ca60dcbc796a03c7cae1` | Apache-2.0 | Control plane, router, worker node, private networking | Kept out of V1 runtime as requested; no code copied. |

Compatibility: this product is Python/FastAPI/SQLite with local Git worktrees and local CLI workers. The audited upstream projects use differing Go, Node, Rust and Electron stacks; direct integration would add toolchain and operational burden. Python dependencies were installed in an ignored local virtual environment. Go, npm and pnpm were unavailable; upstream builds were not attempted. Windows-specific behavior was not run on this macOS host.
