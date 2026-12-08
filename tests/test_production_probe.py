import sqlite3,asyncio
from pathlib import Path
from fastapi.testclient import TestClient
from app import main,production_probe as p,research_live as r
import httpx

def test_protected_probe(tmp_path,monkeypatch):
    for k,v in {"PRODUCTION_PROBE_ENABLED":"true","NEXUS_PUBLIC_DEMO_ONLY":"true","BILLING_CHECKOUT_ENABLED":"false","AUTONOMY_ENABLED":"false","AUTONOMY_KILL_SWITCH":"true","AUTONOMY_OPS_SECRET":"x"*32,"VAYRAI_PERSISTENT_MOUNT":str(tmp_path),"PUBLIC_RESEARCH_PREWARM":"false","PUBLIC_AI_PREWARM_ENABLED":"false"}.items():monkeypatch.setenv(k,v)
    monkeypatch.setattr(main,"DATABASE",str(tmp_path/"app.db"))
    with TestClient(main.app) as c:
        assert c.post("/internal/production/probe").status_code==403
        headers={"x-vayrai-autonomy-key":"x"*32}
        assert c.post("/internal/production/probe",headers=headers).status_code==409
        monkeypatch.setattr(Path,"is_mount",lambda _:True)
        first=c.post("/internal/production/probe",headers=headers)
        assert first.status_code==200 and first.json()["ticks"]==1
        assert c.post("/internal/production/probe",headers=headers).json()["ticks"]==2
        assert (tmp_path/"infrastructure-probe.backup.sqlite3").is_file()
        assert c.get("/portal").status_code==403
        assert c.post("/subscribe").status_code==403

def test_market_partial_data_and_retry():
    attempts={}
    def handler(req):
        code=req.url.path.split("/")[-1]
        attempts[code]=attempts.get(code,0)+1
        if code=="SP.POP.TOTL" and attempts[code]==1:return httpx.Response(503)
        if code=="NY.GDP.PCAP.CD":return httpx.Response(404)
        return httpx.Response(200,json=[{},[{"countryiso3code":"USA","date":"2024","value":100}]])
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            out=await r.market(c,"US")
            assert len(out["rows"])==2
            assert "2/3" in out["note"]
    asyncio.run(go())
    assert attempts["SP.POP.TOTL"]==2
