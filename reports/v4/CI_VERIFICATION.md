# CI verification

## Current checkpoint — `5c4a9d1`

GitHub Actions run [51603462708](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51603462708) was triggered by the V4 verification report commit on branch `codex/agentmesh-v4-release-blockers`.

| Job | Result | Started | Completed |
| --- | --- | --- | --- |
| [Windows](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51603462708/job/159497686660) | **Passed** | 14:20:42Z | 14:23:10Z |
| [Ubuntu](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51603462708/job/159497687220) | **Passed** | 14:20:47Z | 14:21:50Z |
| [macOS](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51603462708/job/159497687175) | **Queued — no runner assigned** | — | — |

The workflow installed the project venv, coordinator and test dependencies, Chromium, compiled Python, checked UTF-8 dashboard JavaScript with Node, verified the wheel contains the dashboard, ran the integration suite with the browser smoke, ran the store smoke suite and uploaded artifacts. Windows and Ubuntu both succeeded.

The macOS job stayed queued without a runner assigned for more than seven minutes, repeating the hosted macOS arm64 capacity constraint seen on the previous checkpoint. This is an external GitHub-hosted-runner capacity issue, not a test failure. The overall run therefore remains `queued`; it is not reported here as passed.

## Previous checkpoint — `bd3e514`

Run [51556874064](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064):

| Job | Result | Pytest | Store smoke |
| --- | --- | --- | --- |
| [Windows](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064/job/159342140247) | Passed | 58 passed, 6 skipped | 15 passed |
| [Ubuntu](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064/job/159342140781) | Passed | 54 passed, 10 skipped | 15 passed |
| [macOS](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064/job/159342140794) | Cancelled before runner assignment | — | — |

GitHub marked that run failed only because the macOS job was cancelled by hosted capacity. GitHub confirmed two nonempty published evidence archives with JUnit XML, smoke logs and wheels.

## Native Windows host (local, same commit family)

Five independent local Windows 11 runs each passed 59 pytest cases (5 skips) and 15 store smoke checks. See [WINDOWS_VERIFICATION.md](WINDOWS_VERIFICATION.md) and [TEST_RESULTS.md](TEST_RESULTS.md).
