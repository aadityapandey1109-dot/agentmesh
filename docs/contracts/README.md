# AgentMesh V2.2 contracts

These contracts describe the single coordinator process and its local workers. The implementation uses HTTP polling plus an optional project scoped WebSocket stream. Workers and browser clients connect to the same machine. The contracts do not define LAN enrollment, remote devices, TLS, or multi coordinator operation.

- [Worker protocol](worker-protocol.md)
- [Task protocol](task-protocol.md)
- [Checkpoint protocol](checkpoint-protocol.md)
- [Event envelope](events.md)

All mutating HTTP requests use `Authorization: Bearer <AGENTMESH_TOKEN>` and JSON. API errors use HTTP status codes with a JSON `detail` string. UUIDs identify projects, workers, tasks, checkpoints, and events.
