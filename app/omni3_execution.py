"""Durable OMNI execution, using the existing approved private draft store.
Jobs are brand-only; no customer facts are sent to model providers.
The only automatic action is writing internal evidence artifacts.
"""
import asyncio,json,os,time,uuid
from datetime import datetime,timezone,timedelta
import httpx
from . import omni3,autonomy,growth_director,workforce,model_router,free_generation,commercial_growth,growth_scorecard

PREFIX="os_agent3_"
VOTES={"proceed","collect_evidence","escalate"}
def now():return datetime.now(timezone.utc)
def enabled():return omni3.enabled() and os.getenv("OMNI3_EXECUTION_ENABLED","true")=="true"
def gate(c):return enabled() and autonomy.enabled() and growth_director.enabled() and not autonomy.emergency_stopped(c)
def rolemap():return {r["id"]:r for r in omni3.catalog()}
def risk(r):
    return "approval_required" if r["signal"] in {"actual_cost","ad_spend","integrations","test_results","crm_quality","email_results","social_results","sales_feedback","support_results"} else "internal"
def local_result(role,evidence,observed):
    signal=role["signal"];value=evidence.get(signal)
    if risk(role)=="approval_required":decision="escalate"
    elif value is None:decision="collect_evidence"
    else:decision="proceed"
    # These are actionable review artifacts; no claimed market data or financial changes.
    result={"signal":signal,"value":value,"observed_at":observed,
            "decision":decision,"deliverable":role["action"],
            "evidence_source":"private OMNI3 executive observation" if value is not None else "not available",
            "measurement":{"input_available":value is not None,"artifact_created":True},
            "external_actions":0}
    if signal in ("availability_gap","delivery_gap","pending","queued") and type(value) is int:
        result["measurement"]["unresolved_count"]=value
        result["measurement"]["review_needed"]=value>0
    return result
def reconcile(votes,local):
    distinct={v["provider"] for v in votes}
    if len(distinct)<2:return {"status":"insufficient_independent_votes","decision":local}
    choices={v["decision"] for v in votes}
    if len(choices)!=1:return {"status":"disagreement","decision":"escalate"}
    if len({v.get("model",v["provider"]) for v in votes})<2:return {"status":"model_identity_not_distinct","decision":local}
    choice=next(iter(choices))
    if choice!=local:return {"status":"policy_conflict","decision":"escalate"}
    return {"status":"agreement","decision":choice}
def enqueue(db):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            if not gate(c):c.execute("COMMIT");return 0
            report=omni3.previous(c)
            day=now().date().isoformat()
            if not report or str(report.get("hour",""))[:10]!=day:c.execute("COMMIT");return 0
            # All 100 roles receive one durable daily job, with two rotating
            # candidates for model consensus; no additional paid inference.
            roles=list(rolemap().values())
            offset=(now().date().toordinal()*2)%len(roles)
            selected={roles[offset]["id"],roles[(offset+1)%len(roles)]["id"]}
            count=0
            for r in roles:
                ident=day+":"+PREFIX+r["id"]
                if c.execute("SELECT 1 FROM growth_director_drafts WHERE id=?",(ident,)).fetchone():continue
                body={"role_id":r["id"],"attempts":0,"created_at":now().isoformat(),"lease":None,
                      "lease_until":None,"consensus_requested":r["id"] in selected,"observation":report["observed_at"],
                      "evidence":{r["signal"]:report.get("evidence",{}).get(r["signal"])}}
                c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",
                          (ident,day,PREFIX+r["id"],r["name"],json.dumps(body),"queued"))
                count+=1
            c.execute("COMMIT");return count
        except Exception:c.execute("ROLLBACK");raise
def claim(db):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            if not gate(c):c.execute("COMMIT");return None
            rows=c.execute("SELECT id,body,state FROM growth_director_drafts WHERE channel LIKE 'os_agent3_%' AND state IN ('queued','running') ORDER BY run_day,channel LIMIT 300").fetchall()
            for row in rows:
                data=json.loads(row["body"])
                if row["state"]=="running" and str(data.get("lease_until") or "")>now().isoformat():continue
                if data.get("attempts",0)>=3:
                    data["lease"]=None;data["failure"]="retry_limit"
                    c.execute("UPDATE growth_director_drafts SET state='failed',body=? WHERE id=?",(json.dumps(data),row["id"]));continue
                data["attempts"]=data.get("attempts",0)+1;data["lease"]=uuid.uuid4().hex
                data["lease_until"]=(now()+timedelta(minutes=5)).isoformat()
                c.execute("UPDATE growth_director_drafts SET state='running',body=? WHERE id=?",(json.dumps(data),row["id"]))
                c.execute("COMMIT");return {"id":row["id"],**data}
            c.execute("COMMIT");return None
        except Exception:c.execute("ROLLBACK");raise
