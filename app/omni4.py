"""OMNI 4.0 commercial growth coordinator.
Uses existing approved production adapters, not arbitrary tools or new spend.
Brand aggregate evidence stays local; paid tenant evidence is isolated.
"""
import asyncio,json,os
from datetime import datetime,timezone
from . import (omni3,omni3_execution,omni3_models,omni3_integrations,model_router,
               commercial_growth,customer_success,nextgen,brand_media,growth_scorecard,
               workforce,global_visibility,research_live)
CHANNEL="os_omni4"
SYSTEMS=(
 ("network","AI Supercomputing Network","Shared inference, verified output receipts and capacity limits"),
 ("acquisition","Autonomous Acquisition Engine","Consented funnel evidence, acquisition priorities and draft briefs"),
 ("market","Global Market Intelligence","World Bank indicators and public regulatory filing evidence"),
 ("creative","Autonomous Creative Factory","Existing branded PNG and MP4 generation with reviewable distribution"),
 ("customer","Intelligent Customer Management","Onboarding and retention signals; existing entitled service workflows"),
 ("profit","Autonomous Financial Intelligence","Reconciled revenue and budget planning, no automatic spending"),
 ("evolution","Software Evolution Engine","Runtime checks and reviewable engineering backlog"),
 ("workforce","Personalised Enterprise Workforce","Entitled, isolated missions and opt-in recurring schedules"))
ADVANCED=(
 ("Neural Intelligence","Persistent daily observations, prior-period comparisons and private business memory"),
 ("Opportunity Hunter","Evidence-ranked acquisition and service improvement opportunities"),
 ("Agent Swarm","Cross-specialist mission coordination using existing persistent worker"),
 ("Creative Factory","Branded media artifacts, editorial planning and verified output checks"),
 ("Experimentation Lab","Consent-based tests with evidence thresholds and rollback rules"),
 ("Evolution Engine","Evidence-led engineering priorities and startup policy tests"),
 ("Profit Intelligence","Receipt-based monitoring and reconciled reinvestment recommendations"))
def enabled():return omni3.enabled() and os.getenv("OMNI4_ENABLED","true")=="true"
def day():return datetime.now(timezone.utc).date().isoformat()
def stamp():return datetime.now(timezone.utc).isoformat()
def gate(c):return enabled() and omni3_execution.gate(c)
def read_draft(c,channel,before=None):
    if before:
        r=c.execute("SELECT run_day,body FROM growth_director_drafts WHERE channel=? AND run_day<? ORDER BY run_day DESC LIMIT 1",(channel,before)).fetchone()
    else:r=c.execute("SELECT run_day,body FROM growth_director_drafts WHERE channel=? ORDER BY run_day DESC LIMIT 1",(channel,)).fetchone()
    if not r:return None
    try:return {"day":str(r[0]),"data":json.loads(r[1])}
    except (TypeError,ValueError):return None
def opportunities(commercial,funnel,retention,visibility):
    # Priority is a deterministic rule, not a predicted financial return.
    result=[]
    def add(key,rank,signal,value,action,kpi):
        result.append({"key":key,"priority":rank,"signal":signal,"value":value,"action":action,"kpi":kpi})
    if visibility.get("checks") and any(not x.get("ok") for x in visibility["checks"]):
        add("reliability",100,"failed sampled endpoints",sum(not x.get("ok") for x in visibility["checks"]),"Investigate verified endpoint failures before increasing traffic","successful HTTPS observations")
    if retention.get("access_risk",0):
        add("onboarding",95,"paid account access flags",retention["access_risk"],"Review paid account access and existing service help workflow","access risk count")
    pending=commercial["account_status"].get("pending",0)
    if pending:
        add("checkout",90,"pending checkouts",pending,"Review reconciliation and consented checkout friction; never duplicate charge","resolved checkout records")
    if not funnel:
        add("measurement",80,"funnel evidence",None,"Enable or verify consented first-party funnel measurement","measured assessment completions")
    elif funnel.get("assessment_completed_30d",0)<30:
        add("assessment",80,"consented assessment completions (30d)",funnel.get("assessment_completed_30d",0),"Publish useful assessment guidance through existing approved editorial workflow; measure uptake","consented assessment completions")
    else:
        add("conversion",75,"checkout page view rate",funnel.get("checkout_view_rate"),"Review assessment call-to-action; only promote statistically supported experiments","consented checkout page visits")
    if retention.get("payment_risk",0):
        add("retention",85,"payment-risk flags",retention["payment_risk"],"Review authorised service continuity workflows","payment-risk flags")
    add("delivery",60,"verified active accounts",commercial["verified_active_accounts"],"Review opt-in private workforce missions and customer activation","customer-confirmed first steps")
    return sorted(result,key=lambda x:(-x["priority"],x["key"]))
