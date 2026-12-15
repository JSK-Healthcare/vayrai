"""Independent inference rollout for each of the 100 registered brand specialists.
Durable bounded jobs; no private evidence is transmitted to providers.
Only fixed, permission-scoped read-only external actions are executable.
"""
import asyncio,json,os,uuid,time,hashlib,re
from datetime import datetime,timezone,timedelta
import httpx
from . import omni3,omni3_execution as execution,model_router,free_generation,global_visibility

PREFIX="os_model3_"
DAILY_CAP=12
EXPANDED_DAILY_CAP=15
def daily_cap():return EXPANDED_DAILY_CAP if model_router.cloudflare_brand_ready() else DAILY_CAP
OWNED_PROBES={"Technical SEO analyst":"/robots.txt","SEO strategist":"/sitemap.xml",
              "Infrastructure analyst":"/health","Reliability specialist":"/",
              "AI search discovery specialist":"/sitemap.xml"}
def now():return datetime.now(timezone.utc)
def enabled():return execution.enabled() and os.getenv("OMNI3_INDEPENDENT_MODELS_ENABLED","true")=="true"
def gate(c):return enabled() and execution.gate(c)
def eligible_models():
    return [m for m in model_router.MODELS.values() if model_router.configured(m)
            or (m.provider=="openrouter" and model_router.strict_brand_free())
            or (m.provider=="cloudflare" and model_router.cloudflare_brand_ready())]
def initialise(db):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            if not gate(c):c.execute("COMMIT");return 0
            report=omni3.previous(c);today=now().date().isoformat()
            if not report or str(report.get("hour",""))[:10]!=today:c.execute("COMMIT");return 0
            latest=c.execute("SELECT MAX(run_day) FROM growth_director_drafts WHERE channel LIKE 'os_model3_%'").fetchone()[0]
            if latest:
                left=c.execute("SELECT COUNT(*) FROM growth_director_drafts WHERE run_day=? AND channel LIKE 'os_model3_%' AND state IN ('queued','running')",(latest,)).fetchone()[0]
                if left or (now().date()-datetime.fromisoformat(str(latest)).date()).days<30:c.execute("COMMIT");return 0
            for r in omni3.catalog():
                body={"role_id":r["id"],"created_at":now().isoformat(),"attempts":0,"lease":None,"lease_until":None,"last_attempt_day":None}
                c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",
                          (today+":"+PREFIX+r["id"],today,PREFIX+r["id"],r["name"],json.dumps(body),"queued"))
            c.execute("COMMIT");return 100
        except Exception:c.execute("ROLLBACK");raise
def claim(db):
    if not eligible_models():return None
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            if not gate(c):c.execute("COMMIT");return None
            day=now().date().isoformat();key="omni3:independent:"+day
            slot=c.execute("SELECT count FROM counters WHERE key=?",(key,)).fetchone()
            if slot and int(slot[0])>=daily_cap():c.execute("COMMIT");return None
            rows=c.execute("SELECT id,body,state FROM growth_director_drafts WHERE channel LIKE 'os_model3_%' AND state IN ('queued','running') ORDER BY run_day,channel LIMIT 100").fetchall()
            for row in sorted(rows,key=lambda r: (int(json.loads(r["body"]).get("attempts",0)),r["id"])):
                d=json.loads(row["body"])
                if row["state"]=="running" and str(d.get("lease_until") or "")>now().isoformat():continue
                if d.get("last_attempt_day")==day:continue
                d["attempts"]=int(d.get("attempts",0))+1;d["last_attempt_day"]=day
                d["lease"]=uuid.uuid4().hex;d["lease_until"]=(now()+timedelta(minutes=5)).isoformat()
                c.execute("INSERT INTO counters(key,count) VALUES(?,1) ON CONFLICT(key) DO UPDATE SET count=count+1",(key,))
                c.execute("UPDATE growth_director_drafts SET state='running',body=? WHERE id=?",(json.dumps(d),row["id"]))
                c.execute("COMMIT");return {"id":row["id"],**d}
            c.execute("COMMIT");return None
        except Exception:c.execute("ROLLBACK");raise
