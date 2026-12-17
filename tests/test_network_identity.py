import asyncio
import ast
import sqlite3
from contextlib import nullcontext
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from cryptography.fernet import Fernet
from jinja2 import Environment
from app import network_identity as net, social_connections as sc


@pytest.fixture
def storage(monkeypatch):
    db = sqlite3.connect(":memory:",isolation_level=None)
    db.row_factory = sqlite3.Row
    key = Fernet(Fernet.generate_key())
    monkeypatch.setattr(net.base,"store",lambda:nullcontext(db))
    monkeypatch.setattr(net.base,"enabled",lambda:True)
    monkeypatch.setattr(net.base.nexus_intelligence,"cipher",lambda:key,raising=False)
    monkeypatch.setenv("META_GRAPH_VERSION","v23.0")
    monkeypatch.setenv("WHATSAPP_LOGIN_CONFIG_ID","123456")
    for name in net.PROVIDERS:
        monkeypatch.setenv(name.upper()+"_IDENTITY_APPROVED","true")
        monkeypatch.setenv(name.upper()+"_CLIENT_ID","client")
        monkeypatch.setenv(name.upper()+"_CLIENT_SECRET","s"*32)
    return db


@pytest.mark.parametrize("name",list(net.PROVIDERS))
def test_flow(storage,monkeypatch,name):
    url,cookie=net.start("a",name,"1234567")
    args=parse_qs(urlsplit(url).query)
    state=args["state"][0]
    assert args["redirect_uri"]==[net.callback(name)]
    assert "s"*32 not in url
    with pytest.raises(ValueError):
        net.take(name,state,"x"*43)
    other="X" if name!="X" else "TikTok"
    with pytest.raises(ValueError):
        net.take(other,state,cookie)
    tenant,payload=net.take(name,state,cookie)
    assert tenant=="a"
    with pytest.raises(ValueError):
        net.take(name,state,cookie)

    token="test-token"*6
    requests=[]
    def mock(req):
        requests.append(req)
        assert req.url.scheme=="https"
        assert token not in str(req.url)
        if len(requests)==1:
            assert req.method=="POST"
            if name in ("X","Mastodon"):
                assert b"code_verifier" in req.content and args["code_challenge_method"]==["S256"]
            return httpx.Response(200,json={"access_token":token,"open_id":"123456"})
        assert req.headers["Authorization"]=="Bearer "+token
        assert req.method=="GET" or (name=="Snapchat" and b"externalId" in req.content)
        return httpx.Response(200,json={
            "TikTok":{"data":{"user":{"open_id":"123456"}},"error":{"code":"ok"}},
            "X":{"data":{"id":"123456"}},"Twitch":{"user_id":"123456","client_id":"client"},
            "Snapchat":{"data":{"me":{"externalId":"123456"}}},"Pinterest":{"username":"123456"},
            "Reddit":{"id":"123456"},"Mastodon":{"id":"123456"},"WhatsApp":{"data":[{"id":"123456"}]}
        }[name])
    client=httpx.AsyncClient
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:client(transport=httpx.MockTransport(mock),**kw))
    uid=asyncio.run(net.verify(name,"valid-code",payload))
    assert uid=="123456" and len(requests)==2
    net.save("a",name,uid)
    assert name in net.listing("a") and not net.listing("b")
    assert token not in str(list(storage.iterdump()))
    net.remove("b",name)
    assert name in net.listing("a")
    net.remove("a",name)
    assert not net.listing("a")


def test_expired_and_unapproved(storage,monkeypatch):
    url,cookie=net.start("a","X")
    storage.execute("UPDATE network_auth SET expires=0")
    with pytest.raises(ValueError):
        net.take("X",parse_qs(urlsplit(url).query)["state"][0],cookie)
    monkeypatch.delenv("X_IDENTITY_APPROVED")
    with pytest.raises(ValueError):
        net.start("a","X")
    with pytest.raises(ValueError):
        net.start("a","WhatsApp","bad")
    with pytest.raises(ValueError):
        net.start("a","unknown")


def test_commercial_access_and_ui(storage):
    root=Path(__file__).resolve().parents[1]/"app"
    tree=ast.parse((root/"main.py").read_text())
    gate=next(n for n in tree.body if getattr(n,"name","")=="security_headers")
    allowed=next(ast.literal_eval(n.value) for n in ast.walk(gate) if isinstance(n,ast.Assign)
                 and getattr(n.targets[0],"id","")=="allowed_posts")
    assert {"/portal/social/identity","/portal/social/channel","/portal/social/channel/send"} <= allowed
    rows=sc.catalog({"accounts":[]},{"accounts":[]},[],tenant_id="a")
    assert len(rows)==16
    template=(root/"templates/tenant_social.html").read_text().replace("{% extends 'base.html' %}","")
    html=Environment(autoescape=True).from_string(template).render(providers=rows,token="demo",data={},extra={})
    for name in net.PROVIDERS:
        assert "Verify with "+name in html
    assert html.count('action="/portal/social/channel"')==2


