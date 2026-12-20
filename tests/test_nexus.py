import sqlite3
import pytest
from fastapi.testclient import TestClient
from app import nexus, main, content_studio

def test_demo():
    assert len(nexus.catalog())==20
    for goal in nexus.OBJECTIVES:
        p=nexus.demo("services",goal)
        assert p["tasks"][0]["agent"]=="Chief AI Coordinator"
        assert p["tasks"][-1]["track"]=="governance"
        assert all(t["status"]=="draft" for t in p["tasks"])
    with pytest.raises(ValueError): nexus.demo("unknown","growth")

def test_workspace_isolation(tmp_path):
    c=sqlite3.connect(tmp_path/"nexus.db",isolation_level=None)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(main.SCHEMA)
    content_studio.init(c)
    nexus.init(c)
    for ident in ("a","b"):
        c.execute("INSERT INTO tenants(id,email,business,plan,created_at) VALUES(?,?,?,?,?)",(ident,ident+"@example.com","Example "+ident,"starter",nexus.stamp()))
    c.execute("INSERT INTO leads(id,tenant_id,name,email,question,created_at) VALUES(?,?,?,?,?,?)",("lead-a","a","Sample","sample@example.com","Example",nexus.stamp()))
    a={"id":"a","business":"Example A","plan":"starter"}
    ident=nexus.save_plan(c,a,"growth","Example only")
    assert len(nexus.dashboard(c,"a")["plans"])==1
    assert not nexus.dashboard(c,"b")["plans"]
    with pytest.raises(ValueError): nexus.review_plan(c,"b",ident)
    nexus.review_plan(c,"a",ident)
    assert nexus.dashboard(c,"a")["plans"][0]["state"]=="reviewed"
    with pytest.raises(ValueError): nexus.update_lead(c,"b","lead-a","won")
    nexus.update_lead(c,"a","lead-a","qualified")
    assert nexus.dashboard(c,"a")["counts"]["qualified"]==1
    assert nexus.dashboard(c,"b")["total"]==0
    nexus.create_workflow(c,"a","Example workflow","new_lead","prepare_campaign")
    wid=nexus.dashboard(c,"a")["workflows"][0]["id"]
    assert "No trigger registered" in nexus.simulate(c,"a",wid)["result"]
    with pytest.raises(ValueError): nexus.simulate(c,"b",wid)
    assert nexus.dashboard(c,"a")["workflows"][0]["state"]=="draft"
    c.close()

def test_public_demo_blocks_actions(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"demo.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as client:
        r=client.get("/nexus?industry=retail&objective=campaign")
        assert r.status_code==200
        assert "Example retail store" in r.text
        home=client.get("/",follow_redirects=False)
        assert home.status_code==200
        assert 'href="/assessment"' in home.text and "Start free assessment" in home.text
        assert client.get("/assessment").status_code==200
        assert client.post("/subscribe").status_code==403
        assert client.post("/audit").status_code==403
        assert client.get("/portal/nexus").status_code==403
        assert client.post("/internal/brand-publishing/claim").status_code==403
