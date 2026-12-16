import asyncio
import httpx,pytest
from app import shopify_pilot as sp
def test_shopify_pilot(monkeypatch):
    monkeypatch.setattr(sp.pilot_access,"enabled",lambda:True)
    for k,v in {"SHOPIFY_PILOT_READ_ENABLED":"true","SHOPIFY_PILOT_CLIENT_ID":"test","SHOPIFY_PILOT_CLIENT_SECRET":"synthetic"}.items():monkeypatch.setenv(k,v)
    calls=[]
    def mock(r):
        calls.append(r.url.path)
        assert r.url.host==sp.SHOP=="93zb8t-si.myshopify.com"
        assert r.url.scheme=="https"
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

def test_production_portal_link_generation_executes(monkeypatch):
    import ast, pathlib, contextlib, datetime, os, secrets
    from urllib.parse import quote
    tree=ast.parse(pathlib.Path("app/main.py").read_text())
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="issue_portal_link")
    delivered=[]
    class DB:
        def execute(self,sql,args):
            return self
        def fetchone(self):
            return {"email":"synthetic@example.invalid","business":"Synthetic tenant"}
    @contextlib.contextmanager
    def db():
        yield DB()
    monkeypatch.setenv("APP_ENV","production")
    from types import SimpleNamespace
    ns={"secrets":secrets,"os":os,"SITE":"https://vayrai-nexus-preview.onrender.com","quote":quote,
        "db":db,"service_enabled":lambda t:True,"digest_token":lambda t:"synthetic-hash",
        "now":lambda:datetime.datetime.now(datetime.timezone.utc),"timedelta":datetime.timedelta,
        "pilot_access":SimpleNamespace(is_pilot=lambda t:True),
        "send_mail":lambda dest,subject,body: delivered.append(body) or True}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),"<portal-link-test>","exec"),ns)
    assert ns["issue_portal_link"]("synthetic-tenant")
    assert len(delivered)==1 and "https://www.vayrai.com/portal?token=" in delivered[0]
    assert "https://www.vayrai.com/portal/access" in delivered[0]
    assert "onrender.com/portal" not in delivered[0]

def test_certification_is_bounded_and_entitlement_scoped(monkeypatch,capsys):
    import contextlib
    from app import pilot_certification as pc
    reserved=set();calls=[]
    @contextlib.contextmanager
    def db():
        yield object()
    def reserve(c,key):
        if key in reserved:return False
        reserved.add(key);return True
    async def no_sleep(seconds):pass
    async def observe(tenant):
        assert tenant==pc.pilot_access.ID
        calls.append("shopify")
        return {"provenance":"provider_response"}
    def link(tenant):
        assert tenant==pc.pilot_access.ID
        calls.append("email")
        return True
    monkeypatch.setattr(pc.asyncio,"sleep",no_sleep)
    monkeypatch.setattr(pc.commercial_growth,"reserve_once",reserve)
    monkeypatch.setattr(pc.pilot_access,"eligible",lambda c,t:True)
    monkeypatch.setattr(pc.shopify_pilot,"ready",lambda t:True)
    monkeypatch.setattr(pc.shopify_pilot,"observe",observe)
    monkeypatch.setenv("JSK_CERTIFICATION_20261216","false")
    asyncio.run(pc.run(db,link,lambda:True))
    assert calls==[]
    monkeypatch.setenv("JSK_CERTIFICATION_20261216","true")
    asyncio.run(pc.run(db,link,lambda:True))
    asyncio.run(pc.run(db,link,lambda:True))
    assert calls==["email","shopify"]
    assert "shopify=passed" in capsys.readouterr().out

def test_safe_shopify_diagnostics(monkeypatch):
    from app import shopify_pilot as sp
    monkeypatch.setattr(sp.pilot_access,"enabled",lambda:True)
    for k,v in {"SHOPIFY_PILOT_READ_ENABLED":"true","SHOPIFY_PILOT_CLIENT_ID":"synthetic","SHOPIFY_PILOT_CLIENT_SECRET":"synthetic-secret"}.items():monkeypatch.setenv(k,v)
    async def check(status,body,code):
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(status,json=body))) as h:
            with pytest.raises(sp.PilotError) as caught:
                await sp.observe(sp.pilot_access.ID,h)
            assert caught.value.code==code
            assert "synthetic-secret" not in str(caught.value)
    asyncio.run(check(401,{"error":"invalid_client","error_description":"synthetic-secret"},"invalid_client"))
    asyncio.run(check(403,{"error":"shop_not_permitted"},"shop_not_permitted"))
    asyncio.run(check(401,{"error":"synthetic-secret"},"token_http_401"))
    asyncio.run(check(200,{"access_token":"synthetic_token_123456789","scope":"write_products"},"scope_mismatch"))

