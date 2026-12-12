import asyncio
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from app import main, workforce as w, model_router as router

def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"workforce.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","false")
    for k in ("WORKFORCE_ENABLED","WORKFORCE_BRAND_ENABLED","NEXUS_DURABLE_STORAGE_VERIFIED","NEXUS_KNOWLEDGE_ENABLED","AUTONOMY_ENABLED"):
        monkeypatch.setenv(k,"true")
    monkeypatch.setenv("NEXUS_MEMORY_KEY",Fernet.generate_key().decode())
    monkeypatch.setenv("AUTONOMY_KILL_SWITCH","false")
    main.init_db()
    with main.db() as c:
        for t,plan in (("a","professional"),("b","professional")):
            c.execute("INSERT INTO tenants(id,email,business,plan,status,paid_until,created_at) VALUES(?,?,?,?,?,?,?)",
                (t,t+"@example.com","Example",plan,"active",(datetime.now(timezone.utc)+timedelta(days=20)).isoformat(),w.stamp()))

def test_graph_and_downloads():
    for industry in w.INDUSTRIES:
        for objective in w.OBJECTIVES:
            p=w.demo(industry,objective,"website",True)
            assert p["state"]=="awaiting_review" and p["external_actions"]==0
            done=set()
            for t in p["tasks"]:
                assert set(t["depends"])<=done and t["artifact"]["items"]
                done.add(t["id"])
            assert len(done)==7
            assert "vayrai.com" in w.export(p,"report")[0]
            assert "<svg" in w.export(p,"creative")[0]
            assert "Draft — not scheduled" in w.export(p,"calendar")[0]
    with pytest.raises(ValueError):w.demo("arbitrary","growth","website")

