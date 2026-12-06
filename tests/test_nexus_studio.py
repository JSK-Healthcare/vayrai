from fastapi.testclient import TestClient
import pytest
from app import main,nexus_studio

def test_catalog_and_roles():
    assert len(nexus_studio.catalog())==6
    assert nexus_studio.permission("editor","draft")
    assert not nexus_studio.permission("editor","manage_billing")
    for role in nexus_studio.ROLES:
        assert not nexus_studio.permission(role,"publish")
        assert not nexus_studio.permission(role,"charge")
    with pytest.raises(ValueError):nexus_studio.permission("unknown","view")

def test_studio_routes(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"studio.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as c:
        r=c.get("/nexus/studio")
        assert r.status_code==200
        for s in ("Creator","Research","Voice","Builder","Marketplace","Enterprise"):
            assert s in r.text
        assert r.headers["cache-control"]=="no-store"
        assert "img-src 'self' blob:" in r.headers["content-security-policy"]
        assert c.get("/static/nexus-studio.js").status_code==200
        assert c.post("/nexus/studio").status_code==403
        assert c.post("/subscribe").status_code==403
        assert c.get("/portal/nexus/intelligence").status_code==403
        assert c.get("/internal/nexus/integrations/github").status_code==403