def test_shopify_plain_text_and_missing_app_diagnostics(monkeypatch):
    monkeypatch.setattr(sp.pilot_access,"enabled",lambda:True)
    for k,v in {"SHOPIFY_PILOT_READ_ENABLED":"true","SHOPIFY_PILOT_CLIENT_ID":" synthetic ","SHOPIFY_PILOT_CLIENT_SECRET":" synthetic-secret "}.items():monkeypatch.setenv(k,v)
    async def check(response,expected):
        def handler(request):
            from urllib.parse import parse_qs
            form=parse_qs(request.content.decode())
            assert form["client_id"]==["synthetic"]
            assert form["client_secret"]==["synthetic-secret"]
            return response
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as h:
            with pytest.raises(sp.PilotError) as caught:
                await sp.observe(sp.pilot_access.ID,h)
            assert caught.value.code==expected
    asyncio.run(check(httpx.Response(400,text="Oauth error application_cannot_be_found: synthetic-secret"),"application_cannot_be_found"))
    asyncio.run(check(httpx.Response(400,json={"error":"app_not_installed"}),"app_not_installed"))

    asyncio.run(check(httpx.Response(400,json={"errors":["shop_not_permitted: synthetic-secret"]}),"shop_not_permitted"))
    asyncio.run(check(httpx.Response(400,text="<p>Invalid client secret: synthetic-secret</p>"),"invalid_client"))
    asyncio.run(check(httpx.Response(400,text="synthetic-secret"),"token_http_400"))

def test_private_commerce_route_renders_or_redirects(monkeypatch):
    """Exercise the deployed handler body without starting any production jobs."""
    import ast, contextlib, pathlib
    from urllib.parse import quote
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.responses import HTMLResponse, RedirectResponse
    from jinja2 import Environment, FileSystemLoader, select_autoescape
    tree = ast.parse(pathlib.Path("app/main.py").read_text())
    handler = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef)
                   and n.name == "commerce_pilot_page")
    app = FastAPI()
    env = Environment(loader=FileSystemLoader("app/templates"), autoescape=select_autoescape())
    def page(name, request, **data):
        template = env.get_template(name)
        return HTMLResponse("".join(template.blocks["content"](template.new_context(data))))
    def nexus_tenant(token):
        if token != "synthetic+token":
            raise HTTPException(403)
        return {"id": sp.pilot_access.ID}
    monkeypatch.setattr(sp.pilot_access, "eligible", lambda c, t: True)
    monkeypatch.setattr(sp, "ready", lambda t: True)
    scope = dict(locals(), __package__="app", db=contextlib.nullcontext, pilot_access=sp.pilot_access)
    exec(compile(ast.Module(body=[handler], type_ignores=[]), "app/main.py", "exec"), scope)
    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="https://www.vayrai.com") as client:
            route = "/portal/commerce"
            assert (await client.get(route)).status_code == 403
            params = {"token": "synthetic+token"}
            redirect = await client.get("https://vayrai.com"+route, params=params)
            assert redirect.status_code == 303
            assert redirect.headers["location"] == "https://www.vayrai.com/portal/commerce?token=synthetic%2Btoken"
            assert redirect.headers["cache-control"] == "no-store"
            response = await client.get(route, params=params)
            assert response.status_code == 200
            assert "Shopify catalogue connection" in response.text
            assert 'action="/portal/commerce/verify"' in response.text
            assert 'name="consent" value="yes"' in response.text
            monkeypatch.setattr(sp, "ready", lambda t: False)
            unavailable = await client.get(route, params=params)
            assert "Awaiting merchant" in unavailable.text and "<form" not in unavailable.text
            monkeypatch.setattr(sp.pilot_access, "eligible", lambda c, t: False)
            assert (await client.get(route, params=params)).status_code == 403
    asyncio.run(check())
def test_installation_check_rejects_unrelated_client():
    from app.pilot_certification import installation_matches
    assert not installation_matches("")
    assert not installation_matches("synthetic-client")
