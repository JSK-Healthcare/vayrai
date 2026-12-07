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


def test_sandbox_provision_reuses_verified_hook(monkeypatch,capsys):
    for k,v in {"PAYPAL_MODE":"sandbox","PAYPAL_SANDBOX_PROVISION":"true","PAYPAL_SANDBOX_TEST_ENABLED":"false","SANDBOX_BASE_URL":"https://vayrai-paypal-sandbox.onrender.com","PAYPAL_CLIENT_ID":"fake-id","PAYPAL_CLIENT_SECRET":"fake-secret"}.items():monkeypatch.setenv(k,v)
    monkeypatch.setattr(sb,"provision_plans",lambda creds:("never-print-token",{"STARTER":"P-A","GROWTH":"P-B"}))
    hook={"id":"WH-1","url":sb.WEBHOOK_URL,"event_types":[{"name":x} for x in sb.REQUIRED_EVENTS]}
    calls=[]
    def mock(path,token,body=None,request_id=None):
        calls.append((path,body))
        assert token=="never-print-token"
        return {"webhooks":[hook]} if path.endswith("/webhooks") else hook
    monkeypatch.setattr(sb,"sandbox_request",mock)
    sb.provision_sandbox()
    out=capsys.readouterr().out
    assert "provisioning verified" in out and "PAYPAL_WEBHOOK_ID=WH-1" in out
    assert "never-print-token" not in out and "fake-secret" not in out
    assert len(calls)==2 and all(body is None for _,body in calls)
    assert not sb.settings_ready()

def test_sandbox_provision_refuses_live_or_enabled_checkout(monkeypatch):
    monkeypatch.setenv("PAYPAL_SANDBOX_PROVISION","true")
    monkeypatch.setenv("PAYPAL_MODE","live")
    monkeypatch.setenv("PAYPAL_SANDBOX_TEST_ENABLED","false")
    monkeypatch.setattr(sb,"provision_plans",lambda creds: (_ for _ in ()).throw(AssertionError("must not call PayPal")))
    sb.provision_sandbox()
    monkeypatch.setenv("PAYPAL_MODE","sandbox")
    monkeypatch.setenv("PAYPAL_SANDBOX_TEST_ENABLED","true")
    sb.provision_sandbox()
