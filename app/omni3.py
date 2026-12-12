"""OMNI 3.0: evidence-led orchestration over the existing VAYRAI workforce.

Specialist roles are reusable policies, not separate resident models.
The scheduler performs local analysis and stores reviewable evidence only.
No new external actions, provider spend, credentials, or tenant data transfers.
"""
import asyncio
import json
import os
from datetime import datetime, timezone
from . import autonomy, commercial_growth, growth_director, workforce, growth_scorecard, model_router, nextgen, social

# Role name | primary evidence signal | reviewable action
GROUPS = (
 ("Executive Intelligence", (
 "Chief Executive Officer|priority|Set the next measurable business objective",
 "Chief Operating Officer|delivery_gap|Prioritise delivery bottlenecks",
 "Chief Marketing Officer|acquisition_gap|Coordinate acquisition initiatives",
 "Chief Financial Officer|mrr|Review recurring revenue against actual costs",
 "Chief Technology Officer|availability_gap|Prioritise infrastructure reliability",
 "Chief Risk Officer|availability_gap|Review operational risk and escalation",
 "Chief Customer Officer|delivery_gap|Prioritise successful customer onboarding",
 "Chief Strategy Officer|active|Review commercial strategy against verified demand")),
 ("Marketing Intelligence", (
 "SEO strategist|sitemap|Review indexable destination pages",
 "Technical SEO analyst|availability_gap|Investigate failed public endpoints",
 "Keyword researcher|search_rank|Collect verified search query evidence",
 "Content strategist|articles|Plan useful educational resources",
 "Social strategist|social_results|Review authorised channel performance",
 "Email marketing strategist|email_results|Review consented campaign results",
 "Campaign planner|assessments|Plan an assessment-led acquisition experiment",
 "Brand positioning specialist|acquisition_gap|Review offer clarity",
 "International growth specialist|regional_results|Collect regional performance evidence",
 "Multilingual marketer|languages|Review existing language campaigns",
 "Paid acquisition analyst|ad_spend|Measure advertising return before spending",
 "Partnership strategist|referrals|Review partner-sourced enquiries",
 "Attribution analyst|referrals|Validate referral classification",
 "Conversion rate analyst|pending|Review checkout friction without duplicate charging",
 "AI search discovery specialist|sitemap|Review crawlable authoritative resources")),
 ("Sales Intelligence", (
 "Sales director|active|Review verified active account growth",
 "Lead qualification specialist|assessments|Review assessment-to-enquiry process",
 "Pipeline analyst|pending|Review unresolved checkout stages",
 "Sales enablement specialist|acquisition_gap|Draft evidence-based offer responses",
 "Proposal specialist|assessments|Prepare proposal framework",
 "Objection analyst|sales_feedback|Collect consented customer objections",
 "Account opportunity analyst|active|Review account development opportunities",
 "Pricing analyst|mrr|Review pricing evidence without changing subscriptions",
 "Checkout specialist|pending|Check payment reconciliation process",
 "Sales forecast analyst|history|Collect comparable historical observations",
 "CRM data quality specialist|crm_quality|Review missing CRM data",
 "Sales compliance specialist|pending|Review consent and payment safeguards")),
 ("Creative Intelligence", (
 "Creative director|articles|Prioritise original educational content",
 "Copywriter|articles|Prepare reviewable campaign copy",
 "Visual designer|media_results|Review visual asset performance",
 "Video producer|media_results|Prepare video production brief",
 "Brand identity specialist|availability_gap|Review consistent public brand presence",
 "UX writer|pending|Review clarity of checkout instructions",
 "Editorial reviewer|articles|Review claims and usefulness",
 "Localization editor|languages|Review language accuracy",
 "Accessibility designer|accessibility_score|Collect accessibility audit evidence",
 "Creative experiment analyst|media_results|Review measured creative variants")),
 ("Research Intelligence", (
 "Research director|history|Maintain evidence inventory",
 "Competitor analyst|competitor_data|Collect sourced competitor evidence",
 "Market analyst|market_data|Collect current market evidence",
 "Trend analyst|history|Review comparable time-series observations",
 "Industry specialist|assessments|Prioritise industry-specific questions",
 "Customer research analyst|sales_feedback|Collect permissioned feedback",
 "Evidence verification specialist|availability_gap|Check provenance of operational signals",
 "Product intelligence analyst|active|Review product adoption signals",
 "Regional intelligence analyst|regional_results|Review international evidence gaps",
 "Research quality reviewer|history|Distinguish facts from hypotheses")),
 ("Customer Intelligence", (
 "Customer success director|delivery_gap|Review onboarding coverage",
 "Onboarding specialist|delivery_gap|Review verified paid access delivery",
 "Support triage specialist|support_results|Review authorised support queue",
 "Knowledge base editor|articles|Prepare accurate help content",
 "Retention strategist|active|Review paid cohort evidence",
 "Churn analyst|history|Collect longitudinal retention observations",
 "Customer satisfaction analyst|sales_feedback|Collect consented satisfaction data",
 "Renewal specialist|active|Review paid-period service continuity",
 "Customer education specialist|articles|Prepare useful onboarding resources",
 "Escalation specialist|delivery_gap|Flag unresolved delivery exceptions")),
 ("Financial Intelligence", (
 "Revenue analyst|mrr|Calculate active-account revenue estimate",
 "Cost analyst|actual_cost|Collect actual infrastructure and provider costs",
 "Margin analyst|actual_cost|Calculate contribution only with verified costs",
 "Cash-flow analyst|receipts|Review gross receipts and required cash evidence",
 "Budget controller|actual_cost|Review budget limits before commitments",
 "Billing reconciliation specialist|receipts|Compare verified receipt evidence",
 "Revenue forecast specialist|history|Require historical cohort and revenue evidence",
 "Financial risk analyst|pending|Review unresolved payment risks")),
 ("Operations Intelligence", (
 "Operations director|delivery_gap|Set service delivery priorities",
 "Workflow architect|delivery_gap|Review repeatable onboarding workflow",
 "Task scheduler|queued|Review queued mission workload",
 "Capacity planner|queued|Review bounded worker capacity",
 "Process improvement analyst|history|Compare comparable operational observations",
 "Service quality analyst|delivery_gap|Review delivery completeness",
 "Knowledge curator|articles|Organise approved resources",
 "Automation analyst|queued|Review authorised recurring missions",
 "Integration coordinator|integrations|Review connected tool permissions",
 "Project coordinator|priority|Sequence measurable priorities",
 "Incident coordinator|availability_gap|Flag service availability incidents",
 "Continuity specialist|availability_gap|Review recovery and escalation procedures")),
 ("Engineering Intelligence", (
 "Engineering director|availability_gap|Prioritise service stability",
 "Infrastructure analyst|availability_gap|Review verified HTTP and TLS results",
 "Reliability specialist|availability_gap|Flag recurring failures for investigation",
 "QA engineer|test_results|Require current test evidence before release",
 "API integration engineer|integrations|Review API permissions and failure handling",
 "Model routing specialist|provider_count|Review approved model availability and quota",
 "Performance engineer|latency|Review observed endpoint latency",
 "Release engineer|test_results|Prepare reviewed release and rollback checklist")),
 ("Governance Intelligence", (
 "Governance director|priority|Enforce allowed autonomy levels",
 "Privacy specialist|integrations|Review data access and consent",
 "Security specialist|availability_gap|Flag security-sensitive incidents",
 "Compliance specialist|integrations|Require applicable rules and permissions",
 "AI quality specialist|test_results|Review outputs against test evidence",
 "Audit specialist|history|Review persistent evidence and decision provenance",
 "Human oversight specialist|priority|Escalate spending and irreversible actions"))
)
LEVELS = (
 (1,"Observe","Automatic read-only evidence collection"),
 (2,"Analyse","Automatic local calculations and recommendations"),
 (3,"Coordinate","Automatic reviewable assignments and internal records"),
 (4,"Execute","Existing explicitly authorised workflows only"),
 (5,"Optimise","Bounded evidence-based recommendations and existing recovery"),
 (6,"Approve","Owner-controlled spending, releases, new permissions and sensitive actions")
)
def catalog():
    return [{"id":f"d{d+1:02d}-r{i+1:02d}","department":department,"name":parts[0],"signal":parts[1],"action":parts[2],"level":3}
            for d,(department,roles) in enumerate(GROUPS)
            for i,role in enumerate(roles) for parts in [role.split("|")]]
