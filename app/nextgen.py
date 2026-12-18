"""Bounded brand marketing operations; no external posting or spending."""
import asyncio, hashlib, json, os, re
from datetime import datetime, timedelta, timezone
import httpx
from . import autonomy, growth, growth_director, research_live, social, publishing

EXPERIMENT="brand_campaign_v1"
COPY={
 "en":("AI-supported business growth","Start with a practical business assessment.","Organise your next marketing campaign.","Explore Professional","Free assessment"),
 "es":("Crecimiento empresarial con apoyo de IA","Empieza con una evaluación práctica de tu negocio.","Organiza tu próxima campaña de marketing.","Explorar Professional","Evaluación gratuita"),
 "fr":("Développement commercial assisté par IA","Commencez par une évaluation pratique de votre entreprise.","Organisez votre prochaine campagne marketing.","Découvrir Professional","Évaluation gratuite"),
 "pt":("Crescimento empresarial com apoio de IA","Comece com uma avaliação prática do seu negócio.","Organize a sua próxima campanha de marketing.","Conhecer Professional","Avaliação gratuita"),
 "de":("KI-gestütztes Unternehmenswachstum","Beginnen Sie mit einer praktischen Unternehmensbewertung.","Planen Sie Ihre nächste Marketingkampagne.","Professional entdecken","Kostenlose Bewertung"),
}
LANG_NAMES={"en":"English","es":"Español","fr":"Français","pt":"Português","de":"Deutsch"}
def flag(k):return os.getenv(k,"false")=="true"
def enabled():return flag("NEXTGEN_MARKETING_ENABLED") and growth_director.enabled() and autonomy.enabled()
def day():return datetime.now(timezone.utc).date().isoformat()
def experiment_enabled():return enabled() and flag("NEXTGEN_EXPERIMENT_ENABLED")
def init_experiment(c):
    c.execute("INSERT OR IGNORE INTO growth_experiments(experiment,b_share_percent,state) VALUES(?,50,'testing')",(EXPERIMENT,))
def assignment(c,visitor):
    init_experiment(c)
    row=c.execute("SELECT b_share_percent FROM growth_experiments WHERE experiment=?",(EXPERIMENT,)).fetchone()
    bucket=int.from_bytes(hashlib.sha256((EXPERIMENT+visitor).encode()).digest()[:4],"big")%100
    return "B" if bucket<int(row[0]) else "A"
def record(c,event,visitor,variant):
    if not growth.visitor_ok(visitor) or variant not in ("A","B") or event not in ("landing_view","campaign_checkout_view"):return False
    actor=hashlib.sha256(visitor.encode()).hexdigest()
    if event!="landing_view" and not c.execute("SELECT 1 FROM growth_events WHERE experiment=? AND event_name='landing_view' AND actor_hash=? AND variant=?",(EXPERIMENT,actor,variant)).fetchone():return False
    return c.execute("INSERT OR IGNORE INTO growth_events(event_name,experiment,variant,actor_hash,created_at) VALUES(?,?,?,?,?)",(event,EXPERIMENT,variant,actor,growth.stamp())).rowcount>0
def measurement(c,since=None):
    cutoff=since or (datetime.now(timezone.utc)-timedelta(days=30)).isoformat()
    out={}
    for v in ("A","B"):
        views=c.execute("SELECT COUNT(*) FROM growth_events WHERE experiment=? AND variant=? AND event_name='landing_view' AND created_at>=?",(EXPERIMENT,v,cutoff)).fetchone()[0]
        clicks=c.execute("""SELECT COUNT(*) FROM growth_events x JOIN growth_events y ON x.actor_hash=y.actor_hash AND x.experiment=y.experiment AND x.variant=y.variant WHERE x.experiment=? AND x.variant=? AND x.event_name='campaign_checkout_view' AND y.event_name='landing_view' AND y.created_at>=?""",(EXPERIMENT,v,cutoff)).fetchone()[0]
        out[v]={"views":int(views),"checkout_views":int(clicks),"rate":clicks/views if views else 0,"interval":growth.wilson_bounds(clicks,views)}
    return out