async def consensus(db,role,result):
    scenario=model_router.facts_for("omni3_vote",{"role":role["id"],"role_name":role["name"],"evidence":"available" if result["measurement"]["input_available"] else "missing","risk":risk(role)})
    votes=[];attempted=set()
    async with httpx.AsyncClient(timeout=httpx.Timeout(20,connect=5),follow_redirects=False,trust_env=False) as client:
        for m in model_router.MODELS.values():
            if len(attempted)>=2:break
            if m.provider in attempted or not model_router.configured(m):continue
            with db() as c:
                if not gate(c) or not model_router.reserve(c,m):continue
            attempted.add(m.provider);day=model_router.day()
            try:
                if m.provider=="openrouter":
                    out=await free_generation.generate(client,"omni3_vote",scenario)
                    if out.get("result")!="passed_zero_cost_structured_output":raise ValueError("Unverified free result")
                    vote=out["draft"];label=out.get("model") or "free router"
                else:
                    vote=await model_router.request(m,"omni3_vote",scenario,client);label=m.label
                choice=vote["summary"].strip().lower()
                if choice not in VOTES:raise ValueError("Invalid decision")
                with db() as c:model_router.outcome(c,m,True,day)
                votes.append({"provider":m.provider,"model":label,"decision":choice,"rationale":vote["specialist_tasks"],"evidence_gaps":vote["evidence_gaps"]})
            except Exception:
                with db() as c:model_router.outcome(c,m,False,day)
    return {**reconcile(votes,result["decision"]),"votes":votes,"attempted_providers":len(attempted),"scope":"internal analysis only"}
def finish(db,job,result,consensus_result,duration):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            row=c.execute("SELECT body,state FROM growth_director_drafts WHERE id=?",(job["id"],)).fetchone()
            if not row or row["state"]!="running":c.execute("COMMIT");return False
            data=json.loads(row["body"])
            if data.get("lease")!=job["lease"]:c.execute("COMMIT");return False
            if not gate(c):c.execute("COMMIT");return False
            data.update({"result":result,"consensus":consensus_result,"finished_at":now().isoformat(),"duration_ms":duration,"lease":None,"lease_until":None})
            decision=consensus_result["decision"] if consensus_result else result["decision"]
            state={"proceed":"completed","collect_evidence":"needs_evidence","escalate":"needs_review"}[decision]
            # The action adapter has produced a persisted evidence artifact,
            # not an external post, charge, message or change.
            c.execute("UPDATE growth_director_drafts SET state=?,body=? WHERE id=?",(state,json.dumps(data),job["id"]))
            c.execute("COMMIT");return True
        except Exception:c.execute("ROLLBACK");raise
def execute_adapter(db,role,job):
    """Read actual current first-party evidence and produce an auditable result."""
    e=dict(job["evidence"]);signal=role["signal"];source="private executive observation"
    with db() as c:
        if not gate(c):raise ValueError("Execution paused")
        if signal in ("active","mrr","receipts","pending","delivery_gap","acquisition_gap","articles"):
            m=commercial_growth.snapshot(c,include_referrals=False)
            e[signal]={"active":m["verified_active_accounts"],"mrr":m["estimated_mrr_usd"],
                "receipts":m["gross_receipts_usd"],"pending":m["account_status"].get("pending",0),
                "delivery_gap":max(0,m["verified_active_accounts"]-m["paid_portal_tokens_issued"]),
                "acquisition_gap":int(m["verified_active_accounts"]==0),"articles":m["published_articles"]}[signal]
            source="current verified receipt and operational database queries"
        elif signal=="assessments":
            e[signal]=growth_director.facts(c)["recorded_audit_requests"];source="current assessment count"
        elif signal=="queued":
            e[signal]=int(c.execute("SELECT COUNT(*) FROM workforce_missions WHERE state='queued'").fetchone()[0]);source="current persistent workforce queue"
        elif signal=="provider_count":
            e[signal]=len({x["provider"] for x in model_router.catalog() if x["available"]});source="configured and attested providers, not live success"
    result=local_result(role,e,now().isoformat() if source!="private executive observation" else job["observation"])
    result["evidence_source"]=source if result["measurement"]["input_available"] else "not available"
    result["adapter"]="first_party_read_and_record"
    return result

