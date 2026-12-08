"""Regression checks for VAYRAI's single $300 professional subscription."""
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app import main


def good_plan():
    return {
        "status": "ACTIVE",
        "billing_cycles": [{
            "tenure_type": "REGULAR",
            "total_cycles": 0,
            "frequency": {"interval_unit": "MONTH", "interval_count": 1},
            "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "300.00"}},
        }],
        "payment_preferences": {"setup_fee": {"value": "0.00"}},
        "taxes": {"percentage": "0"},
    }


def test_only_single_professional_plan():
    assert main.PLAN_PRICES == {"professional": 300}


def test_subscription_contract_rejects_drift():
    plan = good_plan()
    assert main.paypal_plan_contract_valid(plan)
    plan["billing_cycles"][0]["pricing_scheme"]["fixed_price"]["value"] = "299.00"
    assert not main.paypal_plan_contract_valid(plan)
    plan = good_plan()
    plan["billing_cycles"].insert(0, {"tenure_type": "TRIAL"})
    assert not main.paypal_plan_contract_valid(plan)
    plan = good_plan()
    plan["billing_cycles"][0]["frequency"]["interval_unit"] = "YEAR"
    assert not main.paypal_plan_contract_valid(plan)
    plan = good_plan()
    plan["payment_preferences"]["setup_fee"]["value"] = "300.00"
    assert not main.paypal_plan_contract_valid(plan)
    plan = good_plan()
    plan["taxes"]["percentage"] = "15"
    assert not main.paypal_plan_contract_valid(plan)


def test_paid_through_calendar_month():
    jan = datetime(2027, 1, 31, 12, tzinfo=timezone.utc)
    assert main.monthly_paid_until(jan) == datetime(2027, 2, 28, 12, tzinfo=timezone.utc)
    dec = datetime(2026, 12, 31, 10, tzinfo=timezone.utc)
    assert main.monthly_paid_until(dec) == datetime(2027, 1, 31, 10, tzinfo=timezone.utc)


def test_verified_event_timestamp_required():
    assert main.subscription_paid_until({"create_time": "2026-12-01T00:00:00Z"}) == datetime(2027, 1, 1, tzinfo=timezone.utc)
    try:
        main.subscription_paid_until({})
        assert False, "timestamp was accepted missing"
    except ValueError:
        pass


def test_cancel_honours_paid_period_only():
    future = (main.now() + timedelta(days=5)).isoformat()
    past = (main.now() - timedelta(days=5)).isoformat()
    tenant = {"status": "cancelled", "paused": 0, "paid_until": future}
    assert main.service_enabled(tenant) is True
    tenant["paid_until"] = past
    assert main.service_enabled(tenant) is False
    tenant["status"], tenant["paid_until"] = "suspended", future
    assert main.service_enabled(tenant) is False


def test_preview_site_cannot_charge(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DATABASE", str(tmp_path / "billing-test.db"))
    monkeypatch.setenv("PAYPAL_LIVE_BUTTON_ENABLED", "false")
    monkeypatch.setenv("BILLING_CHECKOUT_ENABLED", "false")
    monkeypatch.setenv("PAYPAL_MODE", "sandbox")
    with TestClient(main.app) as client:
        response = client.get("/subscription")
        assert response.status_code == 200
        assert "$300" in response.text
        assert "paypal.com/sdk/js" not in response.text
        assert client.get("/health").json()["live_payment_enabled"] is False
        post = client.post("/subscribe", data={"email": "test@example.com", "business": "Test Co", "plan": "professional", "consent": "yes"})
        assert post.status_code == 200
        assert "No payment or subscription was created" in post.text
