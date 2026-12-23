# Gemini CLI verification

**Status: BLOCKED for live execution.** The macOS host did not have the Gemini CLI on PATH, a local Gemini OAuth sign-in cache, or a configured Gemini/Google credential environment. The audit checked only the presence of those prerequisites.

The adapter uses the installed Gemini CLI, sandboxed `auto_edit`, standard input for the task prompt, and a structured result. The provider panel distinguishes CLI detection from verified authentication and model availability. An optional configured model name is validated before the command is built. Existing local tests check the command and output parsing.

The opt-in regression registers a worker, provides scoped Git context, executes a disposable file-edit task and verifies that the worktree changed, a current checkpoint exists and the task awaits review. It also verifies that the original tree stayed clean. It remains skipped until a properly authorized local Gemini CLI and an eligible model are available.

Set `AGENTMESH_LIVE_GEMINI=1` only after configuring an authenticated headless environment. Run `python -m pytest -q tests/test_gemini_live.py`. The official [Gemini CLI authentication guide](https://geminicli.com/docs/get-started/authentication/) covers supported headless sign-in, and the [headless reference](https://geminicli.com/docs/cli/headless/) describes its output. Live authentication, editing and command execution were not observed in this session.
