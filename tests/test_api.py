from fastapi.testclient import TestClient
import agentmesh.api as api

def test_auth_and_health(monkeypatch,tmp_path):
    monkeypatch.setattr(api,"TOKEN","secret")
    monkeypatch.setattr(api,"store",api.Store(tmp_path/"api.db"))
    client=TestClient(api.app)
    assert client.get("/health").status_code==200
    assert client.post("/api/projects",json={"name":"x","root":str(tmp_path)}).status_code==401
    r=client.post("/api/projects",headers={"Authorization":"Bearer secret"},json={"name":"x","root":str(tmp_path)})
    assert r.status_code==200