@pytest.mark.parametrize("name",["Discord","Telegram"])
@pytest.mark.parametrize("timeout",[False,True])
def test_one_off_delivery(storage,monkeypatch,name,timeout):
    from app import channel_links as links
    import json
    target="2"*18 if name=="Discord" else "-10012345678"
    hook="1"*18
    credential=("https://discord.com/api/webhooks/"+hook+"/"+"x"*60 if name=="Discord"
                else "123456:"+"x"*35)
    sent=[]
    def mock(req):
        if req.method=="GET":
            return httpx.Response(200,json=dict(id=hook,type=1,channel_id=target,guild_id="3"*18))
        method=req.url.path.split("/")[-1]
        if req.url.host=="api.telegram.org" and method!="sendMessage":
            data={"getMe":dict(id=123456,is_bot=True),
                  "getChat":dict(id=int(target),type="channel"),
                  "getChatMember":dict(status="administrator",user={"id":123456},can_post_messages=True)}
            return httpx.Response(200,json=dict(ok=True,result=data[method]))
        sent.append(json.loads(req.content))
        if timeout:
            raise httpx.ReadTimeout("mock")
        if name=="Discord":
            return httpx.Response(200,json=dict(channel_id=target,id="12345"))
        return httpx.Response(200,json=dict(ok=True,result=dict(chat=dict(id=int(target)),message_id=12345)))
    client=httpx.AsyncClient
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:client(transport=httpx.MockTransport(mock),**kw))
    asyncio.run(links.connect("a",name,credential,target))
    def send(t,d):
        return asyncio.run(links.send_once(t,name,d,"Test only"))
    with pytest.raises(ValueError):
        send("b",target)
    with pytest.raises(ValueError):
        send("a","999")
    assert not sent
    if timeout:
        with pytest.raises(httpx.ReadTimeout):
            send("a",target)
    else:
        assert send("a",target)=="12345"
    with pytest.raises(ValueError):
        send("a",target)
    assert len(sent)==1
    if name=="Discord":
        assert sent[0]["allowed_mentions"]=={"parse":[]}
    links.remove("a",name)
    with pytest.raises(ValueError):
        send("a",target)


def test_route_requires_consent_and_active_tenant(monkeypatch):
    from fastapi import FastAPI, Form, HTTPException, Request
    from fastapi.testclient import TestClient
    from app import channel_links
    source=(Path(__file__).resolve().parents[1]/"app/main.py").read_text()
    routes=ast.parse(source)
    routes.body=[node for node in routes.body if getattr(node,"name","")=="social_channel_send"]
    app=FastAPI()
    sent=[]
    async def record(*args):
        sent.append(args)
        return "777"
    monkeypatch.setattr(channel_links,"send_once",record)
    scope=dict(__package__="app",app=app,Form=Form,Request=Request,HTTPException=HTTPException,
               nexus_tenant=lambda t:{"id":"a"},db=lambda:nullcontext(None),
               tenant_autopilot_eligible=lambda c,t:False,throttle=lambda *a:None,
               social_origin=lambda req:None,page=lambda *a,**kw:kw)
    exec(compile(routes,"routes","exec"),scope)
    data=dict(token="demo",provider="Telegram",destination="-1001234567",content="Test only")
    with TestClient(app) as client:
        def submit():
            return client.post("/portal/social/channel/send",data=data)
        assert submit().status_code==403
        scope["tenant_autopilot_eligible"]=lambda c,t:True
        assert submit().status_code==400 and not sent
        data["confirm"]="publish"
        assert submit().status_code==200
        assert sent==[("a","Telegram","-1001234567","Test only")]


def test_tiktok_sandbox_isolation(storage,monkeypatch):
    from app import pilot_access
    name="TikTok"
    tenant=pilot_access.ID
    monkeypatch.setattr(pilot_access,"enabled",lambda:True)
    monkeypatch.delenv("TIKTOK_IDENTITY_APPROVED")
    monkeypatch.setenv("TIKTOK_SANDBOX_CLIENT_ID","sandbox-key")
    monkeypatch.setenv("TIKTOK_SANDBOX_CLIENT_SECRET","test-only")
    assert not net.ready(name)
    with pytest.raises(ValueError):
        net.start("other",name)
    url,cookie=net.start(tenant,name)
    args=parse_qs(urlsplit(url).query)
    assert args["client_key"]==["sandbox-key"] and args["scope"]==["user.info.basic"]
    assert "test-only" not in url
    state=args["state"][0]
    owner,payload=net.take(name,state,cookie)
    assert owner==tenant
    with pytest.raises(ValueError):
        net.take(name,state,cookie)
    def mock(req):
        if req.method=="POST":
            assert b"client_key=sandbox-key" in req.content and b"client_secret=test-only" in req.content
            return httpx.Response(200,json={"access_token":"demo-access-only","open_id":"123456"})
        assert req.method=="GET" and req.url.path=="/v2/user/info/"
        return httpx.Response(200,json={"data":{"user":{"open_id":"123456"}}})
    client=httpx.AsyncClient
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:client(transport=httpx.MockTransport(mock),**kw))
    uid=asyncio.run(net.verify(name,"code",payload))
    net.save(owner,name,uid)
    assert name in net.listing(owner) and name not in net.listing("other")
    monkeypatch.setenv("TIKTOK_IDENTITY_APPROVED","true")
    assert name not in net.listing(owner)
    with pytest.raises(ValueError):
        asyncio.run(net.verify(name,"code",payload))
    monkeypatch.delenv("TIKTOK_IDENTITY_APPROVED")
    net.remove(owner,name)
    assert not net.listing(owner)
    monkeypatch.setattr(pilot_access,"enabled",lambda:False)
    with pytest.raises(ValueError):
        net.start(owner,name)
