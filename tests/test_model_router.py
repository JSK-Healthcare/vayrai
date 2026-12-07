import asyncio
import json
import sqlite3
from contextlib import contextmanager
import httpx
import pytest
from fastapi.testclient import TestClient
from app import model_router as m, main

def setup(monkeypatch):
    for k in ("MODEL_ROUTER_ENABLED","AI_ENABLED","NEXUS_DURABLE_STORAGE_VERIFIED","PRIVACY_TERMS_APPROVED"):
        monkeypatch.setenv(k,"true")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    for p,k in (("GROQ","GROQ_API_KEY"),("GEMINI","GEMINI_API_KEY"),("OPENROUTER","OPENROUTER_API_KEY"),("CLOUDFLARE","CLOUDFLARE_AI_TOKEN")):
        monkeypatch.setenv("MODEL_"+p+"_FREE_VERIFIED","true")
        monkeypatch.setenv("MODEL_"+p+"_TERMS_REVIEWED","true")
        monkeypatch.setenv(k,"fake-key")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID","a"*32)

@contextmanager
def memory():
    c=sqlite3.connect(":memory:",isolation_level=None)
    m.init(c)
    try:yield lambda: context(c)
    finally:c.close()

@contextmanager
def context(c):
    yield c

def test_free_router_fails_closed(monkeypatch):
    setup(monkeypatch)
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    assert not m.available()
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    monkeypatch.setenv("MODEL_GROQ_FREE_VERIFIED","false")
    assert not m.configured(m.MODELS["groq_qwen"])

def test_bounded_fallback_no_private_data(monkeypatch):
    setup(monkeypatch)
    calls=[]
    def respond(r):
        calls.append(str(r.url))
        payload=json.loads(r.content)
        assert "tools" not in payload
        assert "fake-key" not in str(payload)
        if "groq.com" in str(r.url):
            return httpx.Response(429)
        assert "googleapis.com" in str(r.url)
        assert payload["generationConfig"]["maxOutputTokens"]==1400
        return httpx.Response(200,json={"candidates":[{"content":{"parts":[{"text":json.dumps({k:"Draft" for k in m.KEYS})}]}}]})
    async def test():
        with memory() as db:
            async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as c:
                a={"industry":"retail","goal":"sales","visibility":"low","followup":"manual","content":"rare","operations":"manual"}
                r=await m.run(db,"assessment",a,True,c)
                assert r["provider"]=="gemini"
                assert len(calls)==2
                with pytest.raises(ValueError):await m.run(db,"marketing",{"topic":"confidential client name","channel":"website"},True,c)
                with pytest.raises(ValueError):await m.run(db,"assessment",a,False,c)
                assert len(calls)==2
                await m.run(db,"assessment",a,True,c)
                await m.run(db,"assessment",a,True,c)
                assert sum("groq.com" in x for x in calls)==2
    asyncio.run(test())

def test_free_model_and_cloudflare_endpoint(monkeypatch):
    setup(monkeypatch)
    async def test():
        def respond(r):
            d=json.loads(r.content)
            assert "tools" not in d
            if "openrouter" in str(r.url):
                assert d["model"]=="openrouter/free"
                assert d["provider"]["max_price"]=={"prompt":0,"completion":0}
                assert "models" not in d
            else:
                assert str(r.url).startswith("https://api.cloudflare.com/client/v4/accounts/")
                assert d["model"].startswith("@cf/")
            return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps({k:"Draft" for k in m.KEYS})}}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as c:
            for k in ("openrouter","cloudflare"):
                assert await m.request(m.MODELS[k],"marketing",{"topic":"free assessment","channel":"website"},c)
    asyncio.run(test())

def test_shared_provider_cap(monkeypatch):
    setup(monkeypatch)
    with memory() as db:
        with db() as c:
            for i in range(5):assert m.reserve(c,m.MODELS["groq_qwen"])
            assert not m.reserve(c,m.MODELS["groq_oss"])

def test_public_demo_no_inference(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"router.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as c:
        r=c.get("/intelligence")
        assert r.status_code==200 and "Many minds." in r.text
        assert "activation pending" in r.text
        assert c.post("/internal/intelligence/draft").status_code==403
        assert c.get("/internal/intelligence/status").status_code==403
        assert c.post("/assessment/ai").status_code==403
