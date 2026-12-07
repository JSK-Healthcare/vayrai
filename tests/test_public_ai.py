import asyncio, json
import httpx
from fastapi.testclient import TestClient
from app import public_ai as p, model_router, main

def configure(monkeypatch):
    flags={"PUBLIC_AI_PILOT_ENABLED":"true","AI_LAB_OPENROUTER_VERIFIED":"true",
           "MODEL_OPENROUTER_FREE_VERIFIED":"true","MODEL_OPENROUTER_TERMS_REVIEWED":"true",
           "NEXUS_PUBLIC_DEMO_ONLY":"true","AI_ENABLED":"false","MODEL_ROUTER_ENABLED":"false",
           "BILLING_CHECKOUT_ENABLED":"false","AUTONOMY_ENABLED":"false",
           "AUTONOMY_KILL_SWITCH":"true","AI_GENERATION_SUITE":"false",
           "AI_GENERATION_PREFLIGHT":"false","AI_PROVIDER_PREFLIGHT":"false","OPENROUTER_API_KEY":"synthetic-secret"}
    for k,v in flags.items():monkeypatch.setenv(k,v)
    monkeypatch.setattr(p,"_attempted",set())
    monkeypatch.setattr(p,"_cache",{})
    monkeypatch.setattr(p,"_lock",asyncio.Lock())

def test_public_example_validated_cached_and_bounded(monkeypatch):
    configure(monkeypatch)
    calls=[]
    def handler(r):
        calls.append(r.method)
        if r.method=="GET":return httpx.Response(200,json={"data":{"is_free_tier":True}})
        payload=json.loads(r.content)
        assert payload["model"]=="openrouter/free"
        assert all(v==0 for v in payload["provider"]["max_price"].values())
        assert json.loads(payload["messages"][1]["content"])==p.TASKS["strategy"]["facts"]
        return httpx.Response(200,json={"usage":{"cost":0},"choices":[{"finish_reason":"stop","message":{"content":json.dumps({k:"Sample" for k in model_router.KEYS})}}]})
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            assert (await p.generate("strategy","yes",c))["cached"] is False
            assert (await p.generate("strategy","yes",c))["cached"] is True
    asyncio.run(go())
    assert calls==["GET","POST"]
    assert p.status()["strategy"]=="ready"

def test_public_example_failure_no_retry(monkeypatch):
    configure(monkeypatch)
    def handler(r):
        if r.method=="GET":return httpx.Response(200,json={"data":{"is_free_tier":True}})
        return httpx.Response(200,json={"usage":{"cost":1},"choices":[{"message":{"content":"bad"}}]})
    async def go():
        import pytest
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            with pytest.raises(ValueError):await p.generate("strategy","yes",c)
            with pytest.raises(RuntimeError):await p.generate("strategy","yes",c)
    asyncio.run(go())
    assert p.status()["strategy"]=="unavailable"

def test_public_route_consent_and_no_private_access(monkeypatch,tmp_path):
    configure(monkeypatch)
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"test.db"))
    async def fake(task,consent):
        assert task=="strategy" and consent=="yes"
        return {"draft":{k:"Sample" for k in model_router.KEYS},"cached":False,"generated_at":"synthetic"}
    monkeypatch.setattr(p,"generate",fake)
    headers={"origin":"https://www.vayrai.com"}
    with TestClient(main.app) as c:
        assert c.get("/intelligence/try").status_code==200
        assert c.post("/intelligence/try",data={"task":"strategy","consent":"yes"}).status_code==403
        assert c.post("/intelligence/try",headers=headers,data={"task":"arbitrary private info","consent":"yes"}).status_code==422
        assert c.post("/intelligence/try",headers=headers,data={"task":"strategy","consent":"yes","name":"private"}).status_code==422
        assert c.post("/intelligence/try",headers=headers,data={"task":"strategy","consent":"no"}).status_code==422
        r=c.post("/intelligence/try",headers=headers,data={"task":"strategy","consent":"yes"})
        assert r.status_code==200 and "New AI-generated example" in r.text and r.headers["cache-control"]=="no-store"
        assert c.post("/subscribe").status_code==403
        assert c.get("/internal/launch/readiness").status_code==403
        monkeypatch.setenv("BILLING_CHECKOUT_ENABLED","true")
        assert c.post("/intelligence/try",headers=headers,data={"task":"strategy","consent":"yes"}).status_code==403
