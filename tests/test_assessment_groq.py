import asyncio
import json
import httpx
import pytest
from app import assessment,assessment_groq as g

def test_provider_fails_closed(monkeypatch):
    monkeypatch.setenv("ASSESSMENT_PROVIDER","groq")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    monkeypatch.setenv("GROQ_API_KEY","not-a-real-key")
    for k in ("ASSESSMENT_GROQ_FREE_PROJECT_VERIFIED","ASSESSMENT_PROVIDER_TERMS_REVIEWED","AI_ENABLED","NEXUS_DURABLE_STORAGE_VERIFIED","PRIVACY_TERMS_APPROVED"):
        monkeypatch.setenv(k,"true")
    assert not g.ready()
    assert not assessment.ready()

def test_provider_only_fixed_endpoint_no_tools(monkeypatch):
    monkeypatch.setattr(g,"ready",lambda:True)
    monkeypatch.setenv("GROQ_API_KEY","fake")
    data={k:"Example draft" for k in g.KEYS}
    async def check():
        def mock(r):
            assert str(r.url)==g.URL
            payload=json.loads(r.content)
            assert payload["model"]==g.MODEL
            assert "tools" not in payload
            assert "max_completion_tokens" in payload
            return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps(data)}}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as c:
            assert await g.draft({"goal":"Improve profitability"},c)==data
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(429))) as c:
            with pytest.raises(ValueError):await g.draft({"goal":"Improve profitability"},c)
    asyncio.run(check())