async def infer(db,role,job):
    with db() as c:
        if not gate(c):return None,"paused"
        report=omni3.previous(c) or {}
        evidence=report.get("evidence",{}).get(role["signal"]) is not None
    facts=model_router.facts_for("omni3_agent",{"role":role["id"],"role_name":role["name"],"department":role["department"],"assignment":role["action"],"evidence":"available" if evidence else "missing","risk":execution.risk(role)})
    models=eligible_models()
    # Rotate providers per specialist; permit at most two distinct reserved provider calls per job attempt.
    if models:
        offset=sum(ord(x) for x in role["id"])+job["attempts"]-1
        offset%=len(models);models=models[offset:]+models[:offset]
    attempted=set();last_reason="provider_quota_or_permission_unavailable"
    async with httpx.AsyncClient(timeout=httpx.Timeout(25,connect=5),follow_redirects=False,trust_env=False) as client:
        for m in models:
            if m.provider in attempted or len(attempted)>=2:continue
            with db() as c:
                if not gate(c):return None,"paused"
                if not model_router.reserve(c,m,brand_rollout=(m.provider=="openrouter")):continue
            attempted.add(m.provider)
            day=model_router.day()
            started=time.monotonic();receipt=None
            try:
                if m.provider=="openrouter":
                    out=await free_generation.generate(client,"omni3_agent",facts)
                    if out.get("result")!="passed_zero_cost_structured_output":raise ValueError("Unverified free output")
                    result=out["draft"];label=out.get("model") or "free router"
                    receipt={"generation_id":out.get("provider_generation_id"),"reported_cost_usd":out.get("reported_cost_usd"),"output_sha256":out.get("output_sha256")}
                elif m.provider=="cloudflare" and model_router.cloudflare_brand_ready():
                    out=await model_router.cloudflare_brand_request(facts,client)
                    result=out["output"];label=m.label
                    receipt={"provider_request_id":out["provider_request_id"],"transport_ray_id":out.get("transport_ray_id"),"cost_basis":out["cost_basis"],"output_sha256":hashlib.sha256(json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()}
                else:
                    result=await model_router.request(m,"omni3_agent",facts,client);label=m.label
            except Exception as exc:
                with db() as c:model_router.outcome(c,m,False,day)
                last_reason=exc.reason if isinstance(exc,model_router.CloudflareInferenceError) else free_generation.safe_error(exc)
                continue
            with db() as c:model_router.outcome(c,m,True,day)
            return {"provider":m.provider,"model":label,"output":result,"observed_at":now().isoformat(),"receipt":receipt,"role_id":role["id"],"attempt":job["attempts"],"duration_ms":round((time.monotonic()-started)*1000),"assignment_sha256":hashlib.sha256(json.dumps(facts,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()},"validated"
    return None,last_reason
async def scoped_action(db,role):
    # Tool arguments derive from the registered role, NEVER from model text.
    path=OWNED_PROBES.get(role["name"])
    if not path:return {"status":"no_external_adapter","external_requests":0}
    with db() as c:
        if not gate(c):return {"status":"paused","external_requests":0}
    if os.getenv("OMNI3_OWNED_PROBES_ENABLED","true")!="true":return {"status":"disabled","external_requests":0}
    url="https://www.vayrai.com"+path
    started=time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=12,follow_redirects=False,trust_env=False) as client:
            r=await global_visibility.get_owned(client,url)
        return {"status":"observed","external_requests":1,"action":"owned_https_read","path":path,
                "http":r.status_code,"success":r.status_code==200,"duration_ms":round((time.monotonic()-started)*1000),"observed_at":now().isoformat()}
    except Exception as exc:
        return {"status":"observation_failed","external_requests":1,"action":"owned_https_read","path":path,"error":type(exc).__name__,"observed_at":now().isoformat()}
def finish(db,job,result,reason,action):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            row=c.execute("SELECT body,state FROM growth_director_drafts WHERE id=?",(job["id"],)).fetchone()
            if not row or row["state"]!="running":c.execute("COMMIT");return False
            d=json.loads(row["body"])
            if d.get("lease")!=job["lease"]:c.execute("COMMIT");return False
            if not gate(c):c.execute("COMMIT");return False
            d.update({"lease":None,"lease_until":None,"model_result":result,"last_status":reason,"action":action,"updated_at":now().isoformat()})
            # Failed or quota-limited calls remain queued across days. A verified inference is required for completion.
            state="completed" if result else "queued"
            c.execute("UPDATE growth_director_drafts SET state=?,body=? WHERE id=?",(state,json.dumps(d),job["id"]))
            c.execute("COMMIT");return True
        except Exception:c.execute("ROLLBACK");raise
def summary(c,private=False):
    latest=c.execute("SELECT MAX(run_day) FROM growth_director_drafts WHERE channel LIKE 'os_model3_%'").fetchone()[0]
    rows=c.execute("SELECT headline,body,state FROM growth_director_drafts WHERE run_day=? AND channel LIKE 'os_model3_%' ORDER BY channel",(latest,)).fetchall() if latest else []
    validated=0;attempts=0;external=0;passed=0;providers=set();states={};details=[];receipts=set();receipt_roles=0
    for row in rows:
        d=json.loads(row["body"]);r=d.get("model_result");a=d.get("action") or {}
        states[row["state"]]=states.get(row["state"],0)+1;attempts+=int(d.get("attempts",0))
        if r:
            validated+=1;providers.add(r["provider"])
            proof=r.get("receipt") or {}
            gen=proof.get("generation_id")
            output=r.get("output")
            digest=hashlib.sha256(json.dumps(output,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
            if isinstance(gen,str) and re.fullmatch(r"gen-[A-Za-z0-9_-]{1,180}",gen) and gen not in receipts and proof.get("reported_cost_usd")=="0.00" and proof.get("output_sha256")==digest and r.get("role_id")==d.get("role_id") and row["state"]=="completed":
                receipts.add(gen);receipt_roles+=1
        external+=int(a.get("external_requests",0));passed+=int(a.get("success") is True)
        if private:details.append({"role":row["headline"],"state":row["state"],"model_result":r,"last_status":d.get("last_status"),"action":a})
    out={"round_started":str(latest) if latest else None,"jobs":len(rows),"model_powered_roles":validated,"attempts":attempts,"providers":sorted(providers),"states":states,"external_read_attempts":external,"external_read_passes":passed,"external_write_actions":0,"daily_attempt_cap":daily_cap(),"provider_receipt_roles":receipt_roles,"legacy_or_missing_receipt_roles":validated-receipt_roles,"registered_roles":100,"evidence_scope":"Independent provider calls; not 100 distinct model architectures or independent third-party certification."}
    if private:out["details"]=details
    return out
def self_check():
    roles=omni3.catalog()
    assert len(roles)==len({r["id"] for r in roles})==100
    assert set(OWNED_PROBES).issubset({r["name"] for r in roles})
    assert all(p in ("/","/health","/robots.txt","/sitemap.xml") for p in OWNED_PROBES.values())
    for r in roles:
        model_router.facts_for("omni3_agent",{"role":r["id"],"role_name":r["name"],"department":r["department"],"assignment":r["action"],"evidence":"missing","risk":execution.risk(r)})
    return {"registered_model_assignments":100,"daily_attempt_cap":daily_cap(),"scoped_read_adapters":len(OWNED_PROBES)}
async def verify_cloudflare(db,client=None):
    # A bounded public-brand inference probe, sharing the real provider quota.
    # It is not counted as an independent specialist completion.
    if not model_router.cloudflare_brand_ready():return {"status":"disabled"}
    m=model_router.MODELS["cloudflare"];day=model_router.day()
    with db() as c:
        if not gate(c):return {"status":"paused"}
        row=c.execute("SELECT successes FROM model_attempts WHERE day=? AND provider=?",(day,m.provider)).fetchone()
        if row and row[0]>0:return {"status":"already_observed_today"}
        from . import commercial_growth
        if not commercial_growth.reserve_once(c,"omni3:cf-probe:native-v2:"+day):return {"status":"already_attempted_today"}
        if not model_router.reserve(c,m):return {"status":"quota_or_circuit"}
    role=omni3.catalog()[0]
    facts=model_router.facts_for("omni3_agent",{"role":role["id"],"role_name":role["name"],"department":role["department"],"assignment":role["action"],"evidence":"missing","risk":execution.risk(role)})
    start=time.monotonic()
    try:
        async def run(h):return await model_router.cloudflare_brand_request(facts,h)
        if client is not None:out=await run(client)
        else:
            async with httpx.AsyncClient(timeout=httpx.Timeout(40,connect=5),follow_redirects=False,trust_env=False) as h:out=await run(h)
        with db() as c:model_router.outcome(c,m,True,day)
        return {"status":"validated","provider":"cloudflare","model":m.model,"provider_request_id":out["provider_request_id"],"transport_ray_id":out.get("transport_ray_id"),"output_sha256":hashlib.sha256(json.dumps(out["output"],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest(),"duration_ms":round((time.monotonic()-start)*1000),"cost_basis":out["cost_basis"],"specialist_completion":False}
    except Exception as exc:
        with db() as c:model_router.outcome(c,m,False,day)
        return {"status":"not_verified","reason":exc.reason if isinstance(exc,model_router.CloudflareInferenceError) else type(exc).__name__}
async def loop(db):
    try:print("VAYRAI_MODEL3_SELF_CHECK "+json.dumps(self_check()),flush=True)
    except Exception as exc:print("VAYRAI_MODEL3_SELF_CHECK failed="+type(exc).__name__,flush=True);return
    print("VAYRAI_MODEL3_CAPACITY "+json.dumps({"eligible_providers":sorted({m.provider for m in eligible_models()}),"router_gate":model_router.gate(),"brand_free_route":model_router.strict_brand_free(),"daily_attempt_cap":daily_cap()}),flush=True)
    try:
        if model_router.cloudflare_brand_ready():
            result=await verify_cloudflare(db)
            print("VAYRAI_CLOUDFLARE_INFERENCE "+json.dumps(result,sort_keys=True),flush=True)
    except Exception as exc:print("VAYRAI_CLOUDFLARE_INFERENCE status=not_verified reason="+type(exc).__name__,flush=True)
    await asyncio.sleep(45)
    while True:
        try:
            added=await asyncio.to_thread(initialise,db)
            job=await asyncio.to_thread(claim,db)
            if job:
                role=execution.rolemap()[job["role_id"]]
                result,reason=await infer(db,role,job)
                action=await scoped_action(db,role) if result else None
                await asyncio.to_thread(finish,db,job,result,reason,action)
                print("VAYRAI_MODEL3_ATTEMPT "+json.dumps({"role":role["id"],"status":reason,"validated":bool(result),"provider":result["provider"] if result else None}),flush=True)
            if added or job:
                with db() as c:out=summary(c)
                print("VAYRAI_MODEL3 "+json.dumps(out,sort_keys=True),flush=True)
        except Exception as exc:print("VAYRAI_MODEL3 error="+type(exc).__name__,flush=True)
        await asyncio.sleep(60)