def departments():
    return [{"name":name,"count":len(roles),"roles":[r for r in catalog() if r["department"]==name]} for name,roles in GROUPS]
def enabled():
    return os.getenv("OMNI3_ENABLED","true")=="true"
def utcnow():return datetime.now(timezone.utc)
def self_check():
    roles=catalog()
    expected=(8,15,12,10,10,10,8,12,8,7)
    assert tuple(len(group[1]) for group in GROUPS)==expected
    assert len(roles)==len({r["id"] for r in roles})==100
    assert len({r["name"] for r in roles})==100
    assert len(assignments({"active":0}))==100
    assert decide({"availability_gap":1})=="Investigate confirmed public access failures"
    assert decide({"delivery_gap":1})=="Review paid customer access delivery"
    assert decide({"pending":1})=="Review unresolved checkout evidence"
    assert sum(r["status"]=="evidence_available" for r in assignments({}))==0
    return {"roles":100,"departments":10,"executives":8,"policy_checks":"passed"}
def decide(e):
    if e.get("availability_gap",0)>0:return "Investigate confirmed public access failures"
    if e.get("delivery_gap",0)>0:return "Review paid customer access delivery"
    if e.get("pending",0)>0:return "Review unresolved checkout evidence"
    if not e.get("active"):return "Improve acquisition through useful assessment-led content"
    return "Review retention and verified unit economics"
