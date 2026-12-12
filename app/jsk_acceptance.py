"""One-shot JSK public-business acceptance test. No real accounts or clinical data.
All writes are limited to a dedicated test marker; no checkout, email, or posting.
"""
import asyncio,json,os,time
from urllib.parse import urlsplit
import httpx
from . import (omni4,omni3_execution,omni3_models,omni3_integrations,
               workforce,assessment,omni2,research_live,model_router,free_generation,
               commercial_growth)
KEY="acceptance:jsk-healthcare-software:20261212:v1"
JSK="https://www.jskhealthcare.co.za"
VAYRAI="https://www.vayrai.com"
PROFILE=[{"kind":"brand","title":"Business","body":"JSK Healthcare — public healthcare software enterprise, South Africa."},
 {"kind":"product","title":"Public offerings","body":"Hospital and clinic information systems, EHR, telemedicine, billing and healthcare analytics."},
 {"kind":"objective","title":"Synthetic objective","body":"Qualify hospital and clinic software demonstration enquiries; no real customer records."},
 {"kind":"policy","title":"Test boundary","body":"Non-clinical B2B marketing only. No patient information, clinical decisions, unverified compliance claims or external publishing."}]
def log(name,status,**details):
    print("VAYRAI_JSK_TEST "+json.dumps({"test":name,"status":status,**details},sort_keys=True),flush=True)
async def probe(client,base,path):
    start=time.monotonic()
    try:
        # Fixed authorised public destinations; no redirect to registration or clinical hosts.
        r=await client.get(base+path)
        return {"path":path,"http":r.status_code,"ms":round((time.monotonic()-start)*1000),
                "status":"passed" if r.status_code==200 else "not_verified"}
    except Exception as exc:return {"path":path,"status":"not_verified","error":type(exc).__name__}
async def run(db):
    if os.getenv("JSK_ACCEPTANCE_TEST_20261212")!="true":return
    await asyncio.sleep(25)
    with db() as c:
        if not omni3_execution.gate(c):log("suite","blocked_by_autonomy_gate");return
        if not commercial_growth.reserve_once(c,KEY):return
    log("suite","started",mode="public business and synthetic local mission only")
    async with httpx.AsyncClient(timeout=httpx.Timeout(12,connect=5),follow_redirects=False,trust_env=False) as client:
        for base,paths,label in ((JSK,("/", "/products/hmis","/products/cmis","/products/ehr","/medical-billing","/contact"),"jsk_public_routes"),
          (VAYRAI,("/","/omni4","/omni3","/assessment","/website-audit","/workforce","/intelligence/try","/research","/nexus/studio","/growth-scorecard","/subscription","/health","/test-centre"),"vayrai_public_routes")):
            results=[]
            for i in range(0,len(paths),3):results.extend(await asyncio.gather(*(probe(client,base,p) for p in paths[i:i+3])))
            log(label,"passed" if all(r["status"]=="passed" for r in results) else "partial",results=results)
        try:
            if research_live.ready():
                market=await research_live.market(client,"ZA")
                log("market_research","passed" if market.get("rows") else "no_observations",observations=market.get("rows",[]),note="World Bank public indicators, not demand forecast")
            else:log("market_research","disabled")
        except Exception as exc:log("market_research","unavailable",error=type(exc).__name__)
    try:
        p=workforce.mission("services","growth","linkedin")
        p["business"]="JSK Healthcare — software test"
        p["private_context"]=PROFILE
        while workforce.next_task(p):workforce.advance(p)
        done=sum(t["state"]=="complete" for t in p["tasks"])
        log("workforce_mission","passed" if done==len(p["tasks"]) and p["state"]=="awaiting_review" else "failed",
            completed=done,total=len(p["tasks"]),state=p["state"],external_actions=p["external_actions"],
            outputs=[{"task":t["id"],"title":t["artifact"]["title"]} for t in p["tasks"]])
        ident="synthetic-jsk-test";scope="tenant:synthetic-jsk-test"
        encrypted=workforce._encode(p,scope,ident,1)
        row={"scope":scope,"id":ident,"version":1,"state":p["state"],"ciphertext":encrypted,"updated_at":workforce.stamp()}
        ok=workforce._decode(row)["mission"]["business"]==p["business"]
        try:workforce._decode({**row,"scope":"tenant:synthetic-other"});rejected=False
        except ValueError:rejected=True
        log("synthetic_mission_encryption","passed" if ok and rejected else "failed",round_trip=ok,cross_scope_rejected=rejected)
    except Exception as exc:log("workforce_or_encryption","failed",error=type(exc).__name__)
    try:
        with db() as c:
            report=omni4.collect(c)
            integration=omni3_integrations.current(c)
            models=omni3_models.summary(c)
        log("enterprise_cycle","passed",systems=len(omni4.SYSTEMS),advanced=len(omni4.ADVANCED),
            model_roles=models["model_powered_roles"],market_sources=report["market"]["retrieved"],
            assets=sum(int(v["available"]) for v in report["creative"]["assets"].values()),policy_checks=report["evolution"]["policy_self_checks"],
            integration_verified=integration.get("verified",0),note="Existing brand evidence, not JSK performance")
    except Exception as exc:log("enterprise_cycle","failed",error=type(exc).__name__)
    try:
        answers={"industry":"health","goal":"customers","visibility":"some","followup":"partial","content":"sometimes","operations":"some"}
        assessment.clean_answers(answers)
        log("assessment_schema","passed",industry="healthcare category",model_assessment_ready=assessment.ready(),note="Synthetic categories only")
        m=model_router.MODELS["openrouter"]
        with db() as c:allowed=omni3_execution.gate(c) and model_router.strict_brand_free() and model_router.reserve(c,m,brand_rollout=True)
        if not allowed:log("model_assessment","blocked_by_existing_quota_or_permission")
        else:
            day=model_router.day()
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(30,connect=5),follow_redirects=False,trust_env=False) as c:
                    out=await free_generation.generate(c,"assessment",answers)
                ok=out.get("result")=="passed_zero_cost_structured_output" and out.get("reported_cost_usd")=="0.00"
                with db() as c:model_router.outcome(c,m,ok,day)
                log("model_assessment","passed" if ok else "not_verified",provider="openrouter",reported_cost_usd=out.get("reported_cost_usd"),note="Generic synthetic category review; no JSK private data")
            except Exception as exc:
                with db() as c:model_router.outcome(c,m,False,day)
                log("model_assessment","unavailable",reason=free_generation.safe_error(exc))
    except Exception as exc:log("model_assessment","failed",error=type(exc).__name__)
    try:
        with db() as c:allowed=omni3_execution.gate(c) and omni2.audit_ready() and omni2.quota(c,1)
        if allowed:
            audit=await omni2.inspect(JSK)
            log("jsk_pagespeed","passed" if audit["scores"] else "unavailable",scores=audit["scores"],recommendations=audit.get("recommendations",[])[:6],note=audit.get("note"))
        else:log("jsk_pagespeed","blocked_by_quota_or_permission")
    except Exception as exc:log("jsk_pagespeed","failed",error=type(exc).__name__)
    log("suite","finished",live_charges=0,customer_records_created=0,emails_sent=0,published_posts=0,clinical_system_access=0)
