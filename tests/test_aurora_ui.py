from fastapi.testclient import TestClient
from app import main

def test_aurora_home_and_dashboard(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"aurora.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as c:
        h=c.get("/")
        assert h.status_code==200
        assert "vayrai-orbital-v.svg" in h.text and "vayrai-wordmark.svg" in h.text and "core-platform" in h.text
        assert 'href="/assessment"' in h.text and "Start free assessment" in h.text
        assert "$300" in h.text and "$199" not in h.text and "$399" not in h.text
        assert "10,000+" not in h.text and "$29 " not in h.text
        w=c.get("/workforce?industry=retail&objective=campaign&channel=linkedin")
        assert w.status_code==200
        assert "command-deck" in w.text and "deck-chatlog" in w.text
        assert w.text.count('class="deck-agent"')==7
        assert "Awaiting review" in w.text and "0 external actions" in w.text
        assert c.get("/static/aurora-core.svg").status_code==200
        style=c.get("/static/aurora.css")
        assert style.status_code==200 and "prefers-reduced-motion" in style.text
        assert c.get("/static/aurora-assistant.js").status_code==200
        for k in ("report","creative","calendar","json"):
            assert c.get("/workforce/export",params={"kind":k}).status_code==200
        assessment=c.get("/assessment")
        assert assessment.status_code==200
        for control in ("view-sample","week-tracker","unit-margin","leave-sample","assessment-subscribe"):
            assert assessment.text.count(f'id="{control}"')==1
        assert c.get("/intelligence/try").status_code==200
        assert c.post("/subscribe").status_code==403
        assert c.get("/portal/workforce").status_code==403
