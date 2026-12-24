# CI verification

Verified implementation `bd3e5143098cdb3f83ad7e1b266bdd0cfda804ad` through the [published GitHub Actions run](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064).

| Job | Result | Pytest | Store smoke |
| --- | --- | --- | --- |
| [Windows](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064/job/159342140247) | Passed | 58 passed, 6 skipped | 15 passed |
| [Ubuntu](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064/job/159342140781) | Passed | 54 passed, 10 skipped | 15 passed |
| [macOS](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064/job/159342140794) | Cancelled before runner assignment | — | — |

GitHub marked the overall run as failed after the macOS arm64 job was cancelled. GitHub reported hosted runner capacity constraints and showed no assigned runner or executed steps. The Windows and Ubuntu jobs completed successfully.

The workflow installs into the project venv, installs Chromium, compiles Python, checks UTF-8 dashboard JavaScript with Node, verifies the wheel asset, and runs integration and store smoke suites. GitHub confirms two nonempty published evidence archives with JUnit XML, smoke logs and wheels. The Windows trace and fixed causes are in the [Windows audit](WINDOWS_VERIFICATION.md).

The earlier V4 publication failed before its integration suite at the Windows syntax stage. The first CI repair let it reach the integration and packaging checks. Its remaining store smoke failures isolated the Windows lock and newline cases. The workflow now explicitly includes the expected files from its hidden output directory so the artifact action retains them.
