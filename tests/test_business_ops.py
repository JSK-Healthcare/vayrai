import asyncio,json
from datetime import timedelta
import httpx,pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from app import main,business_ops as b,research_live as r,growth_scorecard as g,content_studio

def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"ops.db"))
    for key in ("BUSINESS_OPS_ENABLED","BUSINESS_OPS_REVIEW_ENABLED","WORKFORCE_ENABLED","AUTONOMY_ENABLED","NEXUS_KNOWLEDGE_ENABLED","NEXUS_DURABLE_STORAGE_VERIFIED","PRIVACY_TERMS_APPROVED"):
        monkeypatch.setenv(key,"true")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    monkeypatch.setenv("AUTONOMY_KILL_SWITCH","false")
    monkeypatch.setenv("NEXUS_MEMORY_KEY",Fernet.generate_key().decode())
    main.init_db()
    with main.db() as c:
        for tenant in ("a","b"):
            c.execute("INSERT INTO tenants(id,email,business,plan,status,paid_until,created_at,public_id) VALUES(?,?,?,?,?,?,?,?)",(tenant,tenant+"@example.com",tenant,"professional","active",(g.utc()+timedelta(days=7)).isoformat(),b.stamp(),"pub-"+tenant))
        for i,q in enumerate(("Can I book an appointment?","Please unsubscribe","How much does it cost?")):
            c.execute("INSERT INTO leads(id,tenant_id,name,email,question,created_at) VALUES(?,?,?,?,?,?)",("lead"+str(i),"a","Sample","example@example.com",q,b.stamp()))

def test_ops_isolated_and_deduplicated(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    with main.db() as c:
        assert b.sync(c,"a")==3
        assert b.sync(c,"a")==0
        assert b.snapshot(c,"a")["counts"]["opted_out"]==1
        assert not b.snapshot(c,"b")["leads"]
        with pytest.raises(ValueError):b.transition(c,"b","lead0","reviewed")
        with pytest.raises(ValueError):b.transition(c,"a","lead1","reviewed")
        b.transition(c,"a","lead0","reviewed")
        b.save_faq(c,"a","booking","Contact our team for availability.")
        assert b.answer(c,"a","booking")=="Contact our team for availability."
        assert b.answer(c,"b","booking")!=b.answer(c,"a","booking")
        tenant=dict(c.execute("SELECT * FROM tenants WHERE id='a'").fetchone())
        post=content_studio.create(c,tenant,{"platform":"linkedin","topic":"Service","audience":"Local businesses"})
        week=(g.week_start()-timedelta(days=7)).isoformat()
        b.outcome(c,"a",post,week,100,20,2)
        with pytest.raises(ValueError):b.outcome(c,"b",post,week,100,20,2)
        with pytest.raises(ValueError):b.outcome(c,"a",post,week,100,20,2)
        assert b.snapshot(c,"a")["outcomes"][0]["source"]=="subscriber_reported"
        assert b.review_tick(c)["processed"]
        assert b.review_tick(c)["processed"]
        assert b.review_tick(c) is None
        assert b.reviews(c,"a")[0]["external_actions"]==0

def test_public_customer_reply_and_gates(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    with main.db() as c:b.save_faq(c,"a","pricing","Ask for a written quotation.")
    with TestClient(main.app) as client:
        out=client.get("/customer-assistant/pub-a?category=pricing")
        assert out.status_code==200 and "Ask for a written quotation." in out.text
        assert client.get("/customer-assistant/unknown").status_code==404
        assert client.get("/portal/operations").status_code==403
        monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
        assert client.get("/operations").status_code==200
        assert client.get("/research").status_code==200
        assert client.get("/customer-assistant/pub-a").status_code==403
        assert client.post("/subscribe").status_code==403

def test_live_research_fixed_endpoints_and_cache(monkeypatch):
    monkeypatch.setenv("PUBLIC_RESEARCH_ENABLED","true")
    monkeypatch.setattr(r,"_cache",{})
    monkeypatch.setattr(r,"_attempts",set())
    monkeypatch.setattr(r,"_lock",asyncio.Lock())
    calls=[]
    def handler(req):
        calls.append(str(req.url))
        assert req.url.host=="api.worldbank.org"
        return httpx.Response(200,json=[{},[{"countryiso3code":"ZAF","date":"2024","value":42},{"countryiso3code":"ZAF","date":"2025","value":None}]])
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            result=await r.research("market","ZA",c)
            assert len(result["rows"])==3 and result["rows"][0]["period"]=="2024"
            assert (await r.research("market","ZA",c))==result
            with pytest.raises(ValueError):await r.research("market","https://localhost/",c)
    asyncio.run(go())
    assert len(calls)==3
