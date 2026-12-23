# Installation

This is development software, not a release. Requires Python 3.11+, Git and a virtual environment.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
export AGENTMESH_TOKEN="replace-with-a-long-random-secret"
python -m agentmesh
```

Open `http://127.0.0.1:8000` for the dashboard or `/health` for the service check. API routes require `Authorization: Bearer $AGENTMESH_TOKEN`. Set `AGENTMESH_DATA` to choose a data directory and `AGENTMESH_WORKTREES` to choose an external worktree directory. The launcher binds to `127.0.0.1` by default; do not bind to LAN.

The framework dependencies could not be installed or exercised in the authoring environment. The instructions above describe intended setup, not a verified installation.

## Dashboard flow

Enter the token in the dashboard, create a project for an existing repository, register a `simulated` worker, and create a task. Start the worker with the command below using `--provider simulated` to verify local orchestration without provider credentials. The dashboard exposes approval, rejection, cancellation, retry, and checkpoint restoration preview/actions.

## API task flow

With the coordinator running and `AGENTMESH_TOKEN` set in the shell, create a project using the repository root:

```sh
curl -sS -H "Authorization: Bearer $AGENTMESH_TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"Demo","root":"/absolute/path/to/project"}' \
  http://127.0.0.1:8000/api/projects
```

Use the returned `id` to register a worker at `POST /api/projects/{id}/workers` with `{"name":"Local simulated worker","provider":"simulated","capabilities":["coding"]}`. Add tasks at `POST /api/projects/{id}/tasks` with a `tasks` array; each task has a unique `key`, `title`, optional `description`, `acceptance`, `capabilities`, and optional `depends` keys. Then run:

```sh
AGENTMESH_TOKEN="$AGENTMESH_TOKEN" python -m agentmesh.worker \
  --project PROJECT_ID --worker WORKER_ID --provider simulated --once \
  --repository /absolute/path/to/project --worktrees /absolute/path/outside/project/worktrees
```

The worker creates an isolated worktree, writes its deterministic fixture, stores a checkpoint, and leaves the task in `VALIDATING`. Review it in the dashboard or call `POST /api/tasks/{task_id}/review` with `{"decision":"approve"}` or `{"decision":"reject"}`. Real provider adapters call the existing official CLI sign-in. The Python framework dependencies and live provider task flow have not been tested in this workspace.

