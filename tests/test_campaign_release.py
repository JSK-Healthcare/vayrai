from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app import customer_success, editorial, main, network_identity, publishing


def test_three_weeks_of_distinct_campaigns():
    histories = {channel: [] for channel in editorial.CHANNELS}
    for offset in range(21):
        story = editorial.story((date(2026, 12, 18) + timedelta(days=offset)).isoformat())
        for channel, history in histories.items():
            text = editorial.caption(story, channel)
            assert not editorial.review(text, channel, history)
            history.append(text)
    assert "repeated_copy" in editorial.review(histories["linkedin"][0], "linkedin", histories["linkedin"])


def test_consent_and_attributed_assessment_journey(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE", str(tmp_path / "funnel.db"))
    monkeypatch.setenv("CUSTOMER_SUCCESS_ENABLED", "true")
    origin = "https://www.vayrai.com"
    headers = {"origin": origin}
    with TestClient(main.app, base_url=origin) as client:
        assert client.get("/assessment?src=linkedin").status_code == 200
        assert "va_assessment_visitor" not in client.cookies
        assert client.post("/preferences/analytics", data={"choice":"accept"}).status_code == 403
        accepted = client.post("/preferences/analytics",
            data={"choice":"accept","assessment_source":"linkedin"}, headers=headers, follow_redirects=False)
        assert accepted.headers["location"] == "/assessment?src=linkedin"
        assert "va_vid" in client.cookies
        assert client.get(accepted.headers["location"]).status_code == 200
        assert client.get("/assessment?src=example%40private.invalid").status_code == 200
        client.get("/subscription?ref=assessment")
        client.post("/assessment/completed", headers=headers)
        client.get("/subscription?ref=assessment")
        with main.db() as connection:
            assert customer_success.sources(connection, datetime.now(timezone.utc)) == [
                {"source":"linkedin","entries":1,"completed":1,"plan_views":1}]
        client.post("/preferences/analytics", data={"choice":"decline"}, headers=headers)
        assert "va_vid" not in client.cookies
        assert "va_assessment_visitor" not in client.cookies


def test_tiktok_uses_separate_credentials(monkeypatch):
    monkeypatch.setattr(network_identity.base, "enabled", lambda: True)
    for key, value in {"CLIENT_ID":"production","CLIENT_SECRET":"prod-secret",
                       "SANDBOX_CLIENT_ID":"sandbox","SANDBOX_CLIENT_SECRET":"test-secret",
                       "IDENTITY_APPROVED":"true"}.items():
        monkeypatch.setenv("TIKTOK_"+key, value)
    assert network_identity.ready("TikTok")
    monkeypatch.setenv("TIKTOK_CLIENT_ID", "sandbox")
    assert not network_identity.ready("TikTok")
    assert "overlap" in network_identity.tiktok_status()


def test_receipt_is_provider_bound():
    assert publishing.valid_receipt("linkedin", "", "urn:li:ugcPost:123")
    assert not publishing.valid_receipt("linkedin", "", "urn:li:user:123")
    assert publishing.valid_receipt("facebook", "99999", "99999_123")
    assert not publishing.valid_receipt("facebook", "99999", "88888_123")
