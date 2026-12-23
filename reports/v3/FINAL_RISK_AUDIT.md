# Final risk audit

| Priority | Remaining risk | Treatment |
| --- | --- | --- |
| P0 | Current Windows, multiple drive, long path and child process coverage | The PowerShell launcher checks Git/Python dependencies. A Windows/macOS CI workflow is included for runtime verification, with evidence tracked separately from local passes. |
| P0 | In-app authenticated delivery to an external GitHub remote | The application passed confirmation and history tests against a disposable bare Git repository. Publishing this code through GitHub does not exercise AgentMesh's own external credential path. |
| P0 | Trusted provider and project execution | Loopback and credential handling are covered. OS-level isolation for arbitrary trusted CLI/project commands and a third-party dependency scan remain open. |
| P1 | Live Gemini | The adapter has guarded arguments and structured result checks. No local Gemini CLI or signed-in configuration was present. |
| P1 | Multi-provider failure recovery | Opt-in selection and verified snapshots are covered with fixture failures. A real paid-provider outage and transfer was not induced. |
| P1 | Context relevance and collaboration | Deterministic retrieval has runtime evidence. Vector search, editable persistent decisions and selective approval are future work. |
| P2 | Delivery beyond commits and push | History is present. Pull request preparation, CI status in the dashboard and release preparation remain. |