def assignments(e):
    out=[]
    for r in catalog():
        value=e.get(r["signal"])
        out.append({"id":r["id"],"name":r["name"],"department":r["department"],"signal":r["signal"],"value":value,
                    "status":"evidence_available" if value is not None else "evidence_required",
                    "action":r["action"]})
    return out
def previous(c):
    row=c.execute("SELECT body FROM growth_director_drafts WHERE channel='os_omni3' ORDER BY run_day DESC LIMIT 1").fetchone()
    if not row:return None
    try:return json.loads(row[0])
    except (ValueError,TypeError):return None
def cycle(db,visibility):
    if not enabled() or not autonomy.enabled() or not growth_director.enabled():return {"status":"disabled"}
    now=utcnow();day=now.date().isoformat();hour=now.strftime("%Y-%m-%dT%H")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            if autonomy.emergency_stopped(c):
                c.execute("COMMIT");return {"status":"emergency_stop"}
            if not c.execute("SELECT 1 FROM growth_director_cycles WHERE run_day=?",(day,)).fetchone():
                c.execute("COMMIT");return {"status":"awaiting_growth_cycle"}
            old=previous(c)
            if old and old.get("hour")==hour:
                c.execute("COMMIT");return {"status":"already_recorded"}
            m=commercial_growth.snapshot(c,include_referrals=False)
            f=growth_director.facts(c)
            checks=visibility.get("checks",[])
            valid=[x["ms"] for x in checks if x.get("ok") and isinstance(x.get("ms"),(int,float))]
            # A failed observation is an investigation signal, not proof of global downtime.
            e={"active":m["verified_active_accounts"],"mrr":m["estimated_mrr_usd"],"receipts":m["gross_receipts_usd"],
               "pending":m["account_status"].get("pending",0),"delivery_gap":max(0,m["verified_active_accounts"]-m["paid_portal_tokens_issued"]),
               "assessments":f["recorded_audit_requests"],"articles":m["published_articles"],
               "acquisition_gap":int(m["verified_active_accounts"]==0),
               "queued":int(c.execute("SELECT COUNT(*) FROM workforce_missions WHERE state='queued'").fetchone()[0]),
               "availability_gap":sum(not x.get("ok") for x in checks) if checks else None,
               "sitemap":visibility.get("sitemap_urls") if visibility.get("checked_at") else None,
               "latency":round(sum(valid)/len(valid)) if valid else None}
            priority=decide({k:v for k,v in e.items() if v is not None});e["priority"]=priority
            prior=old.get("evidence",{}) if old else {}
            delta={k:v-prior[k] for k,v in e.items() if type(v) in (int,float) and type(prior.get(k)) in (int,float)}
            e["history"]=int(old.get("observations",0))+1 if old else 1
            e["provider_count"]=len({x["provider"] for x in model_router.catalog() if x["available"]})
            e["languages"]=len(nextgen.COPY) if nextgen.enabled() else 0
            e["integrations"]=len(social.configured_profiles())
            tasks=assignments(e)
            report={"version":3,"hour":hour,"observed_at":now.isoformat(),"evidence":e,"delta":delta,"priority":priority,
                    "observations":e["history"],"assignments":tasks,"external_actions":0,"new_paid_model_calls":0,
                    "decision_mode":"local policy evaluation; no predictive or causal claims"}
            body=json.dumps(report,ensure_ascii=False)
            existing=c.execute("SELECT 1 FROM growth_director_drafts WHERE id=?",(day+":os_omni3",)).fetchone()
            if existing:c.execute("UPDATE growth_director_drafts SET body=? WHERE id=?",(body,day+":os_omni3"))
            else:c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",
                (day+":os_omni3",day,"os_omni3","OMNI 3.0 private executive review",body,"awaiting_review"))
            c.execute("COMMIT")
            return {"status":"recorded","roles":len(tasks),"evidence_available":sum(x["status"]=="evidence_available" for x in tasks),"external_actions":0}
        except Exception:
            c.execute("ROLLBACK");raise
