import pytest
from agentmesh.store import Store

@pytest.fixture
def mesh(tmp_path):
    s=Store(tmp_path/"db.sqlite3"); p=s.create_project("p",str(tmp_path)); return s,p["id"]

def test_dependency_and_lease_are_enforced(mesh):
    s,p=mesh
    tasks=s.create_tasks(p,[{"key":"a","title":"A","capabilities":["python"]},{"key":"b","title":"B","depends":["a"],"capabilities":["python"]}])
    assert [t["status"] for t in tasks]==["READY","PENDING"]
    w=s.register_worker(p,"worker","manual",["python"])
    a=s.claim(p,w["id"]); assert a["id"]==tasks[0]["id"]
    s.transition(a["id"],w["id"],a["lease_token"],a["version"],"RUNNING")
    with pytest.raises(PermissionError): s.transition(a["id"],w["id"],"stale",a["version"],"COMPLETED")
    s.transition(a["id"],w["id"],a["lease_token"],a["version"],"VALIDATING")
    with pytest.raises(PermissionError): s.transition(a["id"],w["id"],a["lease_token"],a["version"],"COMPLETED")
    s.review(a["id"],"approve")
    b=s.claim(p,w["id"]); assert b["id"]==tasks[1]["id"]

def test_cycle_rejected_atomically(mesh):
    s,p=mesh
    with pytest.raises(ValueError,match="cycle"):
        s.create_tasks(p,[{"key":"a","title":"A","depends":["b"]},{"key":"b","title":"B","depends":["a"]}])
    assert s.list_tasks(p)==[]

def test_capability_mismatch_does_not_claim(mesh):
    s,p=mesh
    s.create_tasks(p,[{"key":"a","title":"A","capabilities":["gpu"]}])
    w=s.register_worker(p,"worker","manual",["python"])
    assert s.claim(p,w["id"]) is None
