from fastapi.testclient import TestClient
from app import main
import base64

def test_neon_home_reference(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"neon.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    monkeypatch.setenv("PUBLIC_RESEARCH_PREWARM","false")
    monkeypatch.setenv("PUBLIC_AI_PREWARM_ENABLED","false")
    with TestClient(main.app) as c:
        r=c.get("/")
        assert r.status_code==200
        assert "AI-powered<br><span>business growth</span>" in r.text
        assert r.text.count('class="vc-cap-card"')==8
        assert "Autonomous content creation" in r.text and "Social media management" in r.text
        assert "Daily executive reporting" in r.text and "Publishing, replies, outreach and spending require" in r.text
        assert r.text.count("data-department=")==10
        assert r.text.count("data-stage=")==5
        assert 'id="vc-goal"' in r.text and 'id="vc-period"' in r.text
        assert "Sample enquiries" in r.text
        assert "10,000+" not in r.text and "+247%" not in r.text and "+37%" not in r.text
        assert 'href="/assessment#example"' in r.text
        for path in ("/static/command-centre.css","/static/command-centre.js","/static/vayrai-orbital-v.svg","/static/vayrai-wordmark.svg","/test-centre","/subscription","/assessment","/workforce","/nexus/studio","/intelligence/try","/privacy","/terms","/data-processing"):
            assert c.get(path).status_code==200,path
        logo=c.get("/static/vayrai-official-brand.webp")
        assert logo.status_code==200 and logo.content[:4]==b"RIFF" and logo.content[8:12]==b"WEBP"
        for asset in ("vayrai-wordmark.svg","vayrai-orbital-v.svg"):
            svg=c.get("/static/"+asset).text
            payload=svg.split("base64,",1)[1].split('"',1)[0]
            assert base64.b64decode(payload,validate=True)==logo.content
        assert c.post("/subscribe").status_code==403
