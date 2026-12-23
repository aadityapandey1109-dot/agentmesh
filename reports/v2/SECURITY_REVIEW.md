# Security review

| Boundary | Current evidence | Status |
| --- | --- | --- |
| API authorization | Auth tests reject invalid credentials. Acceptance exercises the authenticated assignment route and authorization rejection. | VERIFIED |
| Task ownership and approval | Versioned leases reject stale mutations. Assignment serializes eligibility and writes. Approval checks an integrity-verified checkpoint from the current lease attempt. | VERIFIED |
| Worktrees and delivery | Repository roots and changed symlink paths are checked. Git uses literal path selection for staging. Integration tests cover approval, conflicts, uncommitted application and a separate pre-apply snapshot. Ordinary push tests use a disposable bare remote. | VERIFIED |
| Checkpoint credential handling | Artifact and metadata heuristics flag common credential formats. The coordinator token is excluded from provider, preview, verification and common Git subprocess environments. | PARTIAL |
| Preview access | Static server blocks hidden paths, known sensitive names, symlinks and directory listings. Project-provided Vite and test scripts are trusted code running as the local user. | PARTIAL |
| System isolation | Worktrees limit where changes are collected. The service uses a shared token and trusts the local operator, installed CLIs and project scripts. | PARTIAL |
| External review | Independent security assessment and dependency vulnerability scan were outside the executed checks. | BLOCKED |

Checkpoint and diff filtering remains heuristic. Git repositories and provider processes run under local trust assumptions, and desktop credentials may remain available to the local user. Token exclusion from child environments does not add OS isolation.
