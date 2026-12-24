# Windows verification

The [hosted Windows job](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064/job/159342140247) passed on implementation `bd3e514` with Python 3.12.10 and Git for Windows. It reported **58 pytest passes, six skips and all 15 store smoke passes**. The [run artifacts](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51556874064#artifacts) contain the wheel, pytest JUnit XML and smoke log.

- Created the project virtual environment, installed the coordinator and test dependencies, installed Chromium, checked Python and dashboard syntax, and built a wheel containing the dashboard.
- Exercised the PowerShell launcher with an existing current coordinator, an older coordinator and a real start and restart under paths with spaces and Unicode. The dashboard responded and SQLite retained the registered project.
- Verified Git worktree creation and a Unicode checkpoint file. The smoke suite verified raw CRLF content, preserved dirty work, read migrated data and completed cleanup without Windows file locks.
- Tested worker process cancellation and static preview start, stop, restart, port allocation and browser reachability. Vite preview start and shutdown were exercised separately on Linux.

The [earlier Windows run](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51551389440/job/159324055480) passed integration tests and failed two store smoke cases. Migration backup connections held open the SQLite file. Another fixture allowed platform newline translation while asserting Unix bytes. Both fixes preserve the original requirements. The [published V3 run](https://github.com/aadityapandey1109-dot/agentmesh/actions/runs/51410626848/job/158853541186) had two separate launcher failures due to the missing project venv.

The runner leaves six opt-in or fixture-dependent checks skipped. Physical Windows installations, multiple drives, long-path policies, Windows Vite shutdown, administrator restrictions and live provider execution are outside the recorded coverage.
