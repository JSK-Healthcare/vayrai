import pytest
from fastapi.testclient import TestClient
from app import main,nexus_lab

def test_campaign():
    for industry in nexus_lab.AUDIENCES:
        for channel in nexus_lab.CHANNELS:
            pack=nexus_lab.campaign(industry,channel)
            assert len(pack["script"])==3
            assert len(pack["calendar"])==3
            assert "no model call" in pack["mode"]
    with pytest.raises(ValueError): nexus_lab.campaign("unknown","linkedin")

def test_workflow():
    for trigger in nexus_lab.TRIGGER_STEPS:
        for action in nexus_lab.ACTION_STEPS:
            r=nexus_lab.workflow(trigger,action)
            assert r["steps"][-1]["state"]=="blocked"
            assert r["external_actions"]==0 and r["spend"]==0

def test_scenario():
    result=nexus_lab.economics(1000,5,20,150,50,199)
    assert result["leads"]==50
    assert result["orders"]==10
    assert result["revenue"]==1500
    assert result["contribution"]==551
    assert nexus_lab.economics(0,0,0,0,0,0)["break_even_orders"] is None
    with pytest.raises(ValueError): nexus_lab.economics(1000,101,20,150,50,199)
    with pytest.raises(ValueError): nexus_lab.economics(1000,float("nan"),20,150,50,199)

def test_lab_routes(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"lab.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as client:
        r=client.get("/nexus/lab?industry=retail&channel=instagram")
        assert r.status_code==200
        assert "Campaign generator" in r.text
        assert "Workflow simulator" in r.text
        assert "551.00" in r.text
        assert client.get("/nexus/lab?conversion=101").status_code==422
        r=client.get("/nexus/lab/export?industry=retail&channel=instagram")
        assert r.status_code==200
        assert "attachment" in r.headers["content-disposition"]
        assert "Editorial calendar" in r.text
        assert client.post("/nexus/lab").status_code==403
        assert client.post("/subscribe").status_code==403
        assert client.post("/internal/brand-publishing/claim").status_code==403
