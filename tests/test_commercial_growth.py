import asyncio
from contextlib import contextmanager
from fastapi.testclient import TestClient
from app import commercial_growth as cg, growth_director as gd, main

def test_commercial_dashboard_private_and_zero_real_revenue(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"commercial-growth.db"))
    monkeypatch.setenv("AUTONOMY_OPS_SECRET","x"*48)
    with TestClient(main.app) as c:
        assert c.get("/internal/commercial/dashboard").status_code==403
        r=c.get("/internal/commercial/dashboard",headers={"x-vayrai-autonomy-key":"x"*48})
        assert r.status_code==200
        assert r.headers["cache-control"]=="no-store"
        assert r.json()["metrics"]["gross_receipts_usd"]==0
        assert r.json()["metrics"]["verified_active_accounts"]==0
        assert c.get("/partners").status_code==200
        assert c.get("/growth-director/rss.xml").status_code==200

def test_growth_cycle_and_ai_draft_are_idempotent(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"daily.db"))
    monkeypatch.setenv("GROWTH_DIRECTOR_ENABLED","true")
    monkeypatch.setenv("GROWTH_DIRECTOR_PAUSED","false")
    monkeypatch.setenv("COMMERCIAL_GROWTH_ENABLED","true")
    monkeypatch.setenv("COMMERCIAL_AI_DRAFTS_ENABLED","true")
    monkeypatch.setenv("COMMERCIAL_SERVICE_REMINDERS_ENABLED","true")
    monkeypatch.setattr(cg.model_router,"available",lambda:True)
    async def fake_model(*args,**kwargs):
        return {"provider":"fixture","result":{"summary":"Private campaign draft"}}
    monkeypatch.setattr(cg.model_router,"run",fake_model)
    def reject_send(*args):
        raise AssertionError("No real paid customer exists")
    with TestClient(main.app):
        result=asyncio.run(cg.daily(main.db,reject_send,"https://www.vayrai.com"))
        assert result["ai_draft_created"]
        assert result["service_reminders_accepted"]==0
        repeat=asyncio.run(cg.daily(main.db,reject_send,"https://www.vayrai.com"))
        assert not repeat["ai_draft_created"]
        with main.db() as c:
            assert c.execute("SELECT COUNT(*) FROM growth_director_drafts WHERE channel='ai_review'").fetchone()[0]==1
            assert all(d["channel"]!="ai_review" for d in gd.snapshot(c)["drafts"])
