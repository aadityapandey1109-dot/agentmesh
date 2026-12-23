# V4 release blockers

| Requirement | Implementation | Verification | Remaining gap |
| --- | --- | --- | --- |
| Verify published V3 | Complete | Passed | Published head and file tree confirmed; CI outcomes captured. |
| Run on Windows | Launcher and CI corrections implemented | V3 failed two PowerShell tests; V4 blocked | Publish the isolated V4 branch with approval and collect Windows CI. |
| Execute real Gemini task | Sandboxed adapter, readiness details and opt-in test implemented | Blocked | Install a supported Gemini CLI, configure headless authentication and verify an eligible model. |
| Deliver from inside AgentMesh | GitHub account access, local branch, exact review plan, push confirmation, remote SHA verification, retry and durable history implemented | Fixture passed; live blocked | Use an authorized disposable GitHub HTTPS repository with an authenticated GitHub CLI session. |
| Check published CI | V3 results audited; workflow fixed and expanded locally | Local equivalents passed; V4 published CI pending | Run the corrected workflow on approved V4 code. |
| Audit security/reliability | Local guards and regression checks implemented | Local tests passed | Independent security review and full Windows/process validation remain. |
| Package local MVP | Wheel and bundled dashboard implemented | Installed wheel passed on macOS | Verify the install and launcher on Windows. |

See the [MVP requirements matrix](../mvp/REQUIREMENTS_MATRIX.md) for individual product criteria and the separate [implementation and verification metrics](../mvp/PROGRESS.md).
