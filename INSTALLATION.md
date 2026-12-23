# Installation

This is development software, not a release. Requires Python 3.11+, Git and a virtual environment.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
export AGENTMESH_TOKEN="replace-with-a-long-random-secret"
python -m agentmesh
```

Open `http://127.0.0.1:8000/health`. API routes require `Authorization: Bearer $AGENTMESH_TOKEN`. Set `AGENTMESH_DATA` to choose a data directory. `AGENTMESH_HOST` defaults to `127.0.0.1`; do not bind to LAN until authenticated TLS transport is implemented and reviewed.

The framework dependencies could not be installed or exercised in the authoring environment. The instructions above describe intended setup, not a verified installation.

## Minimal local task flow

With the coordinator running and `AGENTMESH_TOKEN` set in the shell, create a project using the repository root:

```sh
curl -sS -H "Authorization: Bearer $AGENTMESH_TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"Demo","root":"/absolute/path/to/project"}' \
  http://127.0.0.1:8000/api/projects
```

Use the returned `id` to register a worker at `POST /api/projects/{id}/workers` with `{"name":"Codex","provider":"codex","capabilities":["coding","shell","workspace-write"]}`. Add tasks at `POST /api/projects/{id}/tasks` with a `tasks` array; each task has a unique `key`, `title`, optional `description`, `acceptance`, `capabilities`, and optional `depends` keys. Then run:

```sh
AGENTMESH_TOKEN="$AGENTMESH_TOKEN" python -m agentmesh.worker \
  --project PROJECT_ID --worker WORKER_ID --provider codex --once \
  --repository /absolute/path/to/project --worktrees /absolute/path/outside/project/worktrees
```

The worker creates an isolated worktree, invokes the existing official CLI sign-in, stores a checkpoint, and leaves the task in `VALIDATING`. An authenticated coordinator must `POST /api/tasks/{task_id}/review` with `{"decision":"approve"}` or `{"decision":"reject"}`. Review is currently API only. The Python framework dependencies and the provider task flow have not been live-tested in this workspace.

