# Installation

AgentMesh requires Python 3.11+, Git and a virtual environment.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[test]'
export AGENTMESH_TOKEN="replace-with-a-long-random-secret"
python -m agentmesh
```

Open `http://127.0.0.1:8000` for the dashboard or `/health` for the service check. API routes require `Authorization: Bearer $AGENTMESH_TOKEN`. Set `AGENTMESH_DATA` to choose a data directory and `AGENTMESH_WORKTREES` to choose an external worktree directory. The launcher binds to `127.0.0.1` by default; do not bind to LAN.

See the [current verification report](reports/v4/TEST_RESULTS.md) for the tested environments.

## Dashboard flow

Enter the token in the dashboard. Choose **Project** to register an existing folder or initialize a new Git repository at a path that does not exist yet. Register a `simulated` worker, create a task and use **Auto assign** to let the coordinator run it. The dashboard exposes approval, rejection, cancellation, retry and checkpoint restoration.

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

The worker creates an isolated worktree, writes its deterministic fixture, stores a checkpoint, and leaves the task in `VALIDATING`. Review it in the dashboard or call `POST /api/tasks/{task_id}/review` with `{"decision":"approve"}` or `{"decision":"reject"}`. Real provider adapters call the existing official CLI sign-in. Provider readiness is shown separately in the dashboard.


## Windows PowerShell

Open a PowerShell session in the repository. Install Python 3.11 or newer and Git for Windows before running these commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[test,monitoring]"
.\scripts\start-agentmesh.ps1
```

The launcher checks for an active coordinator on the selected port before checking dependencies for a new startup. Use `-Port 8010` to use a different free port and `-PythonExecutable` to select an existing virtual environment.

## Package installation

The wheel includes the Python coordinator and the dashboard. Install the wheel in a fresh virtual environment, set `AGENTMESH_TOKEN`, then run `python -m agentmesh`. Use `python -m pip wheel --no-deps --wheel-dir dist .` to build the wheel from a checkout.

For browser verification, install Playwright and Chromium. Set `PLAYWRIGHT_BROWSER_PATH` to the executable path if Chromium is already installed separately.

## GitHub delivery

Install the official [GitHub CLI](https://cli.github.com/) and sign in from a terminal:

```text
gh auth login --hostname github.com --git-protocol https --web
```

Use a plain HTTPS remote of the form `https://github.com/OWNER/REPO.git` for a repository you are authorized to update. AgentMesh uses the active GitHub CLI account to inspect repository permissions and the CLI credential helper for its Git commands. It does not require entering a token in the dashboard.

In **Git Delivery**, create or select a local branch, review and commit the files, then choose **Check GitHub Access** and **Prepare GitHub Push**. Review the account, repository, branch, and commit SHA before confirming. If a response was interrupted, use **Last Push Plan** to retry verification of the same approved commit. A verified delivery is recorded once in history. The PR draft link opens GitHub's comparison page for human review.
