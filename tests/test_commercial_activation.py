from contextlib import contextmanager
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from app import main


def configured_checkout(monkeypatch):
    monkeypatch.setattr(main, "PP_MODE", "live")
    monkeypatch.setattr(main, "SITE", "https://vayrai.example")
    monkeypatch.setattr(main, "smtp_configured", lambda: True)
    for name in ("LEGAL_APPROVED", "PRIVACY_TERMS_APPROVED", "PAYPAL_WEBHOOK_TESTED",
                 "PAYPAL_BILLING_RECONCILED", "PORTAL_SECURITY_REVIEWED",
                 "CANCELLATION_REFUND_TESTED", "DATABASE_BACKUP_VERIFIED",
                 "HOSTING_SECURITY_TESTED", "BILLING_CHECKOUT_ENABLED",
                 "PAYPAL_LIVE_BUTTON_ENABLED"):
        monkeypatch.setenv(name, "true")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("PAYPAL_MODE", "live")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY", "false")
    monkeypatch.setenv("PAYPAL_CLIENT_ID", "synthetic")
    monkeypatch.setenv("PAYPAL_CLIENT_SECRET", "synthetic")
    monkeypatch.setenv("PAYPAL_WEBHOOK_ID", "synthetic")
    monkeypatch.setenv("PAYPAL_PLAN_PRO", main.PRO_PLAN_ID)


def test_demo_mode_blocks_backend_checkout(monkeypatch):
    configured_checkout(monkeypatch)
    assert main.payment_ready()
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY", "true")
    assert not main.payment_ready()


def test_subscription_page_requires_backend_credentials(monkeypatch):
    configured_checkout(monkeypatch)
    monkeypatch.delenv("PAYPAL_WEBHOOK_ID")
    assert not main.payment_ready()
    client = TestClient(main.app)
    response = client.get("/subscription")
    assert response.status_code == 200
    assert 'action="/subscribe"' not in response.text


@pytest.mark.parametrize("status,paused,expires", [
    ("pending", 0, 1), ("active", 1, 1), ("active", 0, -1),
    ("past_due", 0, 1), ("cancelled", 0, -1),
])
def test_onboarding_link_denied_without_paid_entitlement(monkeypatch, status, paused, expires):
    tenant = {"email": "synthetic@example.invalid", "status": status,
              "paused": paused, "paid_until": (main.now() + timedelta(days=expires)).isoformat()}

    class Connection:
        def execute(self, query, args):
            assert query.startswith("SELECT")
            return self
        def fetchone(self):
            return tenant

    @contextmanager
    def fake_db():
        yield Connection()

    monkeypatch.setattr(main, "db", fake_db)
    monkeypatch.setattr(main, "send_mail", lambda *a: pytest.fail("No email may be sent"))
    assert main.issue_portal_link("synthetic") is False