def media_status():
    target=brand_media.root()/day()
    out={}
    for kind,name in (("image","campaign.png"),("video","campaign.mp4")):
        f=target/name
        try:size=f.stat().st_size if f.is_file() else 0
        except OSError:size=0
        out[kind]={"available":size>0,"bytes":size}
    return out
def checks():
    try:
        omni3.self_check();omni3_execution.self_check();omni3_models.self_check()
        return {"policy_self_checks":"passed","production_release":"owner_review_required"}
    except Exception as exc:return {"policy_self_checks":"failed","error":type(exc).__name__,"production_release":"blocked"}
def tenant(c,tenant_id):
    scope=workforce.scope_for(tenant_id)
    if not workforce.eligible(c,scope):raise ValueError("Paid workforce access required")
    base=omni3.tenant_status(c,tenant_id)
    if growth_scorecard.ready():
        score=growth_scorecard.snapshot(c,scope);activity=growth_scorecard.activity(c,tenant_id)
        base.update({"activity":activity,"baseline_records":len(score["records"]),"next_objective":score["next_objective"]})
    else:base.update({"activity":None,"baseline_records":0,"next_objective":None})
    schedule=c.execute("SELECT enabled FROM growth_schedule WHERE scope=?",(scope,)).fetchone()
    base["recurring_opt_in"]=bool(schedule and schedule[0])
    return base
def collect(c):
    m=commercial_growth.snapshot(c,include_referrals=False)
    funnel=customer_success.snapshot(c) if customer_success.enabled() else {}
    retention=nextgen.retention(c)
    finance=nextgen.budget(c)
    models=omni3_models.summary(c);jobs=omni3_execution.summary(c)
    visibility=global_visibility.snapshot()
    sources=read_draft(c,"os_nextgen")
    research=(sources or {}).get("data",{}).get("research",[])
    integration=omni3_integrations.current(c)
    exp=nextgen.measurement(c) if nextgen.experiment_enabled() else {}
    market=[{"kind":r.get("kind"),"selection":r.get("selection"),"status":r.get("status"),"evidence":r.get("evidence")} for r in research]
    opp=opportunities(m,funnel,retention,visibility)
    previous=read_draft(c,CHANNEL,day())
    kpis={"active_paid":m["verified_active_accounts"],"estimated_mrr_usd":m["estimated_mrr_usd"],
          "receipt_count":m["receipt_count"],"assessment_completed_30d":funnel.get("assessment_completed_30d"),
          "checkout_views_30d":funnel.get("assessment_checkout_views_30d"),"activated_accounts":funnel.get("explicit_first_step_completed"),
          "model_roles":models["model_powered_roles"],"internal_artifacts":jobs["artifacts"],"published_articles":m["published_articles"]}
    prior=(previous or {}).get("data",{}).get("kpis",{})
    delta={k:v-prior[k] for k,v in kpis.items() if type(v) in (int,float) and type(prior.get(k)) in (int,float)}
    return {"observed_at":stamp(),"kpis":kpis,"prior_day":(previous or {}).get("day"),"delta":delta,
       "network":{"models":models,"internal_jobs":jobs,"eligible_providers":sorted({x.provider for x in omni3_models.eligible_models()})},
       "acquisition":{"funnel":funnel,"opportunities":opp,"published_articles":m["published_articles"],"draft_brief":opp[0] if opp else None},
       "market":{"source_day":(sources or {}).get("day"),"observations":market,"retrieved":sum(r["status"]=="retrieved" for r in market)},
       "creative":{"assets":media_status(),"publication":"existing approved channels only"},
       "customer":{"retention":retention,"funnel":funnel},
       "profit":finance,"evolution":checks(),"experiment":{"variants":exp,"note":"Consent-based checkout visits, not paid conversion"},
       "workforce":{"heartbeat":growth_scorecard.last_heartbeat(c),"active_paid":m["verified_active_accounts"],
          "opt_in_schedules":int(c.execute("SELECT COUNT(*) FROM growth_schedule WHERE enabled=1").fetchone()[0])},
       "integrations":{"verified":integration.get("verified",0),"connections":integration.get("connections",{})},
       "cycle":{"stage":"measure_and_prioritise","next":opp[0]["action"] if opp else "Collect evidence","spend_usd":0,"external_writes":0,
          "note":"Existing authorised workers execute recurring missions and editorial/service workflows. OMNI 4 coordinates evidence; it does not attribute growth or automatically spend."}}
