"""VAYRAI brand-only adaptive growth planning. No customer data enters models.
Persist decisions and outputs in the existing private draft store; no schema changes.
"""
import json
import os
from datetime import datetime, timezone
import httpx
from . import free_generation, growth_director, autonomy

ROLES = (
    ("research","research","Market research protocol"),
    ("strategy","strategy","Acquisition strategist"),
    ("creative","creative","Creative campaign studio"),
    ("conversion","sales_review","Conversion and sales enablement"),
    ("executive","executive_review","Executive review and optimisation"),
)
INDUSTRIES=("services","retail","hospitality","other")

def enabled():
    return (os.getenv("GROWTH_OS_ENABLED")=="true"
        and growth_director.enabled()
        and autonomy.enabled()
        and os.getenv("COMMERCIAL_BRAND_FREE_AI_ENABLED")=="true"
        and os.getenv("MODEL_OPENROUTER_FREE_VERIFIED")=="true"
        and os.getenv("MODEL_OPENROUTER_TERMS_REVIEWED")=="true"
        and bool(os.getenv("OPENROUTER_API_KEY")))

def priority(metrics):
    active=metrics["verified_active_accounts"]
    pending=metrics["account_status"].get("pending",0)
    paid=metrics["receipt_count"]
    if pending and not paid:
        return ("conversion","Verify payment completion and remove legitimate checkout friction; avoid duplicate charges.")
    if not active:
        return ("growth","Test useful educational resources and permission-based distribution. No acquisition claims without measured outcomes.")
    if metrics["paid_portal_tokens_issued"]<active:
        return ("operations","Review paid-account access and delivery before scaling.")
    return ("profit","Review cohort retention and actual costs before expanding acquisition capacity.")

def tasks(day,objective):
    industry=INDUSTRIES[datetime.fromisoformat(day).date().toordinal()%len(INDUSTRIES)]
    # Only enumerated public scenarios; real financial and customer data stay local.
    selected={"growth":"growth","conversion":"growth","operations":"operations","profit":"profit"}[objective]
    return {
        "research":{"objective":selected,"industry":industry},
        "strategy":{"objective":selected,"industry":industry},
        "creative":{"objective":"campaign","industry":industry,"channel":"website" if industry=="services" else "linkedin"},
        "conversion":{"scenario":"fictional service business","stage":"new enquiry","goal":"qualify without pressure"},
        "executive":{"scenario":"fictional weekly review","signal":"slower response time","goal":"operational improvement"},
    }

async def cycle(db,snapshot,reserve_once):
    if not enabled():return {"enabled":False}
    day=datetime.now(timezone.utc).date().isoformat()
    with db() as c:
        if autonomy.emergency_stopped(c):return {"enabled":True,"status":"emergency_stop"}
        if not c.execute("SELECT 1 FROM growth_director_cycles WHERE run_day=?",(day,)).fetchone():
            return {"enabled":True,"status":"waiting_for_editorial_cycle"}
        metrics=snapshot(c)
        objective,decision=priority(metrics)
        if reserve_once(c,"growth-os:decision:"+day):
            c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",
                (day+":os_decision",day,"os_decision","Evidence-led growth priorities",
                 json.dumps({"objective":objective,"decision":decision,"metrics":metrics,"status":"local operational evidence; not causal proof","external_spend_usd":0},ensure_ascii=False),"awaiting_review"))
    plan=tasks(day,objective)
    cap=max(0,min(5,int(os.getenv("GROWTH_OS_DAILY_SPECIALISTS","3"))))
    completed=0
    attempted=0
    # One attempt per role per UTC day, including failed calls; no uncontrolled retries.
    # Fail closed for the remainder of the day after the first provider error.
    with db() as c:
        if c.execute("SELECT 1 FROM counters WHERE key=?",("growth-os:halt:"+day,)).fetchone():
            return {"enabled":True,"status":"provider_circuit_open","generated":0}
    async with httpx.AsyncClient(timeout=httpx.Timeout(35,connect=5),follow_redirects=False,trust_env=False) as client:
        for role,task,title in ROLES[:cap]:
            with db() as c:
                if autonomy.emergency_stopped(c) or not enabled():return {"enabled":True,"status":"stopped","generated":completed}
                if not reserve_once(c,"growth-os:attempt:"+day+":"+role):continue
            attempted+=1
            try:
                out=await free_generation.generate(client,task,plan[role])
                if out.get("result")!="passed_zero_cost_structured_output" or out.get("reported_cost_usd")!="0.00":
                    raise ValueError("Unverified free output")
                with db() as c:
                    c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",
                        (day+":os_"+role,day,"os_"+role,title+" — review required",json.dumps(out,ensure_ascii=False),"awaiting_review"))
                completed+=1
            except (httpx.HTTPError,ValueError,RuntimeError,TypeError,KeyError,IndexError,AttributeError) as exc:
                with db() as c:reserve_once(c,"growth-os:halt:"+day)
                return {"enabled":True,"status":free_generation.safe_error(exc),"attempted":attempted,"generated":completed}
    return {"enabled":True,"status":"cycle_completed","attempted":attempted,"generated":completed,"daily_specialist_cap":cap}
