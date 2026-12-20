import asyncio,sqlite3
from contextlib import contextmanager
from urllib.parse import urlsplit,parse_qs
import httpx
import pytest
from app import youtube_identity as yt

def test_identity_flow_is_scoped_and_one_use(monkeypatch):
    c=sqlite3.connect(":memory:",isolation_level=None);c.row_factory=sqlite3.Row
    @contextmanager
    def store():yield c
    monkeypatch.setattr(yt.base,"store",store)
    monkeypatch.setattr(yt.base,"enabled",lambda:True)
    from cryptography.fernet import Fernet
    import json
    cipher=Fernet(Fernet.generate_key())
    monkeypatch.setattr(yt.base,"encode",lambda t,k,d:cipher.encrypt(json.dumps([t,k,d]).encode()))
    def decode(t,k,b):
        tenant,kind,d=json.loads(cipher.decrypt(b))
        assert (tenant,kind)==(t,k)
        return d
    monkeypatch.setattr(yt.base,"decode",decode)
    monkeypatch.setenv("YOUTUBE_IDENTITY_APPROVED","true")
    monkeypatch.setenv("YOUTUBE_CLIENT_ID","123456789-example.apps.googleusercontent.com")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET","test-not-real-secret")
    assert yt.ready()
    url,browser=yt.start("tenant-a");q=parse_qs(urlsplit(url).query)
    assert q["scope"]==[yt.SCOPE] and q["code_challenge_method"]==["S256"] and q["access_type"]==["online"]
    state=q["state"][0]
    with pytest.raises(ValueError):yt.take(state,"x"*43)
    tenant,verifier=yt.take(state,browser)
    assert tenant=="tenant-a"
    with pytest.raises(ValueError):yt.take(state,browser)
    ident="UC"+"a"*22
    methods=[]
    def provider(r):
        methods.append((r.method,r.url.host))
        if r.url.host=="oauth2.googleapis.com":
            assert r.method=="POST" and b"code_verifier=" in r.content
            return httpx.Response(200,json={"access_token":"test-token-12345678901234567890","scope":yt.SCOPE})
        assert r.method=="GET" and r.url.params["mine"]=="true"
        return httpx.Response(200,json={"items":[{"id":ident,"snippet":{"title":"Example channel"}}]})
    real=httpx.AsyncClient
    monkeypatch.setattr(yt.httpx,"AsyncClient",lambda **kw:real(transport=httpx.MockTransport(provider)))
    channels=asyncio.run(yt.exchange("test-code",verifier))
    assert methods==[("POST","oauth2.googleapis.com"),("GET","www.googleapis.com")]
    yt.save(tenant,channels)
    assert yt.listing("tenant-a")[0]["title"]=="Example channel" and yt.listing("tenant-b")==[]
    assert b"test-token" not in c.execute("SELECT evidence FROM youtube_identity").fetchone()[0]
    c.execute("UPDATE youtube_identity SET expires=0")
    assert yt.listing(tenant)==[]
    yt.save(tenant,channels);yt.remove(tenant);assert yt.listing(tenant)==[]
    monkeypatch.setenv("YOUTUBE_IDENTITY_APPROVED","false")
    assert not yt.ready()


def test_private_test_gate(monkeypatch):
    monkeypatch.setattr(yt.base,"enabled",lambda:True)
    monkeypatch.setattr(yt.pilot_access,"enabled",lambda:True)
    monkeypatch.setenv("YOUTUBE_CLIENT_ID","123456789-example.apps.googleusercontent.com")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET","test-not-real-secret")
    monkeypatch.setenv("YOUTUBE_IDENTITY_APPROVED","false")
    monkeypatch.setenv("YOUTUBE_PRIVATE_TEST_ENABLED","true")
    assert yt.ready(yt.pilot_access.ID)
    assert not yt.ready("other-tenant") and not yt.ready()
    with pytest.raises(ValueError):yt.start("other-tenant")
    monkeypatch.setenv("YOUTUBE_PRIVATE_TEST_ENABLED","false")
    assert not yt.ready(yt.pilot_access.ID)


@pytest.mark.parametrize("origin,site,host,allowed",[
    ("https://www.vayrai.com","same-origin","www.vayrai.com",True),
    ("null","same-origin","www.vayrai.com",True),
    (None,"same-origin","www.vayrai.com",True),
    ("null","cross-site","www.vayrai.com",False),
    ("null","same-site","www.vayrai.com",False),
    ("null",None,"www.vayrai.com",False),
    ("https://evil.example","same-origin","www.vayrai.com",False),
    ("https://www.vayrai.com","cross-site","www.vayrai.com",False),
    ("https://www.vayrai.com","same-origin","vayrai.com",False),
])
def test_social_form_origin(origin,site,host,allowed):
    from app.main import social_origin
    from starlette.requests import Request
    from fastapi import HTTPException
    headers=[(b"host",host.encode())]
    if origin is not None:headers.append((b"origin",origin.encode()))
    if site is not None:headers.append((b"sec-fetch-site",site.encode()))
    r=Request({"type":"http","scheme":"https","method":"POST","path":"/portal/social/youtube/start","headers":headers,"server":(host,443)})
    if allowed:social_origin(r)
    else:
        with pytest.raises(HTTPException) as exc:social_origin(r)
        assert exc.value.status_code==403


@pytest.mark.parametrize("stage", ["token_exchange_rejected", "channel_lookup_rejected"])
def test_verification_diagnostics_do_not_copy_provider_content(stage):
    response = httpx.Response(403, json={"error": "private provider details"})
    with pytest.raises(yt.IdentityCheckError) as err:
        yt.provider_result(response, stage)
    assert str(err.value) == err.value.reason == stage
    assert err.value.__suppress_context__
