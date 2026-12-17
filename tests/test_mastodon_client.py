import asyncio
import json
import sqlite3
from contextlib import nullcontext
import httpx
import pytest
from cryptography.fernet import Fernet
from app import network_identity as net, mastodon_client as app


@pytest.mark.parametrize("mode", ["ok","redirect","timeout","disabled","wrong_scope"])
def test_real_registration_contract(monkeypatch,mode):
    db=sqlite3.connect(":memory:",isolation_level=None)
    key=Fernet(Fernet.generate_key())
    monkeypatch.setattr(app.base,"store",lambda:nullcontext(db))
    monkeypatch.setattr(app.base,"enabled",lambda:True)
    monkeypatch.setattr(app.base.nexus_intelligence,"cipher",lambda:key,raising=False)
    monkeypatch.setattr(app,"_cache",None)
    for k in ("CLIENT_ID","CLIENT_SECRET","IDENTITY_APPROVED"):
        monkeypatch.delenv("MASTODON_"+k,raising=False)
    if mode=="disabled":
        monkeypatch.setenv("MASTODON_IDENTITY_APPROVED","false")
    calls=[]
    def send(req):
        calls.append(req)
        assert str(req.url)=="https://mastodon.social/api/v1/apps"
        body=json.loads(req.content)
        assert body["scopes"]=="read:accounts"
        assert body["redirect_uris"]==[net.callback("Mastodon")]
        if mode=="timeout":
            raise httpx.ReadTimeout("test")
        if mode=="redirect":
            return httpx.Response(302,headers={"location":"https://example.com/"})
        return httpx.Response(200,json=dict(client_id="a"*35,client_secret="z"*40,
            scopes=["write" if mode=="wrong_scope" else "read:accounts"],redirect_uris=body["redirect_uris"]))
    client=httpx.AsyncClient
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kwargs:client(transport=httpx.MockTransport(send),**kwargs))
    assert not net.ready("Mastodon")
    if mode=="ok":
        assert asyncio.run(app.provision())=="registered"
        app._cache=None
        assert asyncio.run(app.provision())=="stored"
        assert net.ready("Mastodon")
        url,_=net.start("tenant","Mastodon")
        assert "z"*40 not in url and "z"*40 not in str(list(db.iterdump()))
        assert "code_challenge_method=S256" in url
    elif mode=="disabled":
        assert asyncio.run(app.provision())=="managed"
    else:
        with pytest.raises((httpx.HTTPError,ValueError)):
            asyncio.run(app.provision())
        assert not net.ready("Mastodon")
        assert asyncio.run(app.provision())=="pending_review"
    assert len(calls)==(0 if mode=="disabled" else 1)