def run(db):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            if not gate(c):c.execute("COMMIT");return {"status":"paused"}
            d=day()
            if not c.execute("SELECT 1 FROM growth_director_cycles WHERE run_day=?",(d,)).fetchone():c.execute("COMMIT");return {"status":"awaiting_growth_cycle"}
            old=read_draft(c,CHANNEL)
            hour=stamp()[:13]
            if old and str(old["data"].get("observed_at",""))[:13]==hour:c.execute("COMMIT");return {"status":"already_recorded"}
            report=collect(c);ident=d+":"+CHANNEL
            if c.execute("SELECT 1 FROM growth_director_drafts WHERE id=?",(ident,)).fetchone():
                c.execute("UPDATE growth_director_drafts SET body=? WHERE id=?",(json.dumps(report,ensure_ascii=False),ident))
            else:c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",
                 (ident,d,CHANNEL,"OMNI 4.0 autonomous growth enterprise",json.dumps(report,ensure_ascii=False),"awaiting_review"))
            brief_id=d+":os_omni4_brief"
            top=report["acquisition"]["draft_brief"]
            if top and not c.execute("SELECT 1 FROM growth_director_drafts WHERE id=?",(brief_id,)).fetchone():
                brief={"objective":top["key"],"observed_signal":top["signal"],"observed_value":top["value"],
                       "proposed_action":top["action"],"measurement":top["kpi"],"review_required":True,
                       "distribution":"existing approved workflows only","external_spend_usd":0}
                c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",
                    (brief_id,d,"os_omni4_brief","Opportunity Hunter — daily acquisition and delivery brief",json.dumps(brief),"awaiting_review"))
            c.execute("COMMIT")
            return {"status":"recorded","systems":len(SYSTEMS),"advanced_systems":len(ADVANCED),
               "model_roles":report["kpis"]["model_roles"],"market_sources":report["market"]["retrieved"],
               "opportunities":len(report["acquisition"]["opportunities"]),"media_assets":sum(int(v["available"]) for v in report["creative"]["assets"].values()),
               "policy_checks":report["evolution"]["policy_self_checks"],"external_writes":0}
        except Exception:c.execute("ROLLBACK");raise
def dispatch_swarm(db):
    # Delegate to the existing opt-in weekly brand scheduler; it owns the
    # idempotency, entitlement, quota and worker permission checks.
    with db() as c:
        if not gate(c) or not workforce.worker_ready(c) or not workforce.eligible(c,"brand") or not model_router.flag("WORKFORCE_BRAND_AUTOSCHEDULE"):
            return {"status":"not_authorised_or_not_ready"}
        mission=workforce.schedule_brand(c)
        return {"status":"mission_queued_or_existing" if mission else "not_due_or_already_scheduled"}
def public_status(c):
    r=read_draft(c,CHANNEL)
    if not r:return {"observed_at":None,"model_roles":0,"market_sources":0,"media_assets":0,"policy_checks":"awaiting first cycle"}
    x=r["data"]
    return {"observed_at":x["observed_at"],"model_roles":x["kpis"]["model_roles"],"market_sources":x["market"]["retrieved"],
            "media_assets":sum(int(v["available"]) for v in x["creative"]["assets"].values()),"policy_checks":x["evolution"]["policy_self_checks"]}
def self_check():
    assert len(SYSTEMS)==8 and len(ADVANCED)==7
    m={"account_status":{"pending":1},"verified_active_accounts":0}
    rows=opportunities(m,{},{"access_risk":1},{"checks":[{"ok":False}]})
    assert rows[0]["key"]=="reliability" and rows[1]["key"]=="onboarding"
    assert all(x["kpi"] for x in rows)
    return {"systems":8,"advanced_systems":7,"priority_checks":"passed"}
async def loop(db):
    try:print("VAYRAI_OMNI4_SELF_CHECK "+json.dumps(self_check()),flush=True)
    except Exception as exc:print("VAYRAI_OMNI4_SELF_CHECK failed="+type(exc).__name__,flush=True);return
    await asyncio.sleep(75)
    while True:
        try:
            result=await asyncio.to_thread(run,db)
            if result.get("status")=="recorded":
                result["swarm"]=await asyncio.to_thread(dispatch_swarm,db)
            print("VAYRAI_OMNI4 "+json.dumps(result,sort_keys=True),flush=True)
        except Exception as exc:print("VAYRAI_OMNI4 error="+type(exc).__name__,flush=True)
        await asyncio.sleep(3600)