def optimize(c):
    if not experiment_enabled():return {"status":"disabled"}
    init_experiment(c)
    row=c.execute("SELECT * FROM growth_experiments WHERE experiment=?",(EXPERIMENT,)).fetchone()
    m=measurement(c)
    if row["state"]=="promoted":
        winner=row["last_winner"]
        recent=measurement(c,row["updated_at"])[winner]
        if recent["views"]>=150 and recent["rate"]<float(row["baseline_win_rate"])*0.5:
            c.execute("UPDATE growth_experiments SET b_share_percent=50,state='paused',updated_at=?,last_decision=? WHERE experiment=?",(growth.stamp(),"Post-promotion conversion deterioration",EXPERIMENT))
            return {"status":"rolled_back","metrics":m}
        return {"status":"monitoring","metrics":m}
    if row["state"]!="testing":return {"status":"paused","metrics":m}
    if min(v["views"] for v in m.values())<150 or max(v["checkout_views"] for v in m.values())<10:
        return {"status":"insufficient_evidence","metrics":m}
    winner=next((v for v,w in (("A","B"),("B","A")) if m[v]["interval"][0]>m[w]["interval"][1]),None)
    if not winner:return {"status":"no_clear_winner","metrics":m}
    share=80 if winner=="B" else 20
    reason="Nonoverlapping Wilson intervals for consented checkout page visits; not paid conversion"
    c.execute("UPDATE growth_experiments SET b_share_percent=?,state='promoted',last_winner=?,baseline_win_rate=?,updated_at=?,last_decision=? WHERE experiment=?",(share,winner,m[winner]["rate"],growth.stamp(),reason,EXPERIMENT))
    c.execute("INSERT INTO growth_decisions(experiment,action,reason,created_at) VALUES(?,?,?,?)",(EXPERIMENT,"promote",reason,growth.stamp()))
    return {"status":"promoted","winner":winner,"B_share":share,"metrics":m}
def retention(c):
    now=datetime.now(timezone.utc)
    rows=c.execute("SELECT status,paid_until,portal_token_hash,paused FROM tenants t WHERE EXISTS (SELECT 1 FROM payment_receipts p WHERE p.tenant_id=t.id)").fetchall()
    result={"verified_ever_paid":len(rows),"payment_risk":0,"access_risk":0,"renewal_due_7d":0,"cancelled":0}
    for r in rows:
        if r["status"] in ("past_due","suspended","error"):result["payment_risk"]+=1
        if r["status"]=="cancelled":result["cancelled"]+=1
        if r["status"]=="active":
            if not r["portal_token_hash"]:result["access_risk"]+=1
            try:
                if now<=datetime.fromisoformat(r["paid_until"])<=now+timedelta(days=7):result["renewal_due_7d"]+=1
            except (ValueError,TypeError):pass
    result["method"]="rules-based early warnings; no trained churn predictor or probability"
    return result
def budget(c):
    # Gross receipts cannot establish profit. No cash allocation without complete costs.
    receipts=c.execute("SELECT COALESCE(SUM(amount_cents),0) FROM payment_receipts WHERE received_at>=?",((datetime.now(timezone.utc)-timedelta(days=30)).isoformat(),)).fetchone()[0]
    result={"gross_receipts_30d_usd":int(receipts)/100,"verified_profit_usd":None,"recommended_reinvestment_usd":0,"authorised_ad_spend_usd":0,
        "recommendation":"Maintain zero paid acquisition spend until reconciled refunds, fees, operating costs, tax reserves and an owner-approved budget are available."}
    # Explicit owner-supplied rolling-period reconciliation only; never infer costs
    # or assume that gross receipts equal net profit. Recommendations do not spend.
    try:
        from decimal import Decimal
        if os.getenv("NEXTGEN_FINANCE_RECONCILED_DAY")!=day():return result
        deductions=[Decimal(os.environ[key]) for key in ("NEXTGEN_FEES_30D_USD","NEXTGEN_REFUNDS_30D_USD","NEXTGEN_OPERATING_COSTS_30D_USD","NEXTGEN_TAX_RESERVE_30D_USD")]
        cap=Decimal(os.environ["NEXTGEN_REINVESTMENT_CAP_USD"])
        if any(not x.is_finite() or x<0 or x>10000000 for x in deductions+[cap]):return result
        surplus=Decimal(int(receipts))/100-sum(deductions)
        recommendation=min(cap,max(Decimal(0),surplus)*Decimal("0.20"))
        result.update({"owner_reconciled_surplus_usd":float(surplus.quantize(Decimal("0.01"))),"recommended_reinvestment_usd":float(recommendation.quantize(Decimal("0.01"))),"recommendation":"Planning only: maximum 20% of positive owner-reconciled rolling surplus, limited by the owner cap. No funds will be spent automatically."})
    except (ArithmeticError,KeyError,ValueError):pass
    return result
