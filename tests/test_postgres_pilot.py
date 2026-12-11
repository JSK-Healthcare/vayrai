import pytest
from app import main

def pilot(monkeypatch):
    for k,v in {"VAYRAI_DATABASE_BACKEND":"postgres_pilot","APP_ENV":"production",
        "NEXUS_PUBLIC_DEMO_ONLY":"true","BILLING_CHECKOUT_ENABLED":"false",
        "AUTONOMY_ENABLED":"false","AUTONOMY_KILL_SWITCH":"true",
        "POSTHOG_ENABLED":"false","WORKFORCE_ENABLED":"false",
        "PAYPAL_LIVE_BUTTON_ENABLED":"false","GROWTH_DIRECTOR_SITE_PUBLISH_ENABLED":"false"}.items():
        monkeypatch.setenv(k,v)

def test_pilot_guard(monkeypatch):
    pilot(monkeypatch)
    assert main.database_backend()=="postgres_pilot"
    assert not main.payment_ready()
    for k,v in (("BILLING_CHECKOUT_ENABLED","true"),("AUTONOMY_ENABLED","true"),
        ("AUTONOMY_KILL_SWITCH","false"),("NEXUS_PUBLIC_DEMO_ONLY","false"),
        ("WORKFORCE_ENABLED","true"),("PAYPAL_LIVE_BUTTON_ENABLED","true"),
        ("GROWTH_DIRECTOR_SITE_PUBLISH_ENABLED","true"),("SOCIAL_PUBLISH_ENABLED","true"),
        ("NUrture_EMAIL_ENABLED".upper(),"true")):
        with monkeypatch.context() as m:
            m.setenv(k,v)
            with pytest.raises(RuntimeError):
                main.database_backend()

def test_pilot_routes_reject_customer_mutations(monkeypatch):
    from fastapi.testclient import TestClient
    pilot(monkeypatch)
    # Deliberately avoid startup and a real database in CI.
    client=TestClient(main.app)
    for path in ("/subscribe","/paypal/webhook","/audit","/internal/workforce/tick",
                 "/analytics/track","/portal/access","/internal/autonomy/cycle"):
        assert client.post(path).status_code==403
