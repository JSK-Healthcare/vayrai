import asyncio,json
import httpx,pytest
from fastapi.testclient import TestClient
from app import main,public_ai,model_router,social
def configure(monkeypatch):
    flags={"PUBLIC_AI_PILOT_ENABLED":"true","AI_LAB_OPENROUTER_VERIFIED":"true","MODEL_OPENROUTER_FREE_VERIFIED":"true","MODEL_OPENROUTER_TERMS_REVIEWED":"true","NEXUS_PUBLIC_DEMO_ONLY":"true","AI_ENABLED":"false","MODEL_ROUTER_ENABLED":"false","BILLING_CHECKOUT_ENABLED":"false","AUTONOMY_ENABLED":"false","AUTONOMY_KILL_SWITCH":"true","AI_GENERATION_SUITE":"false","AI_GENERATION_PREFLIGHT":"false","AI_PROVIDER_PREFLIGHT":"false","OPENROUTER_API_KEY":"test-key"}
    for k,v in flags.items():monkeypatch.setenv(k,v)
    monkeypatch.setattr(public_ai,"_attempted",set())
    monkeypatch.setattr(public_ai,"_cache",{})
    monkeypatch.setattr(public_ai,"_lock",asyncio.Lock())

def test_nine_safe_examples_and_model_evidence(monkeypatch):
    configure(monkeypatch)
    calls=[]
    def handler(r):
        if r.method=="GET":return httpx.Response(200,json={"data":{"is_free_tier":True}})
        payload=json.loads(r.content)
        calls.append(payload)
        assert payload["model"]=="openrouter/free"
        assert all(v==0 for v in payload["provider"]["max_price"].values())
        assert "tools" not in payload
        return httpx.Response(200,json={"model":"provider/free-model:free","usage":{"cost":0},"choices":[{"finish_reason":"stop","message":{"content":json.dumps({k:"Example draft" for k in model_router.KEYS})}}]})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            for key,t in public_ai.TASKS.items():
                output=await public_ai.generate(key,"yes",c)
                assert output["model"]=="provider/free-model:free"
                assert output["reported_cost_usd"]=="0.00"
                assert json.loads(calls[-1]["messages"][1]["content"])==model_router.facts_for(t["task"],t["facts"])
                assert (await public_ai.generate(key,"yes",c))["cached"]
            assert len(calls)==9
            with pytest.raises(ValueError):await public_ai.generate("private prompt","yes",c)
    asyncio.run(run())

def test_social_and_ai_showcase_routes(tmp_path,monkeypatch):
    configure(monkeypatch)
    monkeypatch.setenv("PUBLIC_AI_PREWARM_ENABLED","false")
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"demo.db"))
    for _,key,_ in social.PLATFORMS:monkeypatch.delenv(key,raising=False)
    assert len(social.directory())==16
    assert all(not p["profile"] for p in social.directory())
    with TestClient(main.app) as c:
        r=c.get("/social")
        assert r.status_code==200 and r.text.count('class="service-tile social-platform-card"')==16
        assert "Account not connected" in r.text
        assert "https://www.linkedin.com/" in r.text
        svg=c.get("/static/social-brands.svg")
        assert svg.status_code==200 and svg.text.count("<symbol id=")==16
        assert "CC BY 4.0" in svg.text
        h=c.get("/")
        assert h.status_code==200
        assert 'href="/social"' in h.text
        assert "Social media management" in h.text
        assert "AI-powered business growth" in h.text
        r=c.get("/intelligence/try?task=assistant")
        assert r.status_code==200
        assert 'value="assistant" selected' in r.text
        assert "AI customer assistant" in r.text
        assert c.post("/subscribe").status_code==403
        assert c.post("/assessment/ai").status_code==403
