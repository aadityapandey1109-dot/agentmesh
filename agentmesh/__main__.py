import os
import uvicorn

if __name__ == "__main__":
    # Remote access remains opt-in. Supply an authenticated TLS terminator before LAN exposure.
    uvicorn.run("agentmesh.api:app", host=os.environ.get("AGENTMESH_HOST", "127.0.0.1"), port=int(os.environ.get("AGENTMESH_PORT", "8000")))

