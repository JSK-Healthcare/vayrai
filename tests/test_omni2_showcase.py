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
        assert 'href="/solutions"' in home.text and 'href="/omni2"' in home.text
        assert 'href="/workforce"' in home.text and 'href="/assessment"' in home.text
        assert "Specialist departments" in home.text and "Customer acquisition &amp; sales" in home.text
        assert "No card required" in home.text
        solutions=c.get("/solutions")
        assert solutions.status_code==200 and solutions.text.count('id="omni2-services"')==1
        for name in ("Website &amp; SEO Intelligence","Competitor Intelligence","Intelligent CRM &amp; Sales","Private Business Memory","Agency &amp; Branded Exports"):
            assert name in solutions.text
        omni=c.get("/omni2")
        assert omni.status_code==200
        assert 'id="omni2-form"' in omni.text and 'id="omni2-output"' in omni.text
        assert "No automatic publishing, telephone calls, charges or third-party account access" in omni.text
        sub=c.get("/subscription")
        assert sub.status_code==200 and "Ten specialist roles" in sub.text
        assert "12 missions per month" in sub.text
        assert "USD / month" in sub.text and "$300" in sub.text
        assert c.post("/subscribe").status_code==403
        for path in ("/omni2","/website-audit","/assessment","/growth-scorecard","/solutions"):
            assert c.get(path).status_code==200,path
