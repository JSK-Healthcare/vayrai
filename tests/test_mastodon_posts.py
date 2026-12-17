import asyncio
import ast
import json
import sqlite3
from contextlib import nullcontext
from urllib.parse import urlsplit,parse_qs
from pathlib import Path
import httpx
import pytest
from cryptography.fernet import Fernet
from jinja2 import Environment
from app import mastodon_posts as posts


@pytest.fixture
def setup(monkeypatch):
    db=sqlite3.connect(":memory:",isolation_level=None)
    key=Fernet(Fernet.generate_key())
    monkeypatch.setattr(posts.base,"store",lambda:nullcontext(db))
    monkeypatch.setattr(posts.base,"enabled",lambda:True)
    monkeypatch.setattr(posts.base.nexus_intelligence,"cipher",lambda:key,raising=False)
    monkeypatch.delenv("MASTODON_IDENTITY_APPROVED",raising=False)
    monkeypatch.delenv("MASTODON_POSTS_ENABLED",raising=False)
    calls=[]
    user=dict(id="123",username="pilot")
    def handler(req):
        assert req.url.host=="mastodon.social"
        calls.append(req.url.path)
        if req.url.path=="/api/v1/apps":
            d=json.loads(req.content)
            return httpx.Response(200,json=dict(client_id="a"*32,client_secret="b"*32,
                scopes=d["scopes"].split(),redirect_uris=d["redirect_uris"]))
        if req.url.path=="/oauth/token":
            assert b"code_verifier=" in req.content
            return httpx.Response(200,json=dict(access_token="only-in-cookie"*4,scope=posts.SCOPES))
        if req.url.path=="/oauth/revoke":
            return httpx.Response(200,json={})
        assert req.headers["authorization"]=="Bearer "+"only-in-cookie"*4
        if req.url.path=="/api/v1/accounts/verify_credentials":
            return httpx.Response(200,json=user)
        assert req.url.path=="/api/v1/statuses"
        assert req.headers["Idempotency-Key"]
        assert json.loads(req.content)==dict(visibility="private",status="Hello")
        return httpx.Response(200,json=dict(account=user,visibility="private",id="345"))
    client=httpx.AsyncClient
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:client(transport=httpx.MockTransport(handler),**kw))
    assert asyncio.run(posts.prepare())=="registered"
    assert asyncio.run(posts.prepare())=="stored"
    assert calls==["/api/v1/apps"]
    return db,calls,user


@pytest.mark.parametrize("mode",["publish","cancel","changed","expired","bad_cookie"])
def test_review(setup,mode):
    db,calls,user=setup
    url,browser=posts.start("a","Hello","private")
    args=parse_qs(urlsplit(url).query)
    assert args["scope"]==[posts.SCOPES] and "Hello" not in url
    state=args["state"][0]
    with pytest.raises(ValueError):
        posts.consume("oauth",state,"z"*43)
    tenant,draft=posts.consume("oauth",state,browser)
    assert tenant=="a"
    action,nonce,cookie=asyncio.run(posts.review(tenant,draft,"code"))
    assert "only-in-cookie" not in cookie+str(action)+str(list(db.iterdump()))
    assert "/api/v1/statuses" not in calls
    if mode=="expired":
        db.execute("UPDATE mastodon_actions SET expires=0")
        with pytest.raises(ValueError):
            posts.accept(nonce,cookie)
        return
    if mode=="bad_cookie":
        with pytest.raises(ValueError):
            posts.accept(nonce,"z"*43+".bad")
        return
    t,data,token=posts.accept(nonce,cookie)
    with pytest.raises(ValueError):
        posts.accept(nonce,cookie)
    if mode=="changed":
        user["id"]="456"
        with pytest.raises(ValueError):
            asyncio.run(posts.finish(t,data,token,True))
    else:
        receipt=asyncio.run(posts.finish(t,data,token,mode=="publish"))
        assert receipt==("345" if mode=="publish" else None)
    assert calls.count("/api/v1/statuses")==int(mode=="publish")
    assert calls[-1]=="/oauth/revoke"


def test_no_unapproved_visibility(setup):
    for text,aud in [("","private"),("x"*501,"public"),("ok","direct")]:
        with pytest.raises(ValueError):
            posts.start("a",text,aud)


def test_review_html():
    root=Path(__file__).resolve().parents[1]/"app"
    source=(root/"templates/mastodon_review.html").read_text().replace("{% extends 'base.html' %}","")
    html=Environment(autoescape=True).from_string(source).render(draft=dict(username="pilot",content="<i>test</i>"),
                                                              audience="Followers only",nonce="abc")
    assert "&lt;i&gt;" in html and "Followers only" in html and "required" in html
    gate=next(n for n in ast.parse((root/"main.py").read_text()).body if getattr(n,"name","")=="security_headers")
    allowed=next(ast.literal_eval(n.value) for n in ast.walk(gate) if isinstance(n,ast.Assign)
                 and getattr(n.targets[0],"id","")=="allowed_posts")
    assert {"/portal/social/mastodon/start","/portal/social/mastodon/finish"}<=allowed
