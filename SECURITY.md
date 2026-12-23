# Security

AgentMesh is intended for a single machine and binds to `127.0.0.1` by default. Set `AGENTMESH_TOKEN` before use. API routes require that bearer token; WebSocket clients send it in their first authentication frame. The dashboard itself contains no project data until authenticated API calls succeed. Keep the token out of source control and logs.

Project roots must be existing directories. Worker worktrees must be stored outside their repository. Provider prompts instruct workers to treat repository content as untrusted and avoid secrets, external side effects, and changes outside the task worktree. This is not a full operating system sandbox; use a disposable or otherwise trusted development environment for provider tasks.

Checkpoint persistence has size limits and a heuristic scan for common token patterns and sensitive file paths. It can miss credentials. Provider stdout and stderr are not included in checkpoint artifacts. A detected credential pattern withholds the checkpoint and leaves the worker worktree for operator inspection.

Restoration checks the primary project checkout is clean and creates a separate worktree. AgentMesh does not delete or overwrite the project checkout. Review generated changes before integrating them manually.

Do not expose the coordinator on a LAN or public interface. V2.2 does not include TLS, remote enrollment, multi-device authentication, roles, or a hardened command sandbox.