async def run_job(db):
    job=await asyncio.to_thread(claim,db)
    if not job:return False
    started=time.monotonic();role=rolemap()[job["role_id"]]
    result=await asyncio.to_thread(execute_adapter,db,role,job)
    votes=await consensus(db,role,result) if job["consensus_requested"] else None
    if role["name"]=="Task scheduler" and result["decision"]=="proceed" and (votes is None or votes["status"]=="agreement"):
        # Reuse the explicitly authorised, idempotent weekly brand schedule.
        # No new external action permissions or model consent.
        with db() as c:
            if gate(c) and workforce.worker_ready(c) and workforce.eligible(c,"brand") and model_router.flag("WORKFORCE_BRAND_AUTOSCHEDULE"):
                mission=workforce.schedule_brand(c)
                result["dispatch"]={"adapter":"existing_weekly_brand_schedule","status":"mission_queued_or_existing" if mission else "not_due_or_already_scheduled"}
            else:result["dispatch"]={"adapter":"existing_weekly_brand_schedule","status":"not_authorised_or_worker_not_ready"}
    return await asyncio.to_thread(finish,db,job,result,votes,round((time.monotonic()-started)*1000))
def summary(c,private=False):
    day=now().date().isoformat()
    rows=c.execute("SELECT headline,body,state FROM growth_director_drafts WHERE run_day=? AND channel LIKE 'os_agent3_%' ORDER BY channel",(day,)).fetchall()
    states={};voted=0;agreed=0;artifacts=0;duration=0;details=[]
    for row in rows:
        states[row["state"]]=states.get(row["state"],0)+1
        d=json.loads(row["body"]);q=d.get("consensus") or {}
        voted+=len(q.get("votes",[]));agreed+=int(q.get("status")=="agreement")
        artifacts+=int(bool(d.get("result")));duration+=int(d.get("duration_ms",0))
        if private:details.append({"role":row["headline"],"state":row["state"],"result":d.get("result"),"consensus":d.get("consensus"),"attempts":d.get("attempts"),"duration_ms":d.get("duration_ms")})
    out={"day":day,"jobs":len(rows),"states":states,"artifacts":artifacts,"model_votes":voted,"consensus_agreements":agreed,"execution_ms":duration,"external_actions":0}
    if private:out["details"]=details
    return out
def self_check():
    assert len(rolemap())==100
    assert reconcile([], "proceed")["status"]=="insufficient_independent_votes"
    assert reconcile([{"provider":"a","decision":"proceed"},{"provider":"b","decision":"escalate"}],"proceed")["decision"]=="escalate"
    assert reconcile([{"provider":"a","decision":"proceed"},{"provider":"b","decision":"proceed"}],"proceed")["status"]=="agreement"
    assert reconcile([{"provider":"a","decision":"proceed"},{"provider":"a","decision":"proceed"}],"proceed")["status"]=="insufficient_independent_votes"
    assert all(local_result(r,{},None)["decision"]!="proceed" for r in rolemap().values())
async def loop(db):
    try:self_check();print("VAYRAI_AGENT3_SELF_CHECK passed",flush=True)
    except Exception as exc:print("VAYRAI_AGENT3_SELF_CHECK failed="+type(exc).__name__,flush=True);return
    await asyncio.sleep(40)
    while True:
        try:
            added=await asyncio.to_thread(enqueue,db)
            processed=0
            # bounded batch, no concurrent claims or unbounded provider calls
            for _ in range(10):
                if not await run_job(db):break
                processed+=1
            if added or processed:
                with db() as c:out=summary(c)
                print("VAYRAI_AGENT3 "+json.dumps(out,sort_keys=True),flush=True)
        except Exception as exc:print("VAYRAI_AGENT3 error="+type(exc).__name__,flush=True)
        await asyncio.sleep(15 if enabled() else 120)
