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
        assert "<title>VAYRAI | Free business growth assessment | AI-powered business growth</title>" in r.text
        assert 'href="/assessment#example"' in r.text
        assert "<span class=\"hero-slogan\">AI-powered business growth</span>" in r.text
        assert r.text.count('class="neon-solution neon-panel neon-')==5
        assert r.text.count('class="neon-feature neon-panel"')==6
        assert r.text.count('class="neon-panel neon-insight"')==3
        assert "Illustrative workspace" in r.text
        assert "Illustrative chart" in r.text
        assert "10,000+" not in r.text and "+37%" not in r.text and "4.8/5" not in r.text
        assert 'href="/test-centre"' in r.text and 'href="/value#roi"' in r.text
        assert 'id="social-channels"' in r.text and 'id="customer-automation"' in r.text
        for path in ("/static/neon-home.css","/static/vayrai-orbital-v.svg","/static/vayrai-wordmark.svg","/test-centre","/subscription","/assessment","/workforce","/nexus/studio","/intelligence/try"):
            assert c.get(path).status_code==200,path
        assert 'class="hero-wordmark" src="/static/vayrai-wordmark.svg"' in r.text
        assert 'class="cinematic-stage"' in r.text
        logo=c.get("/static/vayrai-official-brand.webp")
        assert logo.status_code==200 and logo.content[:4]==b"RIFF" and logo.content[8:12]==b"WEBP"
        for asset in ("vayrai-wordmark.svg","vayrai-orbital-v.svg"):
            svg=c.get("/static/"+asset).text
            assert "<svg" in svg
            payload=svg.split("base64,",1)[1].split('"',1)[0]
            assert base64.b64decode(payload,validate=True)==logo.content
        assert c.post("/subscribe").status_code==403
