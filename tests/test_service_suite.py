from fastapi.testclient import TestClient
from app import main, service_suite

def test_catalogue():
    services=service_suite.catalogue()
    assert len(services)==7
    assert len({s["id"] for s in services})==7
    assert all(s["status"] for s in services)

def test_public_demo_solutions(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"suite.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as c:
        r=c.get("/solutions")
        assert r.status_code==200 and "VAYRAI Voice" in r.text
        assert "Appointment booking" in r.text
        assert "No messages are sent" in r.text
        assert "desk-ics" in r.text
        assert c.get("/static/service-desk.js").status_code==200
        assert c.post("/solutions").status_code==403
        assert c.post("/subscribe").status_code==403
        assert c.post("/internal/workforce/tick").status_code==403
        home=c.get("/")
        assert home.status_code==200 and 'href="/solutions"' in home.text
        assert 'href="#desk"' in r.text and 'id="desk"' in r.text
