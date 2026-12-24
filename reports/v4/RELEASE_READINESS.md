# V4 release readiness

**BUILDABLE WITH BLOCKERS**

## Verified on the current checkpoint

- Native Windows 11 host: five independent runs each passed **59 pytest cases** and **15 store smoke checks** with zero failures.
- PowerShell launcher, wheel build and install outside the checkout, SQLite persistence, worktree isolation, preview lifecycle and process cancellation passed on Windows.
- **Live Codex coding** passed on Windows (worktree edit, review, apply, preview, Chromium check, commit).
- **Live GitHub delivery from inside AgentMesh** passed on Windows: unconfirmed publish refused; two reviewed commits pushed to a private disposable repository; both remote SHAs verified and recorded in delivery history.
- Hosted Windows and Ubuntu CI passed on `bd3e514`.

## Remaining blockers

1. **Live Gemini coding** is blocked by missing headless authentication. CLI 0.74.1 is installed and detected; the probe exits 41 without credentials, and AgentMesh fails the task honestly.
2. **Live Ollama coding** is blocked because no local Ollama model is installed on the host (`/api/tags` returns `[]`).

## Non-blocking limitations

- Nine MVP criteria remain partial (open-ended task decomposition, project-specific environment settings, richer worker lifecycle/health, selective checkpoint application and change requests, editable project decisions and history search, generic/manual contribution UX, other preview launchers, PR submission/release workflow, OS containment).
- macOS CI was cancelled by hosted runner capacity on the previous checkpoint; Windows and Ubuntu passed.
- Independent penetration testing and OS-level containment of arbitrary project scripts were not performed.

## Decision

**BUILDABLE WITH BLOCKERS.** The local product is usable and verified on Windows for simulated, Codex, generic CLI and reviewed GitHub delivery workflows. It cannot be called fully release-ready until live Gemini authentication and an Ollama model are supplied and verified.

No release, tag, PR or deployment was created. See [FINAL_REPORT.md](FINAL_REPORT.md) and [MVP progress](../mvp/PROGRESS.md).
