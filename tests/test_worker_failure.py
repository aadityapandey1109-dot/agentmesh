from types import SimpleNamespace

import pytest

from agentmesh import worker


@pytest.mark.parametrize("raises", [False, True])
def test_provider_failure_is_recorded(tmp_path, monkeypatch, raises):
    class Adapter:
        def info(self):
            return SimpleNamespace(executable="fixture", authenticated=True)

        def run(self, *args, **kwargs):
            if raises:
                raise worker.ProviderError("fixture failed")
            return SimpleNamespace(returncode=1, error="fixture failed", timed_out=False)

    class Client:
        def __init__(self):
            self.states = []

        def request(self, method, path, payload=None):
            if method == "GET":
                return {"root": str(tmp_path)}
            if path.endswith("/claim"):
                return {"task": {"id": "task", "lease_token": "lease", "version": 1,
                                 "title": "Fixture", "description": "", "acceptance": ""}}
            self.states.append(payload["state"])
            return {"ok": True}

    monkeypatch.setitem(worker.PROVIDERS, "fixture", Adapter())
    manager = SimpleNamespace(repo=tmp_path, create=lambda *args: {"path": str(tmp_path)})
    client = Client()
    result = worker.run_one(client, "project", "worker", "fixture", manager)
    assert result["status"] == "FAILED"
    assert client.states == ["RUNNING", "FAILED"]
