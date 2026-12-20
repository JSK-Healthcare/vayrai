import sqlite3
import pytest
from fastapi.testclient import TestClient
from app import main,assessment

def test_public_assessment(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"test.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as c:
        r=c.get("/")
        assert r.status_code==200
        assert 'href="/assessment"' in r.text and "Start free assessment" in r.text
        assert "Skip to content" in r.text
        a=c.get("/assessment")
        assert a.status_code==200 and "No credit card" in a.text
        assert c.get("/static/assessment.js").status_code==200
        assert c.get("/static/assessment-pro.js").status_code==200
        assert c.get("/static/assessment-pdf.js").status_code==200
        assert "Business website domain" in a.text and "Download your VAYRAI PDF report" in a.text
        assert c.post("/assessment/research",data={"website":"example.com","consent":"yes"}).status_code==403
        assert "90-day action plan" in a.text and "Optional performance baseline" in a.text
        assert c.post("/assessment/ai").status_code==403
        assert c.post("/subscribe").status_code==403
        assert c.post("/audit").status_code==403
        assert c.get("/portal/nexus").status_code==403

def test_quota(monkeypatch):
    monkeypatch.setattr(assessment,"ready",lambda:True)
    monkeypatch.setenv("ASSESSMENT_ID_KEY","x"*32)
    c=sqlite3.connect(":memory:",isolation_level=None)
    assessment.init(c)
    assessment.reserve(c,"WWW.Example.com")
    with pytest.raises(ValueError):assessment.reserve(c,"example.com")
    for i in range(4):assessment.reserve(c,f"example{i}.com")
    with pytest.raises(ValueError):assessment.reserve(c,"example5.com")
    assert all("example" not in x[0] for x in c.execute("SELECT business_hash FROM assessment_claims"))
    with pytest.raises(ValueError):assessment.clean_answers({"goal":"bad"})
