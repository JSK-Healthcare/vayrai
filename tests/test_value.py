from fastapi.testclient import TestClient
from app import main
from scripts.corporate_draft_release import generate

def test_public_value_and_pricing(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"value.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as c:
        r=c.get("/value")
        assert r.status_code==200
        assert "Contribution profit per additional sale" in r.text
        assert r.text.count('class="service-tile value-tile"')==8
        assert "not a forecast" in r.text
        assert "live delivery pending" in r.text
        assert c.get("/static/value-calculator.js").status_code==200
        assert "/value" in c.get("/").text and "/value#roi" in c.get("/subscription").text
        assert c.post("/value").status_code==403
        assert c.post("/subscribe").status_code==403
        assert c.get("/portal/growth").status_code==403

def test_corporate_campaign_value_not_guaranteed():
    report=generate()
    assert "$300 USD" in report
    assert "not a customer result" in report
    assert "https://www.vayrai.com/value" in report
