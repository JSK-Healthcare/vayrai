import asyncio
import httpx
import pytest
from fastapi.testclient import TestClient
from app import main,omni2

def test_url_validation():
    assert omni2.canonical("Example.com")=="https://example.com/"
    for bad in ("http://example.com","https://127.0.0.1","https://user@example.com","example.com:8080","example.com/path","example.com?private=1","host.internal","localhost","169.254.169.254","example.com#token"):
        with pytest.raises(ValueError):omni2.canonical(bad)

def test_fixed_provider_and_no_invented_results():
    async def run():
        def mock(r):
            assert r.url.host=="www.googleapis.com"
            assert r.url.params["url"]=="https://example.com/"
            assert set(r.url.params.get_list("category"))==set(omni2.CATEGORIES)
            return httpx.Response(200,json={"lighthouseResult":{"categories":{"seo":{"score":0.86}},"audits":{"document-title":{"score":0}}}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as c:
            result=await omni2.inspect("example.com",c)
        assert result["scores"]=={"seo":86}
        assert len(result["recommendations"])==1
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(429))) as c:
            result=await omni2.inspect("example.com",c)
        assert result["scores"]=={}
    asyncio.run(run())

def test_routes_and_consent(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"omni2.db"))
    monkeypatch.setattr(main,"SITE","https://www.vayrai.com")
    monkeypatch.setenv("OMNI2_ENABLED","true")
    monkeypatch.setenv("OMNI2_PUBLIC_AUDIT_ENABLED","true")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    calls=[]
    async def fake(url):
        calls.append(url)
        return {"url":url,"scores":{"seo":87},"recommendations":["Test check"],"source":"Fixture","note":"Sample"}
    monkeypatch.setattr(omni2,"inspect",fake)
    with TestClient(main.app) as c:
        assert c.get("/omni2").status_code==200
        assert c.get("/website-audit").status_code==200
        assert c.get("/portal/omni2").status_code==403
        assert c.post("/website-audit",data={"website":"example.com","consent":"yes"}).status_code==403
        headers={"origin":"https://www.vayrai.com"}
        assert c.post("/website-audit",headers=headers,data={"website":"example.com"}).status_code==422
        assert not calls
        r=c.post("/website-audit",headers=headers,data={"website":"example.com","competitor":"example.org","consent":"yes"})
        assert r.status_code==200 and "87 / 100" in r.text
        assert calls==["https://example.com/","https://example.org/"]
        assert r.headers["cache-control"]=="no-store"
        with main.db() as db:
            for _ in range(4):assert omni2.quota(db,2)
            assert not omni2.quota(db,1)
