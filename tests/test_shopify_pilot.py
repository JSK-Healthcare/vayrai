import asyncio
import httpx,pytest
from app import shopify_pilot as sp
def test_shopify_pilot(monkeypatch):
    monkeypatch.setattr(sp.pilot_access,"enabled",lambda:True)
    for k,v in {"SHOPIFY_PILOT_READ_ENABLED":"true","SHOPIFY_PILOT_CLIENT_ID":"test","SHOPIFY_PILOT_CLIENT_SECRET":"synthetic"}.items():monkeypatch.setenv(k,v)
    calls=[]
    def mock(r):
        calls.append(r.url.path)
        assert r.url.host==sp.SHOP
        if r.url.path.endswith("/access_token"):return httpx.Response(200,json={"access_token":"synthetic_token_123456789","scope":"read_products"})
        assert r.headers["X-Shopify-Access-Token"]=="synthetic_token_123456789"
        assert "mutation" not in r.content.decode()
        return httpx.Response(200,json={"data":{"shop":{"currencyCode":"ZAR"},"productsCount":{"count":85,"precision":"EXACT"}}})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as h:
            with pytest.raises(ValueError):await sp.observe("other",h)
            out=await sp.observe(sp.pilot_access.ID,h)
            assert out["product_count"]==85 and out["provenance"]=="provider_response"
    asyncio.run(run());assert len(calls)==2
