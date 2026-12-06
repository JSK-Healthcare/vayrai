import pytest
from fastapi.testclient import TestClient
from app import main

def test_command_route_and_guard(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"command.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as client:
        r=client.get("/nexus/command")
        assert r.status_code==200
        for name in ("Command","Vision","Memory","Connect","Autopilot","Commerce","Intelligence"):
            assert name in r.text
        assert "media-src 'self' blob:" in r.headers["content-security-policy"]
        assert r.headers["cache-control"]=="no-store"
        js=client.get("/static/nexus-command.js")
        assert js.status_code==200
        assert "localStorage" in js.text
        assert "fetch(" not in js.text
        assert client.post("/nexus/command").status_code==403
        assert client.post("/subscribe").status_code==403
        assert client.post("/internal/brand-publishing/claim").status_code==403
        assert client.get("/portal/nexus").status_code==403
        assert "Command Centre" in client.get("/nexus").text
