"""Private, scheduled owner operations digest. No customer-level records or credentials."""
import asyncio
import json
import os
from datetime import datetime, timezone, timedelta
from . import commercial_growth, omni4, omni3_execution, omni3_models, growth_director, workforce, jsk_pilot, owner_console

SAST = timezone(timedelta(hours=2))
def enabled():
    return os.getenv("DAILY_OWNER_REPORT_ENABLED") == "true" and bool(owner_console.owner_email())

def due(now):
    local = now.astimezone(SAST)
    return local.hour >= 18

def adoption(c):
    from . import customer_success
    if not customer_success.enabled():
        return ["Assessment measurement disabled. No conversion rate available."]
    facts=customer_success.snapshot(c)
    completed=facts["assessment_completed_30d"]
    viewed=facts["assessment_checkout_views_30d"]
    paid=facts["active_verified_paid_accounts"]
    started=facts["explicit_first_step_completed"]
    if completed:
        funnel=f"{viewed} of {completed} consenting browsers viewed the plan after completing an assessment ({100*viewed/completed:.1f}%)."
    else:
        funnel="No consented assessment completions recorded. Traffic and conversion are unknown."
    return ["Assessment activity over 30 days. "+funnel,
            f"Across all sources, {paid} active accounts have payment receipts. {started} confirmed a first step.",
            "A plan view does not establish a purchase. Paid accounts are not attributed to an assessment."]

def render(db, now):
    day = now.astimezone(timezone.utc).date().isoformat()
    lines = ["VAYRAI | AUTOMATED EXECUTIVE OPERATIONS REPORT",
             "Snapshot: " + now.astimezone(SAST).strftime("%Y-%m-%d %H:%M SAST"),
             "Reporting day: " + day + " UTC; this is a snapshot, not a finalised financial statement.", ""]
    def section(title, fn):
        lines.append(title)
        try:
            lines.extend(fn())
        except Exception as exc:
            lines.append("Unavailable (" + type(exc).__name__ + "); no outcome inferred.")
        lines.append("")
    with db() as c:
        def work():
            jobs = omni3_execution.summary(c)
            models = omni3_models.summary(c)
            rows = c.execute("SELECT channel,headline,state FROM growth_director_drafts WHERE run_day=? AND channel NOT LIKE 'os_agent3_%' AND channel NOT LIKE 'os_model3_%' ORDER BY channel", (day,)).fetchall()
            states = {str(r[0]):int(r[1]) for r in c.execute("SELECT state,COUNT(*) FROM workforce_missions WHERE scope='brand' GROUP BY state")}
            out = ["Internal agent jobs today: " + str(jobs["jobs"]),
                   "Recorded work artifacts today: " + str(jobs["artifacts"]),
                   "Job states: " + json.dumps(jobs["states"],sort_keys=True),
                   "Model-powered roles (latest round " + str(models["round_started"]) + "): " + str(models["model_powered_roles"]) + " of " + str(models["jobs"]),
                   "Model attempts / verified read passes (latest round): " + str(models["attempts"]) + " / " + str(models["external_read_passes"]),
                   "Brand workforce mission states (all time): " + json.dumps(states,sort_keys=True),
                   "Drafts and internal records today: " + str(len(rows))]
            out.extend("- " + str(r[1])[:160] + " [" + str(r[2]) + "]" for r in rows[:24])
            return out
        section("1. WORK COMPLETED AND IN PROGRESS", work)
        def growth():
            snap = commercial_growth.snapshot(c, include_referrals=False)
            latest = omni4.read_draft(c,omni4.CHANNEL)
            data = (latest or {}).get("data",{})
            out = ["Verified active paid accounts: " + str(snap["verified_active_accounts"]),
                   "Recorded gross receipts (all time, USD): " + str(snap["gross_receipts_usd"]),
                   "Estimated monthly recurring revenue (USD): " + str(snap["estimated_mrr_usd"]),
                   "Recorded payment receipts (all time): " + str(snap["receipt_count"]),
                   "Website articles currently available: " + str(snap["published_articles"]),
                   "Prior snapshot date: " + str(data.get("prior_day")),
                   "Comparable KPI changes: " + json.dumps(data.get("delta",{}),sort_keys=True),
                   "None means unmeasured; receipts are not net profit."]
            return out
        section("2. COMMERCIAL RESULTS AND PROGRESSION",growth)
        section("ASSESSMENT AND ACTIVATION",lambda:adoption(c))
        from . import distribution_report
        section("ORGANIC DISTRIBUTION AND MEASUREMENT",
                lambda:distribution_report.describe(distribution_report.snapshot(c,now.astimezone(timezone.utc))))
        def next_actions():
            latest = omni4.read_draft(c,omni4.CHANNEL)
            data = (latest or {}).get("data",{})
            out = ["Latest recorded cycle: " + str((latest or {}).get("day")),
                   "Creative files verified: " + json.dumps(data.get("creative",{}).get("assets",{}),sort_keys=True),
                   "Market observations retrieved: " + str(data.get("market",{}).get("retrieved")),
                   "Policy checks: " + str(data.get("evolution",{}).get("policy_self_checks")),
                   "Autonomous execution gate: " + str(omni4.gate(c)),
                   "Workforce ready: " + str(workforce.worker_ready(c)),
                   "Brand scheduling enabled: " + str(os.getenv("WORKFORCE_BRAND_AUTOSCHEDULE")=="true"),
                   "Owned-site publishing enabled: " + str(growth_director.site_publishing_enabled())]
            for item in data.get("acquisition",{}).get("opportunities",[])[:5]:
                out.append("- " + str(item.get("action")) + " | measure: " + str(item.get("kpi")))
            if not data:out.append("No OMNI4 evidence available yet.")
            return out
        section("3. NEXT ACTIONS, CREATIVE OUTPUT AND BLOCKERS",next_actions)
    def pilot():
        p=jsk_pilot.status()
        cycle=p.get("latest_cycle") or {}
        out=["Pilot status: "+str(p.get("status")), "Stored mission packages: "+str(p.get("mission_count")),
             "Latest observation: "+str(cycle.get("observed_at")),
             "Priority: "+str(cycle.get("priority")),
             "Unmeasured metrics: "+", ".join(cycle.get("missing_metrics",[]))]
        for item in cycle.get("website",[]):
            out.append("- "+str(item.get("path"))+" HTTP "+str(item.get("http","unavailable"))+" | passed="+str(item.get("ok")))
        for item in p.get("missions",[])[:4]:
            out.append("- "+str(item.get("title"))+" | "+str(item.get("execution")))
            if item.get("day")==day:
                model=item.get("model_output") or {}
                if model:
                    out.append("  Today's deliverable: "+str(model.get("summary",""))[:2000])
                    out.append("  Next implementation steps: "+str(model.get("specialist_tasks",""))[:1200])
                    out.append("  Evidence gaps: "+str(model.get("evidence_gaps",""))[:900])
                else:
                    out.extend("  - "+str(x)[:300] for x in item.get("actions",[]))

        out.append("JSK pilot results are internal drafts and public-site observations, not sales or clinical outcomes.")
        return out
    section("4. JSK HEALTHCARE ENTERPRISE PILOT",pilot)
    def reporting_status():
        from . import reporting_oauth, pilot_access, ga4_public
        # Owner operations digest gets status only, never private report figures.
        with db() as c:
            if not pilot_access.eligible(c,pilot_access.ID):return ["Private reporting pilot unavailable."]
        reports=reporting_oauth.listing(pilot_access.ID)
        out=["Public GA4 tag configured: "+str(bool(ga4_public.measurement_id())), "Current private reporting evidence (24-hour window):"]
        for kind in ("gsc","ga4"):
            r=next((x for x in reports if x.get("source")==kind),None)
            out.append(kind.upper()+": "+(str(r.get("observation","metrics"))+"; report week "+r["week"] if r else "No current evidence; manual authorisation required"))
        out.append("No continuous Google sync; no report figures or tokens included in owner email.")
        return out
    section("5. GOOGLE REPORTING AND CONSENT STATUS",reporting_status)
    lines.extend(["6. GOVERNANCE AND DELIVERY",
                  "Autonomous research, internal drafting and existing approved workflows run without daily owner prompts.",
                  "External social publishing, new spending, sensitive data use and irreversible actions remain permission-bound.",
                  "Reports contain aggregate metrics; no patient data, passwords or private customer records.",
                  "Dashboard: https://vayrai.com", ""])
    return "\n".join(lines)

