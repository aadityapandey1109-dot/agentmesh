# Gemini CLI verification

**Live coding status: BLOCKED — Gemini CLI detected, headless authentication unavailable on this host.**

## Real Windows host result (24 December 2026)

- Gemini CLI `0.74.1` was installed from `@google/gemini-cli` into an isolated temp prefix; it was not installed globally.
- `gemini --version` returned `0.74.1`.
- No `GEMINI_API_KEY`, `GOOGLE_GENAI_USE_VERTEXAI`, `GOOGLE_GENAI_USE_GCA`, OAuth cache or `~/.gemini/settings.json` was present.
- The isolated headless probe (`GEMINI_CLI_HOME` set to a fresh directory, `--sandbox --approval-mode auto_edit --output-format stream-json`) exited with code **41** and printed:

```text
Approval mode overridden to "default" because the current folder is not trusted.
Please set an Auth method in your .../.gemini/settings.json or specify one of the following environment variables before running: GEMINI_API_KEY, GOOGLE_GENAI_USE_VERTEXAI, GOOGLE_GENAI_USE_GCA
```

- The opt-in AgentMesh acceptance test (`AGENTMESH_LIVE_GEMINI=1`, `tests/test_gemini_live.py`) detected the CLI, registered the Gemini worker, assigned the marker task, claimed it, and then entered failure handling with `provider_error: execution_failed` and task status `FAILED` (not `VALIDATING`). The log is in [gemini-live-windows.log](gemini-live-windows.log). The CLI authentication error is in [gemini-probe-windows.err.txt](gemini-probe-windows.err.txt).

The failure proves the honest-failure path: an unauthenticated provider does not produce a successful task or checkpoint. File creation, command execution and successful checkpoint generation remain unverified until an authorized account and eligible model are configured.

## Adapter behavior

The adapter detects the CLI, validates an optional `AGENTMESH_GEMINI_MODEL` name, runs the sandboxed headless command, sends bounded context through standard input, and accepts success only when the stream-json terminal `result` event reports `status: "success"`. Provider controls are preserved; AgentMesh does not bypass authentication or trust policy.

## How to close this blocker

Provide one of:

- An authorized headless Google login or API key available only to the worker environment, or
- `AGENTMESH_GEMINI_MODEL` set to an eligible model for that account, then run:

```sh
AGENTMESH_LIVE_GEMINI=1 python -m pytest -q tests/test_gemini_live.py
```

See the [official authentication guide](https://geminicli.com/docs/get-started/authentication/).