def test_private_queue_isolation_review_and_quota(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    with main.db() as c:
        mid=w.create(c,"tenant:a","retail","growth","linkedin")
        assert b"Your business" not in c.execute("SELECT ciphertext FROM workforce_missions").fetchone()[0]
        with pytest.raises(ValueError):w.get(c,"tenant:b",mid)
        with pytest.raises(ValueError):w.review(c,"tenant:a",mid,1,"approve")
        for _ in range(7):
            j=w.claim(c);assert j and w.finish(c,j)
        p=w.get(c,"tenant:a",mid)
        assert p["mission"]["state"]=="awaiting_review"
        assert w.claim(c) is None
        with pytest.raises(ValueError):w.review(c,"tenant:a",mid,1,"approve")
        w.review(c,"tenant:a",mid,p["version"],"approve")
        assert w.get(c,"tenant:a",mid)["mission"]["state"]=="reviewed"
        for _ in range(11):w.create(c,"tenant:a","retail","growth","website")
        with pytest.raises(ValueError):w.create(c,"tenant:a","retail","growth","website")

def test_lease_cancel_and_subscription(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    with main.db() as c:
        mid=w.create(c,"tenant:a","services","campaign","website",True)
        first=w.claim(c)
        assert w.claim(c) is None
        c.execute("UPDATE workforce_missions SET lease_until=? WHERE id=?",("2000-01-01T00:00:00+00:00",mid))
        second=w.claim(c)
        assert second["local_only"] and not w.finish(c,first)
        assert w.finish(c,second)
        nextjob=w.claim(c)
        w.review(c,"tenant:a",mid,nextjob["version"],"cancel")
        assert not w.finish(c,nextjob)
        mid=w.create(c,"tenant:a","services","growth","website")
        c.execute("UPDATE tenants SET paused=1 WHERE id='a'")
        assert w.claim(c) is None
        c.execute("UPDATE tenants SET paused=0 WHERE id='a'")
        monkeypatch.setenv("AUTONOMY_KILL_SWITCH","true")
        assert w.claim(c) is None

def test_model_routing_only_generic_choices(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    calls=[]
    async def fake(db,task,answers,consent=False):
        assert consent and task in ("research","strategy","marketing")
        assert "VAYRAI" not in str(answers)
        router.facts_for(task,answers)
        calls.append(task)
        return {"provider":"test","model":"test","result":{k:"Draft" for k in router.KEYS}}
    monkeypatch.setattr(router,"run",fake)
    with main.db() as c:mid=w.create(c,"brand","services","campaign","linkedin",True)
    async def run():
        for _ in range(7):assert (await w.tick(main.db))["processed"]
        assert not (await w.tick(main.db))["processed"]
    asyncio.run(run())
    assert calls==["research","strategy","marketing"]
    with main.db() as c:
        p=w.get(c,"brand",mid)["mission"]
        assert len([t for t in p["tasks"] if t["model"]])==3

def test_public_demo_routes(tmp_path,monkeypatch):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"public.db"))
    monkeypatch.setenv("NEXUS_PUBLIC_DEMO_ONLY","true")
    with TestClient(main.app) as c:
        r=c.get("/workforce")
        assert r.status_code==200 and "Seven specialists" in r.text
        assert "Research brief and evidence checklist" in r.text
        assert c.get("/workforce/export?kind=creative").status_code==200
        assert c.get("/workforce/export?kind=calendar").status_code==200
        assert c.get("/workforce?industry=bad").status_code==422
        assert c.post("/internal/workforce/tick").status_code==403
        assert c.get("/internal/workforce/brand").status_code==403
        assert c.get("/portal/workforce").status_code==403
        assert c.post("/subscribe").status_code==403

def test_brand_schedule_is_opt_in_and_idempotent(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    monkeypatch.setenv("WORKFORCE_BRAND_AUTOSCHEDULE","false")
    with main.db() as c:
        assert w.schedule_brand(c) is None
        monkeypatch.setenv("WORKFORCE_BRAND_AUTOSCHEDULE","true")
        mid=w.schedule_brand(c)
        assert mid and w.schedule_brand(c) is None
        p=w.get(c,"brand",mid)["mission"]
        assert p["brand"] and not p["use_models"] and p["external_actions"]==0
        assert c.execute("SELECT COUNT(*) FROM workforce_brand_runs").fetchone()[0]==1


def test_omni2_personalised_weekly_workforce(tmp_path,monkeypatch):
    from app import nexus_intelligence as ni,growth_scorecard as gs
    setup(tmp_path,monkeypatch)
    for key in ("OMNI2_ENABLED","GROWTH_SCORECARD_ENABLED","GROWTH_RECURRING_DRAFTS_ENABLED","PRIVACY_TERMS_APPROVED"):
        monkeypatch.setenv(key,"true")
    with main.db() as c:
        c.execute("UPDATE tenants SET business='Private Alpha' WHERE id='a'")
        ni.save(c,"a","brand","Approved brand","Private Alpha brand facts")
        ni.save(c,"a","objective","Goal","Improve qualified enquiries")
        ni.save(c,"b","brand","Other brand","Never copy this other tenant")
        gs.set_schedule(c,"tenant:a","services","website",True)
        mid=gs.schedule(c)
        assert mid and gs.schedule(c) is None
        item=w.get(c,"tenant:a",mid)["mission"]
        assert len(item["tasks"])==10 and not item["use_models"]
        assert item["business"]=="Private Alpha"
        assert "Never copy" not in str(item)
        assert b"Private Alpha" not in c.execute("SELECT ciphertext FROM workforce_missions WHERE id=?",(mid,)).fetchone()[0]
        for _ in range(10):
            job=w.claim(c);assert job and w.finish(c,job)
        p=w.get(c,"tenant:a",mid)["mission"]
        assert p["state"]=="awaiting_review" and p["external_actions"]==0
        assert "Private Alpha brand facts" in w.export(p,"report")[0]
        assert any(t["id"]=="finance" for t in p["tasks"])
        with pytest.raises(ValueError):w.get(c,"tenant:b",mid)
        gs.set_schedule(c,"tenant:a","services","website",False)
        assert gs.schedule(c) is None
