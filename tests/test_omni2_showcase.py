from fastapi.testclient import TestClient
from app import main

def test_omni2_public_showcase(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"showcase.db"))
    monkeypatch.setenv("OMNI2_ENABLED","true")
    monkeypatch.setenv("OMNI2_PUBLIC_AUDIT_ENABLED","true")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as c:
        home=c.get("/")
        assert home.status_code==200
        assert home.text.count('id="omni2-services"')==1
        assert 'id="omni2-workforce"' in home.text
        assert 'id="omni2-acquisition"' in home.text
        assert 'class="cinematic-stage"' in home.text and 'class="neon-dashboard"' in home.text
        for name in ("Website &amp; SEO Intelligence","Competitor Intelligence","Intelligent CRM &amp; Sales","Private Business Memory","Agency &amp; Branded Exports"):
            assert name in home.text
        assert "Ten specialists. One business objective." in home.text
        assert "No email, credit card or purchase required" in home.text
        solutions=c.get("/solutions")
        assert solutions.status_code==200 and 'id="omni2-services"' in solutions.text
        sub=c.get("/subscription")
        assert sub.status_code==200 and "Ten specialist roles" in sub.text
        assert "12 missions per month" in sub.text
        assert "USD / month" in sub.text and "$300" in sub.text
        assert c.post("/subscribe").status_code==403
        for path in ("/omni2","/website-audit","/assessment","/growth-scorecard","/solutions"):
            assert c.get(path).status_code==200,path
