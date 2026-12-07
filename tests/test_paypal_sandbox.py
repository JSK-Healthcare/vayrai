from fastapi.testclient import TestClient
from app import paypal_sandbox as sb

def test_default_disabled(monkeypatch):
    monkeypatch.setenv("PAYPAL_SANDBOX_TEST_ENABLED","false")
    with TestClient(sb.app) as c:
        assert c.get("/health").json()["live_payments"] is False
        assert c.post("/checkout",data={"key":"x","plan":"starter","consent":"yes"}).status_code==503
        assert c.post("/paypal/webhook",json={}).status_code==503
        assert c.post("/status",data={"key":"x"}).status_code==503

def test_live_mode_always_disabled(monkeypatch):
    monkeypatch.setenv("PAYPAL_MODE","live")
    monkeypatch.setenv("PAYPAL_SANDBOX_TEST_ENABLED","true")
    assert not sb.settings_ready()

def test_price_guard():
    plan={"status":"ACTIVE","billing_cycles":[{"tenure_type":"REGULAR","total_cycles":0,"frequency":{"interval_unit":"MONTH","interval_count":1},"pricing_scheme":{"fixed_price":{"currency_code":"USD","value":"199.00"}}}]}
    assert sb.plan_ok(plan,199)
    assert not sb.plan_ok(plan,399)
    plan["billing_cycles"][0]["total_cycles"]=1
    assert not sb.plan_ok(plan,199)

def test_configured_invalid_key_and_unsigned_event(monkeypatch):
    for k,v in {"PAYPAL_MODE":"sandbox","PAYPAL_SANDBOX_TEST_ENABLED":"true","SANDBOX_TEST_KEY":"x"*32,"PAYPAL_CLIENT_ID":"dummy","PAYPAL_CLIENT_SECRET":"dummy","PAYPAL_WEBHOOK_ID":"dummy","PAYPAL_PLAN_STARTER":"P-TEST","PAYPAL_PLAN_GROWTH":"P-TEST2","SANDBOX_BASE_URL":"https://vayrai-paypal-sandbox.onrender.com"}.items():monkeypatch.setenv(k,v)
    with TestClient(sb.app) as c:
        assert c.post("/checkout",data={"key":"wrong","plan":"starter","consent":"yes"}).status_code==403
        assert c.post("/paypal/webhook",json={"id":"test","resource":{}}).status_code==403
        assert c.post("/status",data={"key":"x"*32}).json()["ephemeral"] is True
