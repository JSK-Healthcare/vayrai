import asyncio
import json
import httpx
from app import generation_preflight as g

def config(monkeypatch):
    for k,v in {"AI_GENERATION_PREFLIGHT":"true","NEXUS_PUBLIC_DEMO_ONLY":"true","AI_ENABLED":"false","BILLING_CHECKOUT_ENABLED":"false","AUTONOMY_ENABLED":"false","OPENROUTER_API_KEY":"fake-key"}.items():
        monkeypatch.setenv(k,v)
    monkeypatch.setattr(g,"_ran",False)

def test_free_generation_once(monkeypatch,capsys):
    config(monkeypatch)
    calls=[]
    def handler(r):
        calls.append(r.method)
        assert r.headers["authorization"]=="Bearer fake-key"
        if r.method=="GET":return httpx.Response(200,json={"data":{"is_free_tier":True}})
        d=json.loads(r.content)
        assert d["model"]=="openrouter/free"
        assert all(v==0 for v in d["provider"]["max_price"].values())
        assert not d["provider"]["allow_fallbacks"] and "tools" not in d and "models" not in d
        assert json.loads(d["messages"][1]["content"])=={"channel":"website","topic":"free assessment"}
        return httpx.Response(200,json={"usage":{"cost":0},"choices":[{"message":{"content":json.dumps({k:"Synthetic draft" for k in g.model_router.KEYS})}}]})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            assert await g.run(c)=="passed_zero_cost_structured_output"
            assert await g.run(c)=="disabled"
    asyncio.run(run())
    assert calls==["GET","POST"]
    assert "fake-key" not in capsys.readouterr().out

def test_not_free_no_generation(monkeypatch):
    config(monkeypatch)
    def handler(r):
        assert r.method=="GET"
        return httpx.Response(200,json={"data":{"is_free_tier":False}})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            assert await g.run(c)=="free_tier_not_confirmed"
    asyncio.run(run())

def test_demo_guard(monkeypatch):
    config(monkeypatch)
    monkeypatch.setenv("AUTONOMY_ENABLED","true")
    assert not g.enabled()
