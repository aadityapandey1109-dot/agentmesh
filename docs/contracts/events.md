# Event envelope

Events are project scoped and use this versioned envelope:

```json
{"schema_version":1,"event_id":"uuid","event_type":"task.created","project_id":"uuid","timestamp":"UTC ISO-8601","payload":{}}
```

The SQLite event log supports `GET /api/projects/{project_id}/events?since=<timestamp>&limit=<1..500>`. Realtime delivery uses `WS /ws/projects/{project_id}`. The first client frame must be `{"type":"auth","token":"..."}` within five seconds. After authentication the server sends `stream.ready`, then event envelopes. Queues are bounded per subscriber; under pressure the oldest queued event can be dropped, so clients should reconcile from the HTTP event log and current resource endpoints.
