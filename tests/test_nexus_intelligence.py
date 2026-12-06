import asyncio
import json
import sqlite3
import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from app import main,nexus_intelligence as ni,content_studio

def db_fixture(tmp_path):
    c=sqlite3.connect(tmp_path/"intel.db",isolation_level=None)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(main.SCHEMA)
    content_studio.init(c);ni.init(c)
    for tenant in ("a","b"):
        c.execute("INSERT INTO tenants(id,email,business,plan,created_at) VALUES(?,?,?,?,?)",(tenant,tenant+"@example.com","Example","starter",ni.stamp()))
    return c

def enable(monkeypatch):
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    monkeypatch.setenv("NEXUS_DURABLE_STORAGE_VERIFIED","true")
    monkeypatch.setenv("NEXUS_KNOWLEDGE_ENABLED","true")
    monkeypatch.setenv("NEXUS_MEMORY_KEY",Fernet.generate_key().decode())

def test_knowledge(tmp_path,monkeypatch):
    enable(monkeypatch)
    c=db_fixture(tmp_path)
    ident=ni.save(c,"a","brand","Sample voice","Clear public product facts")
    assert b"Clear public product facts" not in c.execute("SELECT ciphertext FROM nexus_knowledge").fetchone()[0]
    assert ni.records(c,"b")==[]
    assert ni.relevant(c,"a","product facts")[0]["id"]==ident
    with pytest.raises(ValueError):ni.remove(c,"b",ident)
    monkeypatch.setenv("NEXUS_MEMORY_KEY",Fernet.generate_key().decode())
    with pytest.raises(ValueError):ni.records(c,"a")
    ni.remove(c,"a",ident)
    c.close()

def test_fail_closed(tmp_path,monkeypatch):
    enable(monkeypatch)
    c=db_fixture(tmp_path)
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    assert not ni.knowledge_ready() and not ni.model_ready() and not ni.github_ready()
    with pytest.raises(ValueError):ni.save(c,"a","brand","Name","Facts")
    c.close()

def test_mock_model(monkeypatch):
    enable(monkeypatch)
    monkeypatch.setenv("NEXUS_MODEL_ENABLED","true")
    monkeypatch.setenv("AI_ENABLED","true")
    monkeypatch.setenv("OPENAI_API_KEY","mock-only")
    answer={k:"Draft" for k in ("summary","specialist_tasks","evidence_gaps","review_checklist")}
    def handler(req):
        assert req.url.host=="api.openai.com"
        p=json.loads(req.content)
        assert "tools" not in p and p["max_tokens"]==1500
        return httpx.Response(200,json={"choices":[{"message":{"content":json.dumps(answer)}}]})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            assert await ni.draft("Example","strategy",{},client)==answer
    asyncio.run(run())

def test_mock_github(monkeypatch):
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    monkeypatch.setenv("NEXUS_GITHUB_READ_ENABLED","true")
    monkeypatch.setenv("NEXUS_GITHUB_REPO","example/repo")
    monkeypatch.setenv("NEXUS_GITHUB_READ_TOKEN","mock-only")
    def handler(req):
        assert req.method=="GET" and str(req.url)=="https://api.github.com/repos/example/repo"
        return httpx.Response(200,json={"full_name":"example/repo","default_branch":"main","secret_field":"not exposed"})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result=await ni.github_status(client)
            assert result["full_name"]=="example/repo" and "secret_field" not in result
    asyncio.run(run())

def test_public_guard(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"demo.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as client:
        assert client.get("/portal/nexus/intelligence").status_code==403
        assert client.post("/portal/nexus/knowledge").status_code==403
        assert client.post("/portal/nexus/intelligence/draft").status_code==403
        assert client.get("/internal/nexus/integrations/github").status_code==403