def platform_plan(run_day=None, history=None):
    from . import editorial
    profiles = {x["name"].lower() for x in social.configured_profiles()}
    story = editorial.story(run_day or day())
    rows = []
    for channel in editorial.CHANNELS:
        copy = editorial.caption(story, channel)
        flags = editorial.review(copy, channel, (history or {}).get(channel, ()))
        target = bool(publishing.target(channel))
        rows.append({"platform":channel, "profile_configured":channel in profiles,
                     "publishing_target_configured":target, "review_flags":flags,
                     "state":"needs_revision" if flags else ("review_required" if target else "draft_only"),
                     "caption":copy})
    return rows


def prior_captions(c, run_day):
    from . import editorial
    history = {channel: [] for channel in editorial.CHANNELS}
    rows = c.execute("SELECT body FROM growth_director_drafts WHERE channel='os_nextgen' AND run_day<? ORDER BY run_day DESC LIMIT 14", (run_day,))
    for row in rows:
        try:
            for item in json.loads(row["body"])["social"]:
                if item["platform"] in history and isinstance(item["caption"], str):
                    history[item["platform"]].append(item["caption"][:3000])
        except (ValueError, KeyError, TypeError):
            continue
    return history


async def evidence():
    country=list(research_live.COUNTRIES)[datetime.now(timezone.utc).date().toordinal()%len(research_live.COUNTRIES)]
    company=list(research_live.COMPANIES)[datetime.now(timezone.utc).date().toordinal()%len(research_live.COMPANIES)]
    async with httpx.AsyncClient(timeout=httpx.Timeout(12,connect=5),follow_redirects=False,trust_env=False) as client:
        results=await asyncio.gather(research_live.market(client,country),research_live.filings(client,company),return_exceptions=True)
    return [{"kind":kind,"selection":selection,"status":"retrieved","evidence":r} if isinstance(r,dict) else {"kind":kind,"selection":selection,"status":"unavailable","error_type":type(r).__name__} for kind,selection,r in zip(("market","filings"),(country,company),results)]
async def cycle(db,reserve_once):
    if not enabled():return {"enabled":False}
    d=day()
    with db() as c:
        if autonomy.emergency_stopped(c):return {"enabled":True,"status":"stopped"}
        if not c.execute("SELECT 1 FROM growth_director_cycles WHERE run_day=?",(d,)).fetchone():return {"enabled":True,"status":"waiting"}
        experiment=optimize(c)
        if not reserve_once(c,"nextgen:daily:"+d):return {"enabled":True,"status":"already_run","experiment":experiment["status"]}
        risk=retention(c);finance=budget(c)
        previous=prior_captions(c,d)
    sources=await evidence()
    result={"research":sources,"experiment":experiment,"retention":risk,"budget":finance,"social":platform_plan(d,previous),"languages":list(LANG_NAMES),"ai_capacity":"Existing verified free router; no paid fallback"}
    with db() as c:
        c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",(d+":os_nextgen",d,"os_nextgen","Next-generation marketing intelligence",json.dumps(result,ensure_ascii=False),"awaiting_review"))
    return {"enabled":True,"status":"recorded","source_retrieved":sum(r["status"]=="retrieved" for r in sources),"experiment":experiment["status"]}
