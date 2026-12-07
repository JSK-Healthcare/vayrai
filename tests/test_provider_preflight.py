import asyncio
import httpx
from app import provider_preflight as p, model_router as m

def configure(monkeypatch):
    for k,v in {"AI_PROVIDER_PREFLIGHT":"true","NEXUS_PUBLIC_DEMO_ONLY":"true","AI_ENABLED":"false","BILLING_CHECKOUT_ENABLED":"false","GROQ_API_KEY":"groq-test-secret","GEMINI_API_KEY":"gemini-test-secret","OPENROUTER_API_KEY":"router-test-secret","CLOUDFLARE_AI_TOKEN":"cloud-test-secret","CLOUDFLARE_ACCOUNT_ID":"a"*32}.items():
        monkeypatch.setenv(k,v)

def test_metadata_only(monkeypatch,capsys):
    configure(monkeypatch)
    def handle(r):
        assert r.method=="GET" and not r.content
        assert "secret" not in str(r.url)
        if r.url.host=="api.groq.com":
            assert r.headers["authorization"]=="Bearer groq-test-secret"
            return httpx.Response(200,json={"data":[{"id":m.MODELS["groq_qwen"].model},{"id":m.MODELS["groq_oss"].model}]})
        if r.url.host=="generativelanguage.googleapis.com":
            assert r.headers["x-goog-api-key"]=="gemini-test-secret"
            return httpx.Response(200,json={"models":[{"name":"models/"+m.MODELS["gemini"].model,"supportedGenerationMethods":["generateContent"]}]})
        if r.url.host=="openrouter.ai":
            assert r.url.path=="/api/v1/key"
            return httpx.Response(200,json={"data":{"is_free_tier":True,"label":"private-label"}})
        assert r.url.host=="api.cloudflare.com"
        return httpx.Response(200,json={"success":True,"result":[{"name":m.MODELS["cloudflare"].model}]})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as c:
            return await p.run(c)
    out=asyncio.run(run())
    assert all(v[0]=="authenticated" for v in out.values())
    assert out["groq"][1]=="present,present"
    assert out["openrouter"][2]=="free_tier_reported"
    logs=capsys.readouterr().out
    assert "secret" not in logs and "private-label" not in logs and "a"*32 not in logs

def test_preflight_disabled_when_ai_or_billing_enabled(monkeypatch):
    configure(monkeypatch)
    monkeypatch.setenv("AI_ENABLED","true")
    assert not p.enabled()
    monkeypatch.setenv("AI_ENABLED","false")
    monkeypatch.setenv("BILLING_CHECKOUT_ENABLED","true")
    assert not p.enabled()

def test_rejection_is_sanitized(monkeypatch):
    configure(monkeypatch)
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(401,json={"error":"sensitive provider response"}))) as c:
            return await p.inspect("groq",c)
    assert asyncio.run(run())==("http_401","unverified","unverified")
