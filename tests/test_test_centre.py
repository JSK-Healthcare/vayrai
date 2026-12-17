from fastapi.testclient import TestClient
from app import main

def test_all_public_tools_available(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"test-centre.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    monkeypatch.setenv("PUBLIC_AI_PREWARM_ENABLED","false")
    monkeypatch.setenv("PUBLIC_RESEARCH_PREWARM","false")
    with TestClient(main.app) as c:
        home=c.get("/")
        assert home.status_code==200
        assert 'href="/test-centre"' in home.text
        assert "<span class=\"hero-slogan\">AI-powered business growth</span>" in home.text
        test=c.get("/test-centre")
        assert test.status_code==200
        assert test.text.count("Open and test")==19
        for route in ("/assessment","/intelligence/try","/workforce","/solutions","/social","/research","/nexus/studio","/nexus/omni","/nexus/command","/nexus","/nexus/lab","/agent-os","/content-studio","/growth-scorecard","/value","/operations","/subscription"):
            assert c.get(route).status_code==200,route
        for route in ("/portal","/portal/operations","/internal/launch/readiness"):
            assert c.get(route).status_code==403,route
        assert c.post("/subscribe").status_code==403
