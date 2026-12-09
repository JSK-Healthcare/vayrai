import asyncio
from unittest.mock import AsyncMock, MagicMock
from app import paypal_preflight

def test_missing_configuration(monkeypatch):
    for k in paypal_preflight.REQUIRED:
        monkeypatch.delenv(k, raising=False)
    assert "PAYPAL_CLIENT_SECRET" in asyncio.run(paypal_preflight.check("live","https://vayrai.com",lambda _:True))

def test_read_only(monkeypatch):
    for k,v in zip(paypal_preflight.REQUIRED,("test-client","test-secret","P-TEST","WH123")):
        monkeypatch.setenv(k,v)
    client=MagicMock()
    c=client.return_value.__aenter__.return_value
    t,plan,hook=MagicMock(),MagicMock(),MagicMock()
    t.json.return_value={"access_token":"test-token"}
    plan.json.return_value={"status":"ACTIVE"}
    hook.json.return_value={"url":"https://vayrai.com/paypal/webhook","event_types":[{"name":"*"}]}
    c.post=AsyncMock(return_value=t)
    c.get=AsyncMock(side_effect=[plan,hook])
    monkeypatch.setattr(paypal_preflight.httpx,"AsyncClient",client)
    assert asyncio.run(paypal_preflight.check("live","https://vayrai.com",lambda _:True))=="provider_configuration_verified_not_end_to_end"
    assert c.post.await_count==1 and c.post.call_args.args[0].endswith("/v1/oauth2/token")
    assert c.get.await_count==2
