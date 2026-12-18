import asyncio
from contextlib import contextmanager
import sqlite3
import pytest
from app import tenant_autopilot as a, enterprise_evidence as e

def setup(monkeypatch):
    c=sqlite3.connect(":memory:",isolation_level=None)
    c.row_factory=sqlite3.Row
    c.executescript("""
    CREATE TABLE counters(key TEXT PRIMARY KEY,count INTEGER);
    CREATE TABLE tenants(id TEXT PRIMARY KEY,email TEXT,public_id TEXT);
    CREATE TABLE studio_posts(tenant_id TEXT,created_at TEXT,state TEXT);
    CREATE TABLE leads(tenant_id TEXT,created_at TEXT);
    CREATE TABLE workforce_missions(scope TEXT,state TEXT,updated_at TEXT);
    INSERT INTO tenants VALUES('a','a@example.com','a-public'),('b','b@example.com','b-public');
    INSERT INTO studio_posts VALUES('a','2026-12-18T09:00:00Z','draft'),('b','2026-12-18T09:00:00Z','auto_published');
    INSERT INTO leads VALUES('a','2026-12-18T10:00:00Z'),('b','2026-12-18T10:00:00Z'),('b','2026-12-18T11:00:00Z');
    INSERT INTO workforce_missions VALUES('tenant:a','awaiting_review','2026-12-18T11:00:00Z'),('tenant:b','reviewed','2026-12-18T11:00:00Z');
    """)
    monkeypatch.setattr(a,"eligible",lambda c,t:t in ("a","b"))
    monkeypatch.setattr(a,"gate",lambda c,t:a.eligible(c,t) and a.settings(c,t)["enabled"])
    monkeypatch.setattr(a,"public_allowed",lambda c,t:False)
    monkeypatch.setattr(a.growth_scorecard,"ready",lambda:False)
    from app import tenant_social
    monkeypatch.setattr(tenant_social,"enabled",lambda:False)
    @contextmanager
    def db():
        yield c
        c.commit()
    return c,db

def test_private_daily_summary_isolates_tenants(monkeypatch):
    c,_=setup(monkeypatch)
    s=a.executive_summary(c,"a","2026-12-18")
    assert s["activity"]["enquiries"]==1
    assert s["activity"]["published"]==0
    assert s["mission_states"]=={"awaiting_review":1}
    assert s["review_ready_today"]==1
    assert not s["metrics"]
    assert "Review your pending" in s["next_action"]
    body=a.executive_email(s,"https://www.vayrai.com")
    assert "Comparable completed-week measures unavailable" in body
    assert "b@example.com" not in body
    with pytest.raises(ValueError):
        a.executive_summary(c,"free-visitor","2026-12-18")

def test_subscriber_delivery_opt_out_and_no_duplicate(monkeypatch):
    c,db=setup(monkeypatch)
    sent=[]
    def fake_send(dest,subject,body):
        sent.append((dest,subject,body))
        return True
    async def run():
        assert await a.report(db,"a",fake_send,"https://www.vayrai.com","2026-12-18")
        assert not await a.report(db,"a",fake_send,"https://www.vayrai.com","2026-12-18")
        a.set_value(c,"b","reports",0)
        assert not await a.report(db,"b",fake_send,"https://www.vayrai.com","2026-12-18")
        assert not await a.report(db,"free-visitor",fake_send,"https://www.vayrai.com","2026-12-18")
    asyncio.run(run())
    assert len(sent)==1 and sent[0][0]=="a@example.com"
    assert a.executive_summary(c,"a","2026-12-18")["email_state"]==1

def test_current_assessment_import_is_accepted(monkeypatch):
    saved=[]
    monkeypatch.setattr(e,"save",lambda c,t,k,body:saved.append((t,k,body)))
    e.import_assessment(None,"a","VAYRAI | AI-powered business growth\nBusiness growth report: Example\nExecutive summary\n90-day action plan\nImportant safeguards\nHow VAYRAI can support you")
    assert saved[0][0:2]==("a","assessment")
    with pytest.raises(ValueError):
        e.import_assessment(None,"a","unrelated text")
