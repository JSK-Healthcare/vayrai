from fastapi.testclient import TestClient
from app import main
import base64
from pathlib import Path
def test_neon_home_reference(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"neon.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    monkeypatch.setenv("PUBLIC_RESEARCH_PREWARM","false")
    monkeypatch.setenv("PUBLIC_AI_PREWARM_ENABLED","false")
    with TestClient(main.app) as c:
        r=c.get("/")
        assert r.status_code==200
        assert "VAYRAI<br><em>AI-powered</em><br>business growth." in r.text
        assert r.text.count('class="neon-solution neon-panel neon-')==5
        assert r.text.count('class="neon-feature neon-panel"')==6
        assert r.text.count('class="neon-panel neon-insight"')==3
        assert "Illustrative workspace" in r.text
        assert "Illustrative chart" in r.text
        assert "10,000+" not in r.text and "+37%" not in r.text and "4.8/5" not in r.text
        assert 'href="/test-centre"' in r.text and 'href="/value#roi"' in r.text
        assert 'id="social-channels"' in r.text and 'id="customer-automation"' in r.text
        for path in ("/static/neon-home.css","/static/neon-reference-portrait.svg","/static/neon-wave.svg","/test-centre","/subscription","/assessment","/workforce","/nexus/studio","/intelligence/try"):
            assert c.get(path).status_code==200,path
        img=c.get("/static/neon-reference-portrait.svg").text.split("base64,",1)[1].split('"',1)[0]
        raw=base64.b64decode(img,validate=True)
        assert raw[:4]==b"RIFF" and raw[8:12]==b"WEBP" and len(raw)==3642
        assert c.post("/subscribe").status_code==403
