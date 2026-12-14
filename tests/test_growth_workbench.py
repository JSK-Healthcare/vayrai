import asyncio,json,sqlite3
from datetime import timedelta
import httpx,pytest
from cryptography.fernet import Fernet
from app import growth_workbench as gw,google_reporting as gr,omni2,growth_scorecard as gs,enterprise_evidence as ev
from app import tenant_autopilot,nexus_intelligence,main,workforce

def week():return (gs.week_start()-timedelta(days=7)).isoformat()
def setup(monkeypatch):
    c=sqlite3.connect(":memory:",isolation_level=None);c.row_factory=sqlite3.Row
    c.executescript("CREATE TABLE nexus_knowledge(id TEXT PRIMARY KEY,tenant_id TEXT,ciphertext BLOB,created_at TEXT);CREATE TABLE counters(key TEXT PRIMARY KEY,count INTEGER);")
    cipher=Fernet(Fernet.generate_key())
    monkeypatch.setattr(nexus_intelligence,"cipher",lambda:cipher)
    monkeypatch.setattr(tenant_autopilot,"eligible",lambda c,t:t in ("a","b"))
    return c
@pytest.mark.parametrize("source,values",[
    ("ga4",{"sessions":200,"engaged_sessions":120,"key_events":30}),
    ("gsc",{"impressions":1000,"clicks":10}),
    ("shopify",{"orders":12,"revenue_minor":10000,"refund_minor":500}),
    ("woocommerce",{"orders":4,"revenue_minor":2000,"refund_minor":300}),
    ("crm",{"new_leads":10,"qualified_leads":5,"won_deals":2,"opt_outs":1}),
    ("campaign",{"impressions":2000,"clicks":200,"leads":30,"new_customers":10,"revenue_minor":10000,"delivery_cost_minor":7000,"spend_minor":4000}),
])
def test_source_encryption_isolation_and_delete(monkeypatch,source,values):
    c=setup(monkeypatch)
    with pytest.raises(ValueError):gw.save(c,"a",source,week(),"ZAR",values,False)
    gw.save(c,"a",source,week(),"ZAR",values,True)
    assert gw.records(c,"a")[source]["values"]==values
    assert gw.records(c,"b")=={}
    assert b"subscriber_reported" not in c.execute("SELECT ciphertext FROM nexus_knowledge").fetchone()[0]
    assert gw.measures(source,values)
    gw.remove(c,"b",source);assert source in gw.records(c,"a")
    gw.remove(c,"a",source);assert gw.records(c,"a")=={}
    with pytest.raises(ValueError):gw.save(c,"inactive",source,week(),"ZAR",values,True)
def test_reporting_constraints_and_roadmap():
    with pytest.raises(ValueError):gw.counts("gsc",{"clicks":20,"impressions":10})
    with pytest.raises(ValueError):gw.counts("ga4",{"sessions":1,"engaged_sessions":True,"key_events":1})
    with pytest.raises(ValueError):gw.counts("crm",{"new_leads":2,"qualified_leads":3,"won_deals":0,"opt_outs":1})
    v={"impressions":100,"clicks":10,"leads":3,"new_customers":1,"revenue_minor":100,"delivery_cost_minor":80,"spend_minor":40}
    assert gw.measures("campaign",v)["Contribution after stated costs (minor units)"]==-20
    assert gw.measures("gsc",{"clicks":0,"impressions":0})["Search click-through rate (%)"] is None
    plan=gw.roadmap({"campaign":{"values":v}},"profit",next(iter(workforce.INDUSTRIES)))
    assert len(plan)==3 and "negative" in str(plan)
    assert gw.localize("DE")["locale"]=="de-DE" and gw.localize("BR")["currency"]=="BRL"
    q=gw.creative_review("Guaranteed cure","", "ZA");assert len(q["checks"])>=2
