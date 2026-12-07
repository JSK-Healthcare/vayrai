import asyncio,json
import httpx, pytest
from fastapi.testclient import TestClient
from app import free_generation as f,generation_suite as s,ai_lab,main,model_router

def test_strict_free_generation_and_cost_lookup(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY","test-secret")
    calls=[]
    def handler(r):
        calls.append(r.url.path)
        if r.url.path.endswith("/key"):return httpx.Response(200,json={"data":{"is_free_tier":True}})
        if r.url.path.endswith("/generation"):return httpx.Response(200,json={"data":{"total_cost":"0.0"}})
        p=json.loads(r.content)
        assert p["model"]=="openrouter/free" and p["provider"]["require_parameters"]
        assert all(v==0 for v in p["provider"]["max_price"].values())
        assert p["response_format"]["json_schema"]["strict"] is True
        assert "tools" not in p
        return httpx.Response(200,json={"id":"gen-synthetic","choices":[{"finish_reason":"stop","message":{"content":json.dumps({k:"Draft" for k in model_router.KEYS})}}]})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            r=await f.generate(c,s.TASK,s.ANSWERS)
            assert r["result"]=="passed_zero_cost_structured_output"
    asyncio.run(run())
    assert len(calls)==3

def test_generation_rejects_nonzero_and_invalid_format(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY","test-secret")
    async def run():
        for cost,body,error in [(1,"VAYRAI_READY","nonzero_or_invalid_cost"),(0,"bad","structured_output_invalid")]:
            def handler(r):
                if r.method=="GET":return httpx.Response(200,json={"data":{"is_free_tier":True}})
                return httpx.Response(200,json={"usage":{"cost":cost},"choices":[{"message":{"content":body}}]})
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
                with pytest.raises(f.ProbeError,match=error):await f.generate(c,s.TASK,s.ANSWERS)
    asyncio.run(run())

def test_unverified_providers_never_called(monkeypatch):
    for name in ("GROQ","GEMINI","CLOUDFLARE"):monkeypatch.delenv("MODEL_"+name+"_FREE_VERIFIED",raising=False)
    def handler(r):raise AssertionError("No network")
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            for m in model_router.MODELS.values():
                if m.provider!="openrouter":assert await s.probe_model(c,m)=="blocked_free_plan_unverified"
    asyncio.run(run())

def test_lab_closed_by_default(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"test.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    monkeypatch.setenv("AI_LAB_ENABLED","false")
    with TestClient(main.app) as c:
        assert c.get("/intelligence/live").status_code==200
        assert c.post("/intelligence/live",data={"task":"marketing","key":"bad","consent":"yes"}).status_code==403

def test_lab_needs_secret_and_terms(monkeypatch):
    for k,v in {"AI_LAB_ENABLED":"true","AI_LAB_OPENROUTER_VERIFIED":"true","MODEL_OPENROUTER_TERMS_REVIEWED":"true","NEXUS_PUBLIC_DEMO_ONLY":"true","AI_ENABLED":"false","BILLING_CHECKOUT_ENABLED":"false","AUTONOMY_ENABLED":"false","OPENROUTER_API_KEY":"fake","AI_LAB_OPERATOR_KEY":"x"*32}.items():monkeypatch.setenv(k,v)
    assert ai_lab.authorized("x"*32)
    assert not ai_lab.authorized("wrong")
    monkeypatch.setenv("MODEL_OPENROUTER_TERMS_REVIEWED","false")
    assert not ai_lab.ready()
