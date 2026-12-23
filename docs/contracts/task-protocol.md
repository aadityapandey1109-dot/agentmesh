# Task protocol

Plans are submitted to `POST /api/projects/{project_id}/tasks` as `{tasks:[{key,title,description,acceptance,capabilities,depends}]}`. Dependency keys must refer to another task in the same submitted plan. Cycles are rejected. Tasks with no incomplete dependencies enter `READY`; others remain `PENDING` until prerequisites are approved.

States include `PENDING`, `READY`, `ASSIGNED`, `RUNNING`, `CHECKPOINTING`, `VALIDATING`, `WAITING`, `BLOCKED`, `FAILED`, `COMPLETED`, and `CANCELLED`. State writes are versioned and lease protected for workers. Only a human review can complete a task. Rejected review returns the task to `READY`; retry is available for `FAILED` or `BLOCKED` tasks subject to an attempt limit. Cancellation clears its active lease. Task edits are allowed only while inactive and incomplete.

`GET /api/projects/{project_id}/tasks` returns the project task list. `PATCH /api/tasks/{task_id}` edits task metadata. `POST /api/tasks/{task_id}/cancel` and `/retry` provide controls.
