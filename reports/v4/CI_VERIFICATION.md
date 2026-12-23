# CI verification

| Check | Published V3 evidence | V4 configuration |
| --- | --- | --- |
| Python and dependencies | Windows setup, package dependency and Chromium install steps passed | Use a project virtual environment on both platforms |
| Backend + dashboard | Windows integration suite reported 41 passes, including browser smoke | Run pytest with Chromium and produce JUnit XML |
| Launcher | Two Windows failures because the expected project venv was absent | Create that venv and add a true PowerShell startup/restart regression |
| Store smoke | Skipped after failed V3 tests | Independent step runs after a preceding failure when Python is configured |
| Frontend and packaging | No separate syntax or wheel checks in V3 workflow | Compile Python, check dashboard JavaScript with Node, build wheel and inspect its dashboard asset |
| Artifact handling | No evidence upload step in V3 | Preserve wheel, JUnit XML and smoke log even on failure |
| OS jobs | Windows failed; macOS job cancelled | Windows and macOS matrix retained, plus a trigger for the isolated V4 branch |

Actual run: [V3 Actions result](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51410626848). V4's GitHub Actions jobs have not run because the V4 branch has not been published. Local macOS runs and the locally installed wheel are tracked separately in [test results](TEST_RESULTS.md). None of the original Windows assertions were weakened.
