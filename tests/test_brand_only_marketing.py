"""Brand-first acquisition works without a social account or a personal profile."""
from fastapi.testclient import TestClient
from app import main

def test_anonymous_brand_guide_and_sitemap(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"brand-seo.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    monkeypatch.setattr(main,"SITE","http://localhost:8000")
    monkeypatch.setenv("PUBLIC_SITE_URL","http://malicious.invalid")
    for name in ("SOCIAL_LINKEDIN_URL","SOCIAL_YOUTUBE_URL","SOCIAL_X_URL"):
        monkeypatch.delenv(name,raising=False)
    with TestClient(main.app) as client:
        guide=client.get("/guides/business-automation")
        assert guide.status_code==200
        assert "How to automate a small business" in guide.text
        assert "/assessment" in guide.text
        assert "Visit VAYRAI on LinkedIn" not in guide.text
        homepage=client.get("/")
        assert homepage.status_code==200
        assert "Visit VAYRAI on LinkedIn" not in homepage.text
        sitemap=client.get("/sitemap.xml")
        assert sitemap.status_code==200
        assert sitemap.headers["content-type"].startswith("application/xml")
        assert "https://vayrai.com/guides/business-automation" in sitemap.text
        assert "malicious.invalid" not in sitemap.text
        assert "/portal" not in sitemap.text
        robots=client.get("/robots.txt")
        assert robots.status_code==200
        assert "Sitemap: https://vayrai.com/sitemap.xml" in robots.text

def test_site_origin_is_not_user_controlled(monkeypatch):
    monkeypatch.setattr(main,"SITE","http://localhost:8000")
    monkeypatch.setenv("PUBLIC_SITE_URL","https://vayrai.com")
    assert main.public_marketing_origin()=="https://vayrai.com"
    monkeypatch.setenv("PUBLIC_SITE_URL","https://vayrai.com.attacker.test")
    assert main.public_marketing_origin()=="https://vayrai.com"