def test_google_adapters_require_separate_approval(monkeypatch):
    async def run():
        token="test_token_not_real_123456789"
        monkeypatch.setenv("GOOGLE_REPORTING_GA4_APPROVED","false")
        with pytest.raises(ValueError):await gr.collect("ga4","123",week(),token,[gr.SCOPES["ga4"]])
        monkeypatch.setenv("GOOGLE_REPORTING_GA4_APPROVED","true")
        monkeypatch.setenv("GOOGLE_REPORTING_GSC_APPROVED","true")
        seen=[]
        def mock(r):
            seen.append(r.url.host)
            assert r.headers["Authorization"]=="Bearer "+token
            assert token not in str(r.url)
            p=json.loads(r.content)
            if r.url.host=="analyticsdata.googleapis.com":
                assert p["metrics"]==[{"name":x} for x in ("sessions","engagedSessions","keyEvents")]
                return httpx.Response(200,json={"metricHeaders":[{"name":x} for x in ("sessions","engagedSessions","keyEvents")],"rows":[{"metricValues":[{"value":x} for x in ("200","100","2")]}]})
            assert "sc-domain%3Aexample.com" in str(r.url) and p["dataState"]=="final"
            return httpx.Response(200,json={"rows":[{"clicks":10,"impressions":100}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as h:
            with pytest.raises(ValueError):await gr.collect("ga4","123",week(),token,[],h)
            with pytest.raises(ValueError):await gr.collect("gsc","http://evil.test",week(),token,[gr.SCOPES["gsc"]],h)
            assert not seen
            assert (await gr.collect("ga4","123",week(),token,[gr.SCOPES["ga4"]],h))["values"]["sessions"]==200
            assert (await gr.collect("gsc","sc-domain:example.com",week(),token,[gr.SCOPES["gsc"]],h))["values"]["clicks"]==10
            assert len(seen)==2
    asyncio.run(run())
def test_pagespeed_key_is_header_only(monkeypatch):
    async def run():
        key="test_key_not_real_123456789"
        monkeypatch.setenv("PAGESPEED_API_KEY",key)
        def mock(r):
            assert r.headers["X-Goog-Api-Key"]==key and key not in str(r.url)
            return httpx.Response(200,json={"lighthouseResult":{"categories":{"seo":{"score":0.9}}}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as h:
            assert (await omni2.inspect("example.com",h))["scores"]=={"seo":90}
    asyncio.run(run())
def test_private_workbench_http(monkeypatch,tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"workbench.db"))
    monkeypatch.setenv("VAYRAI_DATABASE_BACKEND","sqlite")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    cipher=Fernet(Fernet.generate_key())
    monkeypatch.setattr(nexus_intelligence,"cipher",lambda:cipher)
    monkeypatch.setattr(tenant_autopilot,"eligible",lambda c,t:t=="a")
    def tenant(token):
        if token!="private-test":raise main.HTTPException(403,"Invalid token")
        return {"id":"a"}
    monkeypatch.setattr(main,"nexus_tenant",tenant)
    with TestClient(main.app,base_url="https://www.vayrai.com") as h:
        with main.db() as c:
            c.execute("INSERT INTO tenants(id,email,business,plan,status,created_at) VALUES(?,?,?,?,?,?)",("a","example@example.test","Synthetic business","professional","active",main.iso()))
        assert h.get("/portal/growth-workbench").status_code==403
        assert h.get("/portal/growth-workbench",params={"token":"private-test"}).status_code==200
        fields={"token":"private-test","action":"import","source":"gsc","consent":"yes","week":week(),"currency":"","clicks":"10","impressions":"500"}
        assert h.post("/portal/growth-workbench",data=fields,headers={"origin":"null","sec-fetch-site":"cross-site"}).status_code==403
        r=h.post("/portal/growth-workbench",data=fields,headers={"origin":"null","sec-fetch-site":"same-origin"},follow_redirects=False)
        assert r.status_code==303
        r=h.get(r.headers["location"])
        assert r.status_code==200 and "2.0" in r.text and "Search click-through rate" in r.text
        assert r.headers["cache-control"]=="no-store"