async def loop(db,visibility_snapshot):
    try:
        print("VAYRAI_OMNI3_SELF_CHECK "+json.dumps(self_check(),sort_keys=True),flush=True)
    except Exception as exc:
        print("VAYRAI_OMNI3_SELF_CHECK failed="+type(exc).__name__,flush=True)
        return
    await asyncio.sleep(30)
    while True:
        try:
            result=await asyncio.to_thread(cycle,db,visibility_snapshot())
            print("VAYRAI_OMNI3 "+json.dumps(result,sort_keys=True),flush=True)
        except Exception as exc:
            print("VAYRAI_OMNI3 error="+type(exc).__name__,flush=True)
        await asyncio.sleep(3600)
def public_status(c):
    r=previous(c)
    return {"observed_at":r.get("observed_at") if r else None,"roles":len(catalog()),
            "evaluated":len(r.get("assignments",[])) if r else 0,
            "evidence_available":sum(a["status"]=="evidence_available" for a in r.get("assignments",[])) if r else 0}
def tenant_status(c,tenant_id):
    scope=workforce.scope_for(tenant_id)
    if not workforce.eligible(c,scope):raise ValueError("Paid workforce access required")
    missions=workforce.listing(c,scope)
    evidence={"queued":sum(m["mission"]["state"]=="queued" for m in missions)}
    if growth_scorecard.ready():
        score=growth_scorecard.snapshot(c,scope)
        activity=growth_scorecard.activity(c,tenant_id)
        evidence.update({"history":len(score["records"]),"assessments":None,
                         "articles":int(activity["content_records"]),"priority":"Prioritise "+score["next_objective"]})
    selected=assignments(evidence)
    return {"mission_count":len(missions),"missions":[{"id":m["id"],"state":m["mission"]["state"],"updated_at":m["updated_at"]} for m in missions],
            "priority":evidence.get("priority","Record a private growth baseline to personalise priorities"),
            "assignments":[{"name":a["name"],"department":a["department"],"action":a["action"]} for a in selected if a["status"]=="evidence_available"],
            "evidence_available":sum(a["status"]=="evidence_available" for a in selected)}
