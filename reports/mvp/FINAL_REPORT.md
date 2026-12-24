# MVP handoff

**BUILDABLE WITH BLOCKERS**

A user can install AgentMesh, create or register a project, execute a dependency-gated plan in isolated Git worktrees, review and apply changes, run supported project checks, preview a project, and resume coordinator state after restart.

On a native Windows 11 host, the V4 checkpoint verified: five independent test runs (59 passed, 5 skipped each, 15 smoke each), the PowerShell launcher, wheel install outside the checkout, live Codex coding (real worktree edit through preview and commit), and live GitHub delivery from inside AgentMesh (two confirmed pushes with verified remote SHAs and rejection of unconfirmed publish).

Remaining blockers: live Gemini is blocked by missing authentication; live Ollama is blocked because no local model is installed. Nine MVP criteria remain partial (open-ended task decomposition, project-specific environment settings, richer worker lifecycle/health, selective checkpoint application and change requests, editable project decisions and history search, generic/manual contribution UX, other preview launchers, PR submission/release workflow, OS containment).

See the [V4 checkpoint](../v4/FINAL_REPORT.md), [progress chart](PROGRESS_CHART.html), [requirements matrix](REQUIREMENTS_MATRIX.md) and [test evidence](../v4/TEST_RESULTS.md).
