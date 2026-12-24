# MVP failure analysis

| Observation | Cause | Resolution or blocker |
| --- | --- | --- |
| V3 Windows launcher tests failed | CI installed packages into a different Python environment than the launcher expected | Create and install into the project's venv. The hosted V4 suite passed all three launcher tests. |
| V4 Windows syntax check stopped before pytest | The published step piped extracted Python output into Node | Node now reads and compiles the UTF-8 script directly. Windows and Ubuntu passed. |
| Windows migration smoke left the SQLite file locked | Backup connections used the SQLite transaction context manager, which leaves connections open | Explicit closing scopes release the source and destination. Windows smoke passed. |
| Windows checkpoint smoke expected LF after writing platform-translated text | The fixture combined OS newline conversion with an exact-content assertion | Supply explicit CRLF bytes and verify the checkpoint preserves them exactly. |
| Linux preview browser check reported no Chromium and stopped Vite previews kept listening | Verification looked only for the managed Playwright binary, and the Unix stop path signalled the npm parent alone | Use the configured installed browser and stop the process group. Chromium and port shutdown checks passed. |
| The Notes demo could not apply its second checkpoint onto the dirty checkout | Integration requires a clean reviewed target | Commit each applied change. The demo also exercised failure and retry when verification was assigned before committing its prerequisite changes. |
| Live Gemini task failed before changes | No headless authentication was configured | CLI installed and authentication refusal retained. |
| Live Codex task failed before changes | The signed-in CLI could not initialize its app server against the read-only runtime | The expanded runtime access request was denied. The provider sandbox remained enabled. |
| Local Ollama server could not start | The official CLI requires a writable home directory for its server key | The binary installed. Expanded runtime access was denied. |
| Disposable GitHub repository could not be created | GitHub rejected the integration's create-repository API request with HTTP 403 | Verified live account access and local fixture push/receipt. Live app push requires a writable disposable remote. |

See the [test report](../v4/TEST_RESULTS.md) and [published CI audit](../v4/CI_VERIFICATION.md).
