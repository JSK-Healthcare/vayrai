"""PostHog integration must never emit events without opt-in or approval."""
import asyncio
import json

import httpx
from fastapi.testclient import TestClient
from app import main, posthog_analytics as ph


def config(monkeypatch):
    monkeypatch.setenv("POSTHOG_ENABLED", "true")
    monkeypatch.setenv("POSTHOG_PRIVACY_REVIEWED", "true")
    monkeypatch.setenv("PRIVACY_TERMS_APPROVED", "true")
    monkeypatch.setenv("POSTHOG_PROJECT_TOKEN", "phc_" + "a" * 32)
    monkeypatch.setenv("POSTHOG_HOST", "https://us.i.posthog.com")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY", "false")


def test_disabled_by_default_and_untrusted_host(monkeypatch):
    monkeypatch.delenv("POSTHOG_ENABLED", raising=False)
    assert not ph.configured()
    config(monkeypatch)
    assert ph.configured()
    monkeypatch.setenv("POSTHOG_HOST", "https://attacker.example")
    assert not ph.configured()
    monkeypatch.setenv("POSTHOG_HOST", "https://us.i.posthog.com")
    monkeypatch.setenv("PRIVACY_TERMS_APPROVED", "false")
    assert not ph.configured()


def test_event_contains_only_random_id_hash_and_whitelisted_page(monkeypatch):
    config(monkeypatch)
    v = "A" * 32
    event = ph.page_payload("/assessment", v)
    assert event["event"] == "vayrai_assessment_page_view"
    assert event["properties"]["distinct_id"].startswith("anonymous:")
    assert v not in json.dumps(event)
    assert set(event["properties"]) == {"distinct_id", "page_category", "$process_person_profile"}
    assert all(key not in event["properties"] for key in ("email", "ip", "url", "referrer"))
    try:
        ph.page_payload("/portal?token=private", v)
        assert False, "Private path must never be exported"
    except ValueError:
        pass
    try:
        ph.page_payload("/assessment", "invalid")
        assert False, "Visitor IDs must be high-entropy"
    except ValueError:
        pass


def test_server_side_posthog_request(monkeypatch):
    config(monkeypatch)
    sent = []
    def fake_transport(request):
        sent.append((str(request.url), json.loads(request.content)))
        return httpx.Response(200, json={"status": 1})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(fake_transport)) as client:
            assert await ph.record_pageview("/", "a" * 32, client)
    asyncio.run(run())
    assert sent[0][0] == "https://us.i.posthog.com/i/v0/e/"
    assert sent[0][1]["event"] == "vayrai_homepage_view"


def test_only_consented_visitors_load_tracking_script_and_post(monkeypatch, tmp_path):
    config(monkeypatch)
    monkeypatch.setattr(main, "DATABASE", str(tmp_path / "posthog-test.db"))
    sent = []
    async def capture(path, visitor):
        sent.append((path, visitor))
        return True
    monkeypatch.setattr(main.posthog_analytics, "record_pageview", capture)
    with TestClient(main.app) as client:
        initial = client.get("/guides/business-automation")
        assert initial.status_code == 200
        assert "posthog_optin.js" not in initial.text
        unconsented = client.post("/analytics/track", json={"page": "/"})
        assert unconsented.status_code == 204
        assert sent == []
        client.cookies.set("va_analytics_consent", "yes")
        client.cookies.set("va_vid", "x" * 35)
        allowed = client.get("/guides/business-automation")
        assert allowed.status_code == 200
        assert 'src="/static/posthog_optin.js"' in allowed.text
        response = client.post("/analytics/track", json={"page": "/guides/business-automation"})
        assert response.status_code == 204
        assert sent == [("/guides/business-automation", "x" * 35)]
        assert client.post("/analytics/track", json={"page": "/portal?token=secret"}).status_code == 422
        client.cookies.set("va_analytics_consent", "no")
        denied = client.get("/guides/business-automation")
        assert "posthog_optin.js" not in denied.text


def test_demo_mode_blocks_all_posthog(monkeypatch, tmp_path):
    config(monkeypatch)
    monkeypatch.setattr(main, "DATABASE", str(tmp_path / "posthog-demo.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY", "true")
    with TestClient(main.app) as client:
        client.cookies.set("va_analytics_consent", "yes")
        assert "posthog_optin.js" not in client.get("/guides/business-automation").text
        assert client.post("/analytics/track", json={"page": "/"}).status_code == 403