async def deliver(db, send_mail, initial=False):
    now=datetime.now(timezone.utc)
    local_day=now.astimezone(SAST).date().isoformat()
    key="owner:operations-report:initial:v1" if initial else "owner:operations-report:daily:"+local_day
    if not enabled():return "disabled"
    body=await asyncio.to_thread(render,db,now)
    with db() as c:
        if not commercial_growth.reserve_once(c,key):return "already_reserved"
    subject=("VAYRAI initial operations report" if initial else "VAYRAI daily executive report")+" — "+local_day
    accepted=await asyncio.to_thread(send_mail,owner_console.owner_email(),subject,body)
    # Never automatically repeat an ambiguous SMTP transmission.
    with db() as c:
        commercial_growth.reserve_once(c,key+(":accepted" if accepted else ":unconfirmed"))
    return "smtp_accepted" if accepted else "delivery_unconfirmed"

def self_check():
    assert not due(datetime(2026,12,13,15,59,tzinfo=timezone.utc))
    assert due(datetime(2026,12,13,16,0,tzinfo=timezone.utc))
    assert due(datetime(2026,12,13,21,59,tzinfo=timezone.utc))
    assert not due(datetime(2026,12,13,22,0,tzinfo=timezone.utc))

async def loop(db,send_mail,smtp_configured):
    self_check()
    print("VAYRAI_OWNER_REPORT ready schedule=18:00_SAST",flush=True)
    await asyncio.sleep(45)
    initial=True
    while enabled():
        try:
            if smtp_configured():
                if initial:
                    print("VAYRAI_OWNER_REPORT initial="+await deliver(db,send_mail,True),flush=True)
                    initial=False
                if due(datetime.now(timezone.utc)):
                    result=await deliver(db,send_mail)
                    if result!="already_reserved":print("VAYRAI_OWNER_REPORT daily="+result,flush=True)
            else:print("VAYRAI_OWNER_REPORT smtp_not_configured",flush=True)
        except Exception as exc:print("VAYRAI_OWNER_REPORT error="+type(exc).__name__,flush=True)
        await asyncio.sleep(300)
