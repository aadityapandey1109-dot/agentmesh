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


def test_project_initialization_preserves_existing_paths(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "TOKEN", "fixture")
    store = api.Store(tmp_path / "api.db")
    monkeypatch.setattr(api, "store", store)
    client = TestClient(api.app, headers={"Authorization": "Bearer fixture"})
    folder = tmp_path / "my project"
    folder.mkdir()
    existing = folder / "keep.txt"
    existing.write_text("keep", encoding="utf-8")
    result = client.post("/api/projects", json={"name": "Example", "root": str(folder), "initialize": True})
    assert result.status_code == 409
    assert existing.read_text(encoding="utf-8") == "keep"
    assert not (folder / ".git").exists()
    assert store.list_projects() == []
