# Security

The API requires a bearer token and refuses startup API use when `AGENTMESH_TOKEN` is empty. Startup binds to loopback unless explicitly overridden. Project creation accepts only an existing directory, but this early version does not enforce an administrator-managed allowlist of project roots. The same static bearer token authorizes task operations and human review; there are no separate roles or device credentials. Saved checkpoint artifacts are scanned for common credential patterns and sensitive file paths; this heuristic is not a complete secret detector. Provider stdout/stderr are not stored in checkpoint artifacts.

Do not expose this service on a LAN or public interface. There is no TLS, device enrollment, short lived worker credential, replay protection, command sandbox, provider adapter, or human approval workflow yet. The current token is static and should be treated as a local development secret. Do not put it in source control or logs.

The worktree helper refuses cleanup of changed worktrees and checks resolved paths, but it does not constitute a complete worker sandbox. Provider generated content must be treated as untrusted. All merges and destructive operations require manual review until approval controls exist.

