import asyncio
from fastapi.testclient import TestClient
from app import main, commercial_growth as cg, growth_os as go, growth_director as gd

def test_priority_evidence():
    assert go.priority({"verified_active_accounts":0,"account_status":{"pending":2},"receipt_count":0})[0]=="conversion"
    assert go.priority({"verified_active_accounts":0,"account_status":{},"receipt_count":0})[0]=="growth"
    assert go.priority({"verified_active_accounts":1,"account_status":{},"receipt_count":1,"paid_portal_tokens_issued":0})[0]=="operations"
    assert go.priority({"verified_active_accounts":1,"account_status":{},"receipt_count":1,"paid_portal_tokens_issued":1})[0]=="profit"

def setup(monkeypatch,tmp_path):
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"growth-os.db"))
    for k,v in {"GROWTH_OS_ENABLED":"true","GROWTH_OS_DAILY_SPECIALISTS":"5","GROWTH_DIRECTOR_ENABLED":"true","GROWTH_DIRECTOR_PAUSED":"false","AUTONOMY_ENABLED":"true","AUTONOMY_KILL_SWITCH":"false","COMMERCIAL_BRAND_FREE_AI_ENABLED":"true","MODEL_OPENROUTER_FREE_VERIFIED":"true","MODEL_OPENROUTER_TERMS_REVIEWED":"true","OPENROUTER_API_KEY":"fixture"}.items():monkeypatch.setenv(k,v)

def test_daily_capacity_and_private_results(monkeypatch,tmp_path):
    setup(monkeypatch,tmp_path)
    calls=[]
    async def fake(client,task,facts):
        calls.append(task)
        return {"result":"passed_zero_cost_structured_output","reported_cost_usd":"0.00","draft":{"summary":"Private sample"}}
    monkeypatch.setattr(go.free_generation,"generate",fake)
    with TestClient(main.app):
        with main.db() as c:gd.cycle(c)
        snap=lambda c:cg.snapshot(c,include_referrals=False)
        r=asyncio.run(go.cycle(main.db,snap,cg.reserve_once))
        assert r["generated"]==5
        assert len(calls)==5
        assert asyncio.run(go.cycle(main.db,snap,cg.reserve_once))["generated"]==0
        assert len(calls)==5
        with main.db() as c:
            assert c.execute("SELECT COUNT(*) FROM growth_director_drafts WHERE channel LIKE 'os_%'").fetchone()[0]==6
            assert all(not d["channel"].startswith("os_") for d in gd.snapshot(c)["drafts"])

def test_provider_failure_opens_daily_circuit(monkeypatch,tmp_path):
    setup(monkeypatch,tmp_path)
    calls=[]
    async def fake(*args):
        calls.append(1)
        raise go.free_generation.ProbeError("free_tier_not_confirmed")
    monkeypatch.setattr(go.free_generation,"generate",fake)
    with TestClient(main.app):
        with main.db() as c:gd.cycle(c)
        snap=lambda c:cg.snapshot(c,include_referrals=False)
        assert asyncio.run(go.cycle(main.db,snap,cg.reserve_once))["status"]=="free_tier_not_confirmed"
        assert asyncio.run(go.cycle(main.db,snap,cg.reserve_once))["status"]=="provider_circuit_open"
        assert len(calls)==1
