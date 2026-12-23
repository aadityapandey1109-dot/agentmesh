import os
import logging
import uvicorn

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    host = os.environ.get("AGENTMESH_HOST", "127.0.0.1")
    if host not in {"127.0.0.1", "::1", "localhost"}:
        raise SystemExit("AgentMesh requires a loopback address.")
    uvicorn.run("agentmesh.api:app", host=host, port=int(os.environ.get("AGENTMESH_PORT", "8000")))

