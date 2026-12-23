# Remaining V1 work

| Priority | Requirement | Status | Next step |
| --- | --- | --- | --- |
| P0 | Trusted-project execution and dependency review | PARTIAL | Decide the OS isolation boundary for provider, preview and verification commands. Run a current dependency vulnerability scan. |
| P1 | Integration recovery after interruption | PARTIAL | Validate interruption and handling of external checkout edits in a dedicated recovery fixture. Recovery currently opens the recorded pre-apply commit in a separate worktree. |
| P1 | Fresh Windows launcher and browser workflow | BLOCKED | Run the suite and browser smoke against the current branch on a Windows host with PowerShell and browser automation. |
| P1 | Complete delivery to a real GitHub project | PARTIAL | Verify against an authorized disposable remote in a dedicated release pass. Application delivery is exercised locally with a bare Git remote. |
| P2 | Gemini and Ollama execution | MISSING | Define a bounded coding adapter and add opt-in live cases for each provider. |
| P2 | Generic adapter registration and provider failover | PARTIAL | Specify trusted adapter configuration, capability compatibility and retry/classification behavior. |
| P2 | Project context storage, retrieval and provider handoff | PARTIAL | Specify versioned context and continuation payloads, evidence provenance, access scope and recovery behavior. |
| P2 | Resource monitoring | MISSING | Record elapsed time, queue depth, process health and available usage metrics and surface them in the UI. |
| P2 | Dashboard and manual contribution flow | PARTIAL | Add browser runtime coverage and a dashboard flow for submitting manual worker results. |
