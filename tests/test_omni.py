import sqlite3
import pytest
from fastapi.testclient import TestClient
from cryptography.fernet import Fernet
from app import main,omni

def test_graphs():
    for objective in omni.GRAPHS:
        p=omni.new_project("Example",objective,"Non-sensitive brief")
        with pytest.raises(ValueError):omni.transition(p,"approve")
        completed=set()
        while p["status"] in ("draft","running"):
            omni.advance(p)
            t=next(t for t in p["tasks"] if t["id"]==p["events"][-1]["task"]) if p["status"]=="running" else p["tasks"][-1]
            assert set(t["depends"])<=completed
            completed.add(t["id"])
        assert p["status"]=="awaiting_review"
        assert all(t["output"]["items"] for t in p["tasks"])
        omni.transition(p,"approve")
        assert p["status"]=="reviewed" and p["external_actions"]==0
        with pytest.raises(ValueError):omni.advance(p)

def test_cancel():
    p=omni.new_project("Example","growth","Test")
    omni.advance(p)
    omni.transition(p,"cancel")
    with pytest.raises(ValueError):omni.advance(p)

def test_encrypted_projects(tmp_path,monkeypatch):
    for k,v in {"NEXUS_PUBLIC_DEMO_ONLY":"false","NEXUS_DURABLE_STORAGE_VERIFIED":"true","NEXUS_KNOWLEDGE_ENABLED":"true","OMNI_PRIVATE_ENABLED":"true","NEXUS_MEMORY_KEY":Fernet.generate_key().decode()}.items():monkeypatch.setenv(k,v)
    c=sqlite3.connect(tmp_path/"omni.db",isolation_level=None)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(main.SCHEMA);omni.init(c)
    for t in ("a","b"):c.execute("INSERT INTO tenants(id,email,business,plan,created_at) VALUES(?,?,?,?,?)",(t,t+"@example.com","Example","starter",omni.stamp()))
    ident=omni.create(c,"a","Example","campaign","Private sample brief",{})
    assert b"Private sample brief" not in c.execute("SELECT ciphertext FROM omni_projects").fetchone()[0]
    with pytest.raises(ValueError):omni.load(c,"b",ident)
    omni.update(c,"a",ident,1,"run")
    with pytest.raises(ValueError):omni.update(c,"a",ident,1,"approve")
    omni.update(c,"a",ident,2,"approve")
    assert omni.load(c,"a",ident)["project"]["status"]=="reviewed"
    with pytest.raises(ValueError):omni.remove(c,"b",ident)
    omni.remove(c,"a",ident)
    c.close()

def test_demo_routes(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"demo.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as client:
        r=client.get("/nexus/omni?industry=retail&objective=campaign")
        assert r.status_code==200 and "Sample campaign assets" in r.text
        r=client.get("/nexus/omni/export?industry=retail&objective=profit")
        assert r.status_code==200 and "124.15" in r.text
        assert client.get("/nexus/omni?objective=invalid").status_code==422
        assert client.get("/portal/omni").status_code==403
        assert client.post("/portal/omni/action").status_code==403
        assert client.post("/portal/omni/model").status_code==403
        assert client.post("/subscribe").status_code==403
