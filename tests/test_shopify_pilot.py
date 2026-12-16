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

def test_commerce_form_explicit_consent():
    from jinja2 import Environment, FileSystemLoader
    from html.parser import HTMLParser
    class FormParser(HTMLParser):
        def __init__(self):
            super().__init__();self.forms=[];self.current=None
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if tag=="form":
                self.current={"attrs":a,"fields":[]};self.forms.append(self.current)
            elif self.current is not None and tag in ("button","input"):self.current["fields"].append((tag,a))
        def handle_endtag(self,tag):
            if tag=="form":self.current=None
    env=Environment(loader=FileSystemLoader("app/templates"))
    # Only render the inherited content block; no real tenant or access token.
    template=env.get_template("commerce_pilot.html")
    def render(ready):
        parser=FormParser();parser.feed("".join(template.blocks["content"](template.new_context({"ready":ready,"token":"synthetic-private-token","report":None,"error":None}))))
        return parser.forms
    assert not render(False)
    forms=render(True);assert len(forms)==1
    form=forms[0];assert form["attrs"]["method"]=="post" and form["attrs"]["action"]=="/portal/commerce/verify"
    assert any(tag=="input" and a.get("type")=="hidden" and a.get("name")=="token" for tag,a in form["fields"])
    assert any(tag=="button" and a.get("type")=="submit" and a.get("name")=="consent" and a.get("value")=="yes" for tag,a in form["fields"])
    assert not any("required" in a for tag,a in form["fields"])
