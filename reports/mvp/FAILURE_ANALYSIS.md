# Failure analysis

- The published V3 Windows job installed dependencies into runner Python. The PowerShell startup tests expected a repository virtual environment, so two assertions failed before the health probe. V4 aligns CI with the launcher's installation layout and tests actual startup from a Unicode path. See [Windows evidence](../v4/WINDOWS_VERIFICATION.md).
- An initial new stale-remote test created two identical repositories in the same second, making their initial Git objects identical. The fixture now adds a distinct independent commit before testing a changed remote. No product exception was weakened.
- No Gemini credentials or approved live GitHub disposable repository were present. The corresponding opt-in checks stay skipped, with blockers documented.
