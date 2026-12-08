from datetime import timedelta
import asyncio
from fastapi.testclient import TestClient
from cryptography.fernet import Fernet
from app import main, growth_scorecard as g, workforce

def configure(tmp_path, monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"growth.db"))
    for name in ("NEXUS_DURABLE_STORAGE_VERIFIED","NEXUS_KNOWLEDGE_ENABLED","WORKFORCE_ENABLED","AUTONOMY_ENABLED","PRIVACY_TERMS_APPROVED","GROWTH_SCORECARD_ENABLED","GROWTH_RECURRING_DRAFTS_ENABLED"):
        monkeypatch.setenv(name,"true")
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    monkeypatch.setenv("AUTONOMY_KILL_SWITCH","false")
    monkeypatch.setenv("NEXUS_MEMORY_KEY",Fernet.generate_key().decode())
    monkeypatch.setenv("MODEL_ROUTER_ENABLED","false")
    main.init_db()
    with main.db() as c:
        for tenant in ("a","b"):
            c.execute("INSERT INTO tenants(id,email,business,plan,status,paid_until,created_at) VALUES(?,?,?,?,?,?,?)",
                      (tenant,tenant+"@example.com","Example","professional","active",(g.utc()+timedelta(days=10)).isoformat(),g.utc().isoformat()))

def numbers(**v):
    return {k:str(v[k]) if k in v else "" for k in g.METRICS}

def test_evidence_and_recurring_mission(tmp_path,monkeypatch):
    configure(tmp_path,monkeypatch)
    a="tenant:a"
    with main.db() as c:
        g.save(c,a,(g.week_start()-timedelta(days=14)).isoformat(),"ZAR",numbers(revenue=1000,qualified_leads=10,response_minutes=10))
        g.save(c,a,(g.week_start()-timedelta(days=7)).isoformat(),"ZAR",numbers(revenue=1100,qualified_leads=12,response_minutes=20))
        assert g.records(c,"tenant:b")==[]
        r=g.snapshot(c,a)
        assert r["next_objective"]=="operations"
        assert next(x for x in r["rows"] if x["key"]=="revenue")["percent"]=="+10.0"
        assert next(x for x in r["rows"] if x["key"]=="response_minutes")["direction"]=="declined"
        g.set_schedule(c,a,"services","website",True)
        ident=g.schedule(c)
        assert ident
        assert g.schedule(c) is None
        assert workforce.get(c,a,ident)["mission"]["facts"]["objective"]=="operations"
        assert not workforce.get(c,a,ident)["mission"]["use_models"]
    asyncio.run(workforce.tick(main.db))
    with main.db() as c:
        assert g.last_heartbeat(c)["recent"]
        assert len(workforce.listing(c,a))==1
        c.execute("UPDATE tenants SET paused=1 WHERE id='a'")
        assert g.schedule(c) is None

def test_public_scorecard_safe(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"preview.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as c:
        assert c.get("/growth-scorecard").status_code==200
        assert c.get("/subscription").status_code==200
        assert c.get("/portal/growth").status_code==403
        assert c.post("/portal/growth").status_code==403
        assert c.post("/subscribe").status_code==403
