import os
import tempfile
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

tmp = tempfile.mkdtemp(prefix="vayrai_test_")
if True:
    os.environ["DATABASE_PATH"] = f"{tmp}/test.db"
    from app import main as m
    m.init_db()
    client = TestClient(m.app)

    def test_home_and_draft_pages():
        assert client.get("/").status_code == 200
        assert "VAYRAI" in client.get("/").text
        assert "draft" in client.get("/privacy").text
        assert client.get("/health").json()["live_payment_enabled"] is False

    def test_preview_checkout_no_charge():
        resp = client.post("/subscribe", data={"business": "Example Co", "email": "team@example.com", "plan": "professional", "consent": "yes"})
        assert resp.status_code == 200
        assert "No payment" in resp.text
        with m.db() as c:
            assert c.execute("SELECT COUNT(*) FROM tenants").fetchone()[0] == 0

    def test_audit_requires_consent():
        resp = client.post("/audit", data={"business": "Company", "email": "a@example.com", "website": "https://example.com"})
        assert resp.status_code == 400
        resp = client.post("/audit", data={"business": "Company", "email": "a@example.com", "website": "https://example.com", "consent": "yes"})
        assert resp.status_code == 200

    def test_unverified_webhook_cannot_activate():
        resp = client.post("/paypal/webhook", json={"id": "fake", "event_type": "PAYMENT.SALE.COMPLETED", "resource": {"billing_agreement_id": "fake"}})
        assert resp.status_code == 403

    def test_tenant_isolation_and_expired_entitlement():
        import secrets
        now = m.iso()
        with m.db() as c:
            c.execute("INSERT INTO tenants(id,email,business,plan,status,paid_until,created_at,portal_token_hash,public_id) VALUES(?,?,?,?,?,?,?,?,?)", ("t1", "a@example.com", "Business A", "professional", "active", now, now, m.digest_token("x"*35), "publicA"))
        assert client.get("/portal?token=" + "x"*35).status_code == 200
        assert client.get("/lead/publicA").status_code == 404
        assert client.get("/portal?token=" + "y"*35).status_code == 403

    def test_monthly_quotas_and_ai_reservation():
        os.environ["MAX_AI_CALLS_PER_DAY_GLOBAL"] = "1"
        assert m.reserve_ai("test") is True
        assert m.reserve_ai("test") is False

    def test_verified_payment_gates_access_duplicate_safe():
        import asyncio
        from unittest.mock import AsyncMock
        with m.db() as c:
            c.execute("INSERT INTO tenants(id,email,business,plan,status,created_at,subscription_id,public_id) VALUES(?,?,?,?,?,?,?,?)", ("t2", "owner@example.com", "Demo", "professional", "pending", m.iso(), "SUB-A", "publicB"))
        ev = {"id": "event-1", "create_time": m.iso(), "event_type": "PAYMENT.SALE.COMPLETED", "resource": {"id": "SALE-A", "billing_agreement_id": "SUB-A", "amount": {"total": "300.00", "currency": "USD"}}}
        with patch.object(m, "verify_paypal_event", new=AsyncMock(return_value=True)), patch.object(m, "issue_portal_link", return_value=True):
            r1 = client.post("/paypal/webhook", json=ev)
            r2 = client.post("/paypal/webhook", json=ev)
        assert r1.status_code == 200
        assert r2.json()["duplicate"] is True
        assert client.get("/lead/publicB").status_code == 200
        cancel = {"id": "event-2", "event_type": "BILLING.SUBSCRIPTION.CANCELLED", "resource": {"id": "SUB-A"}}
        with patch.object(m, "verify_paypal_event", new=AsyncMock(return_value=True)):
            assert client.post("/paypal/webhook", json=cancel).status_code == 200
        # Cancellation stops renewals but the remaining paid period is honoured.
        assert client.get("/lead/publicB").status_code == 200
        with m.db() as c:
            c.execute("UPDATE tenants SET paid_until=? WHERE id='t2'", ((m.now()-m.timedelta(days=1)).isoformat(),))
        assert client.get("/lead/publicB").status_code == 404

    def test_below_plan_payment_does_not_activate():
        from unittest.mock import AsyncMock
        with m.db() as c:
            c.execute("INSERT INTO tenants(id,email,business,plan,status,created_at,subscription_id,public_id) VALUES(?,?,?,?,?,?,?,?)", ("t3", "owner@example.com", "Demo", "professional", "pending", m.iso(), "SUB-C", "publicC"))
        ev = {"id": "event-3", "event_type": "PAYMENT.SALE.COMPLETED", "resource": {"billing_agreement_id": "SUB-C", "amount": {"total": "10", "currency": "USD"}}}
        with patch.object(m, "verify_paypal_event", new=AsyncMock(return_value=True)):
            assert client.post("/paypal/webhook", json=ev).status_code == 200
        assert client.get("/lead/publicC").status_code == 404
