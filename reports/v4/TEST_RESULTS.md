# V4 test results

Implementation `bd3e514` was tested on Linux x86_64 with Python 3.12.14, Git 2.56.1, Chromium and Vite 7.3.8 on December 24, 2026. Each test invocation used a new pytest process, independent databases and fixture Git repositories. Each store smoke suite ran in a separate process.

| Run | Result | Skipped | Pytest time | Smoke passed |
| --- | --- | ---: | ---: | ---: |
| 1 · Initial | 56 passed, 0 failed | 8 | 31.07 s | 15 |
| 2 · Independent repeat | 56 passed, 0 failed | 8 | 31.58 s | 15 |
| 3 · Persistence and restart | 56 passed, 0 failed | 8 | 28.17 s | 15 |
| 4 · Failure and recovery | 56 passed, 0 failed | 8 | 27.88 s | 15 |
| 5 · Final regression | 56 passed, 0 failed | 8 | 28.93 s | 15 |

Run `python -m pytest -q -rs --disable-warnings` with `AGENTMESH_BROWSER_SMOKE=1`, `PLAYWRIGHT_BROWSER_PATH` pointing to Chromium and paths to Vite and a disposable calculator fixture supplied with `AGENTMESH_VITE_CLI` and `AGENTMESH_CALCULATOR_SOURCE`. Run `python -m unittest discover -s tests -p smoke_store.py -v` for the store suite. The eight skips comprise four Windows-required checks and four opt-in live integrations. The full suites included persistence and failure recovery cases in every repetition.

## End-to-end project

The coordinator initialized a Git project called Local Notes in a path containing spaces and Unicode. The HTTP API expanded the request into frontend, backend and dependency-gated verification tasks. Two deterministic generic CLI subprocesses overlapped in separate worktrees with tracked README context. The project used a Vite middleware API and a browser form.

We rejected a frontend checkpoint, then inspected and approved a fresh attempt. We applied and committed the reviewed frontend and backend changes individually. The first verification attempt failed against uncommitted prerequisite edits. After a reviewed local commit, the retry ran two Node tests, wrote verification evidence, and passed review and application. Vite built and served the app. Chromium submitted a note and read it again after reloading the page. The original project had a clean working tree after the reviewed commits. An unconfirmed delivery was refused, and a coordinator restart retained all tasks, checkpoints and three delivery history entries. The demo stores notes in memory for the lifetime of its preview server.

## Hosted and provider checks

- [Windows and Ubuntu](CI_VERIFICATION.md) passed the published CI implementation. The Windows launcher, filesystem and process scope is in the [Windows report](WINDOWS_VERIFICATION.md).
- The wheel installed outside the checkout. The loopback scheduler, dashboard asset and bearer-authenticated API responded successfully.
- [Gemini](GEMINI_LIVE_VERIFICATION.md) · CLI installed and detected. The actual opt-in task failed at the provider authentication prerequisite.
- Codex · The real worker reached the signed-in CLI. Its app server could not initialize because the runtime state directory was read-only. Expanded runtime access was denied. Earlier V4 live evidence is preserved in [the historical run](live-codex.log).
- Ollama · Official CLI 0.40.25 was installed. Its server could not create its own key in the read-only Cloud home directory. Expanded runtime access was denied. Earlier V4 live evidence is preserved in [the historical run](live-ollama.log).
- [GitHub](GITHUB_DELIVERY_VERIFICATION.md) · The installed AgentMesh HTTP routes passed live account, permission and remote-SHA checks and refused unconfirmed publication. The test fixture covered confirmation, retries and reference readback. GitHub denied disposable-repository creation, blocking a full live push through AgentMesh.
