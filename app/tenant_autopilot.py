"""Subscription-wide autonomous delivery with tenant-local state and explicit publication consent."""
import asyncio, hashlib, os, json
from datetime import datetime, timezone, timedelta
from . import workforce, content_studio, business_ops, omni2, commercial_growth, growth_scorecard, model_router

SAST=timezone(timedelta(hours=2))
TOPICS=("What to consider before choosing a solution","Questions to ask before getting started","How to prepare for a productive consultation","Planning your next step","Making an informed business decision","What to clarify before requesting a quote","A practical enquiry checklist")
def enabled():
    return os.getenv("TENANT_AUTOPILOT_ENABLED")=="true" and os.getenv("APP_ENV")=="production" and os.getenv("VAYRAI_DATABASE_BACKEND")=="postgres_commercial"
def key(t,kind):return "tenant:auto:"+t+":"+kind
def value(c,t,kind,default=0):
    r=c.execute("SELECT count FROM counters WHERE key=?",(key(t,kind),)).fetchone()
    return int(r[0]) if r else default
def set_value(c,t,kind,v):
    c.execute("INSERT INTO counters(key,count) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET count=excluded.count",(key(t,kind),int(v)))
def eligible(c,t):
    return enabled() and workforce.eligible(c,workforce.scope_for(t))
def settings(c,t):
    return {"enabled":bool(value(c,t,"enabled",1)), "reports":bool(value(c,t,"reports",1)), "publish":bool(value(c,t,"publish")), "ack":bool(value(c,t,"ack")), "models":bool(value(c,t,"models")), "industry":tuple(workforce.INDUSTRIES)[min(max(value(c,t,"industry",3),0),len(workforce.INDUSTRIES)-1)]}
def onboarding_preferences(c,t):
    def choice(kind,options):
        keys=tuple(options)
        idx=value(c,t,kind)
        return keys[idx] if 0<=idx<len(keys) else keys[0]
    return {"onboarded":bool(value(c,t,"onboarded")), "objective":choice("objective",workforce.OBJECTIVES), "channel":choice("channel",workforce.CHANNELS)}

def configure(c,t,run,reports,publish,ack,models,industry,objective=None,channel=None):
    if not eligible(c,t) or industry not in workforce.INDUSTRIES:raise ValueError("Autopilot unavailable")
    if (objective is None)!=(channel is None) or (objective is not None and (objective not in workforce.OBJECTIVES or channel not in workforce.CHANNELS)):raise ValueError("Invalid onboarding preferences")
    if (publish or ack) and not omni2.intake_enabled(c,t):raise ValueError("Activate the verified CRM intake before authorising public campaigns or enquiry acknowledgements")
    c.execute("BEGIN IMMEDIATE")
    try:
        for k,v in (("enabled",run),("reports",reports),("publish",publish),("ack",ack),("models",models),("industry",tuple(workforce.INDUSTRIES).index(industry))):
            set_value(c,t,k,v)
        if objective is not None:
            set_value(c,t,"objective",tuple(workforce.OBJECTIVES).index(objective))
            set_value(c,t,"channel",tuple(workforce.CHANNELS).index(channel))
            set_value(c,t,"onboarded",1)
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK");raise
def gate(c,t):
    return eligible(c,t) and workforce.worker_ready(c) and settings(c,t)["enabled"]
def public_allowed(c,t):
    return gate(c,t) and settings(c,t)["publish"] and omni2.intake_enabled(c,t)
def can_ack(c,t):
    return gate(c,t) and settings(c,t)["ack"] and omni2.intake_enabled(c,t)
def post_id(t,day):return hashlib.sha256(("tenant-auto:"+t+":"+day).encode()).hexdigest()[:32]
def create_daily(c,t,day):
    if not gate(c,t):return False
    ident=post_id(t,day)
    dt=datetime.fromisoformat(day).date()
    topic=TOPICS[dt.toordinal()%len(TOPICS)]
    audience=workforce.INDUSTRIES[settings(c,t)["industry"]]+" customers"
    caption,media=content_studio._copy("linkedin",topic,audience,"educational","")
    # Public copy is a controlled template, never unreviewed model output or private knowledge.
    guidance={"retail":"Compare product specifications, delivery options and return terms. Ask which product is suitable for your needs.",
              "services":"Describe the work you need, the intended outcome, timeline and questions about scope. Ask about the consultation process.",
              "hospitality":"Check dates, party size, accessibility requirements and booking or cancellation terms before making arrangements.",
              "other":"Write down your requirements, confirm the process, costs and timelines directly with the business, and compare available options."}
    caption=("Considering your next step? "+topic+".\n\n"+guidance[settings(c,t)["industry"]]+" Submit an enquiry if you would like to discuss your needs.")
    stamp=datetime.now(timezone.utc).isoformat()
    c.execute("BEGIN IMMEDIATE")
    try:
        if not gate(c,t):c.execute("ROLLBACK");return False
        if c.execute("SELECT 1 FROM studio_posts WHERE id=? AND tenant_id=?",(ident,t)).fetchone():
            c.execute("COMMIT");return False
        state="auto_published" if public_allowed(c,t) else "draft"
        c.execute("INSERT INTO studio_posts(id,tenant_id,platform,topic,audience,tone,caption,media_brief,state,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (ident,t,"website" if state=="auto_published" else "linkedin",topic,audience,"educational",caption,media,state,stamp,stamp))
        c.execute("INSERT INTO studio_audit VALUES(?,?,?,?,?)",(hashlib.sha256((ident+"audit").encode()).hexdigest()[:32],t,ident,"autopilot_"+state,stamp))
        set_value(c,t,"work:"+day,1)
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK");raise
    return True
def public_posts(c,t):
    if not public_allowed(c,t):return []
    return [dict(r) for r in c.execute("SELECT topic,caption,created_at FROM studio_posts WHERE tenant_id=? AND state='auto_published' ORDER BY created_at DESC LIMIT 7",(t,))]
def stats(c,t,day):
    until=(datetime.fromisoformat(day).date()+timedelta(days=1)).isoformat()
    return {"drafts":int(c.execute("SELECT COUNT(*) FROM studio_posts WHERE tenant_id=? AND created_at>=? AND created_at<?",(t,day,until)).fetchone()[0]),
            "published":int(c.execute("SELECT COUNT(*) FROM studio_posts WHERE tenant_id=? AND state='auto_published' AND created_at>=? AND created_at<?",(t,day,until)).fetchone()[0]),
            "enquiries":int(c.execute("SELECT COUNT(*) FROM leads WHERE tenant_id=? AND created_at>=? AND created_at<?",(t,day,until)).fetchone()[0]),
            "missions":int(c.execute("SELECT COUNT(*) FROM workforce_missions WHERE scope=? AND state IN ('queued','awaiting_review','reviewed')",(workforce.scope_for(t),)).fetchone()[0])}
def next_step(s, previous):
    if s["enquiries"]>0:
        return "Assign each enquiry to one person. Record the next agreed action and count how many progress to a booking."
    if previous:
        return "Compare the source of yesterday's enquiries with today's activity. Test the enquiry form before changing your offer."
    if s["published"]:
        return "Open your hosted campaign on a phone. Check the enquiry link and make the next step clear in the first paragraph."
    if s["drafts"]:
        return "Review the draft for accuracy and choose one channel you have authorised. Check that its enquiry link works."
    return "Choose one buyer question and prepare a short answer in Content Studio. Give the reader one clear way to enquire."


def executive_summary(c,t,day):
    """Tenant-local, evidence-only summary; no cross-tenant data or customer identifiers."""
    if not eligible(c,t):raise ValueError("Professional workspace unavailable")
    cfg=settings(c,t)
    prefs=onboarding_preferences(c,t)
    s=stats(c,t,day)
    previous=(datetime.fromisoformat(day).date()-timedelta(days=1)).isoformat()
    prior=stats(c,t,previous)
    scope=workforce.scope_for(t)
    missions={r[0]:int(r[1]) for r in c.execute("SELECT state,COUNT(*) FROM workforce_missions WHERE scope=? GROUP BY state",(scope,))}
    ready_today=int(c.execute("SELECT COUNT(*) FROM workforce_missions WHERE scope=? AND state IN ('awaiting_review','reviewed') AND updated_at>=? AND updated_at<?",(scope,day,(datetime.fromisoformat(day).date()+timedelta(days=1)).isoformat())).fetchone()[0])
    score={"records":[],"rows":[]}
    available=False
    try:
        if growth_scorecard.ready():
            score=growth_scorecard.snapshot(c,scope)
            available=True
    except Exception:pass
    metrics=[r for r in score["rows"] if r["delta"] is not None]
    objective=workforce.OBJECTIVES.get(prefs["objective"],"Confirm your objective") if prefs["onboarded"] else "Complete guided onboarding to confirm your business objective"
    channel=workforce.CHANNELS.get(prefs["channel"],"Not specified") if prefs["onboarded"] else "Not specified"
    next_action=next_step(s,prior["enquiries"])
    if missions.get("awaiting_review",0):next_action="Review your pending specialist mission deliverables before approving implementation. "+next_action
    return {"day":day,"objective":objective,"channel":channel,"activity":s,"prior_enquiries":prior["enquiries"],
            "enquiry_delta":s["enquiries"]-prior["enquiries"],"mission_states":missions,"review_ready_today":ready_today,
            "metrics":metrics,"score_available":available,"baseline_week":score["records"][0]["week"] if score["records"] else None,
            "recent_week":score["records"][-1]["week"] if score["records"] else None,"next_action":next_action,
            "email_state":value(c,t,"report-result:"+day),"email_reserved":bool(value(c,t,"report:"+day)),
            "reports_enabled":cfg["reports"],"autopilot_enabled":cfg["enabled"]}

def executive_email(summary,site):
    s=summary["activity"];m=summary["mission_states"]
    lines=["VAYRAI | DAILY EXECUTIVE GROWTH REPORT",summary["day"]+" UTC snapshot (not a completed trading day).",
        "", "EXECUTIVE PRIORITY",summary["objective"],"Selected channel: "+summary["channel"],
        "", "MARKETING AND CREATIVE","Studio records created: "+str(s["drafts"]),"Hosted campaign posts created: "+str(s["published"]),
        "", "SALES AND CUSTOMER","Recorded enquiries: "+str(s["enquiries"])+" (prior full day: "+str(summary["prior_enquiries"])+")",
        "Enquiries are not sales. No attributed revenue inferred.",
        "", "OPERATIONS AND SPECIALIST WORKFORCE","Queued missions: "+str(m.get("queued",0)),
        "Review-ready missions (current): "+str(m.get("awaiting_review",0)),
        "Reviewed missions (current): "+str(m.get("reviewed",0)),
        "Review-ready or reviewed missions updated today: "+str(summary["review_ready_today"]),
        "", "FINANCIAL AND PERFORMANCE EVIDENCE"]
    if summary["metrics"]:
        lines.append("Comparable subscriber-reported completed-week measures available: "+str(len(summary["metrics"]))+". Review actual values and movements securely in your workspace; no financial amounts are included in email.")
    else:lines.append("Comparable completed-week measures unavailable. Record baseline and recent figures; no results estimated.")
    lines.extend(["","GOVERNANCE AND NEXT ACTION",summary["next_action"],"External publishing, spending and sensitive actions remain permission-bound. Counts reflect recorded platform work, not all 100 roles running or completed external actions.","","Access your private executive summary and growth scorecard: "+site+"/portal/access","Manage or pause daily reporting in Autonomous Growth Director."])
    return "\n".join(lines)+"\n"

async def work(db,t,day):
    with db() as c:
        created=create_daily(c,t,day)
        if not created:return
        cfg=settings(c,t)
        if business_ops.eligible(c,t):business_ops.sync(c,t)
        scope=workforce.scope_for(t)
        week=growth_scorecard.week_start().isoformat()
        reserve=gate(c,t) and commercial_growth.reserve_once(c,key(t,"mission:"+week))
    if reserve:
        try:
            with db() as c:
                if gate(c,t):
                    objective=growth_scorecard.snapshot(c,scope)["next_objective"] if growth_scorecard.ready() else "growth"
                    prefs=onboarding_preferences(c,t)
                    if prefs["onboarded"]:
                        from . import enterprise_evidence
                        objective=enterprise_evidence.optimise(c,t)["objective"]
                    workforce.create(c,scope,cfg["industry"],objective,prefs["channel"] if prefs["onboarded"] else "website",cfg["models"],include_context=True)
        except (ValueError,RuntimeError):print("VAYRAI_TENANT_AUTOPILOT mission_unavailable",flush=True)
    if cfg["models"]:
        try:
            result=await model_router.run(db,"creative",{"industry":cfg["industry"],"objective":"campaign","channel":"linkedin"},consent=True)
            # Store model output as a separate private draft asset, not on the public page.
            with db() as c:
                if gate(c,t):
                    c.execute("INSERT INTO studio_campaigns(post_id,tenant_id,assets,created_at) VALUES(?,?,?,?) ON CONFLICT(post_id) DO NOTHING",
                              (post_id(t,day),t,json.dumps(result["result"],ensure_ascii=False),datetime.now(timezone.utc).isoformat()))
        except (ValueError,RuntimeError):pass
async def report(db,t,send_mail,site,day):
    with db() as c:
        if not gate(c,t) or not settings(c,t)["reports"]:return False
        row=c.execute("SELECT email,public_id FROM tenants WHERE id=?",(t,)).fetchone()
        summary=executive_summary(c,t,day)
        public=public_allowed(c,t)
        if not commercial_growth.reserve_once(c,key(t,"report:"+day)):return False
        dest=row["email"]
        public_id=row["public_id"]
    body=executive_email(summary,site)
    if public:body+="Your public campaign page: "+site+"/campaign/"+str(public_id)+"\n"
    try:
        from . import tenant_social
        if tenant_social.enabled():
            social=tenant_social.totals(t,day)
            body+="\nSOCIAL DISTRIBUTION\nProvider-confirmed posts today: "+str(social["published"])+"\nUncertain or pending review: "+str(social["review"])+"\nPosts with measured engagement (latest available, up to 30): "+str(social["observed_posts"])+"\n"
            if social["observed_posts"]:
                for k in ("reactions","comments","shares"):
                    body+=k.title()+": "+(str(social[k]) if social.get(k) is not None else "unavailable")+"\n"
            else:
                body+="No engagement measurements available yet.\n"
            if social["review"]:
                body+="Check pending items on the network before retrying to avoid a duplicate post.\n"
            body+="These are partial observed engagement counts, not reach, sales or attributed conversions. Unavailable metrics are not zero.\n"
        else:
            body+="\nNo connected social reporting available. Check native analytics for posts made directly.\n"
    except Exception:
        body+="\nSocial reporting currently unavailable. No results inferred.\n"
    accepted=await asyncio.to_thread(send_mail,dest,"Your VAYRAI daily business report — "+day,body)
    with db() as c: set_value(c,t,"report-result:"+day,1 if accepted else -1)
    return bool(accepted)
async def acknowledge(db,t,lead,send_mail):
    with db() as c:
        if not can_ack(c,t) or not value(c,t,"ack-consent:"+lead):return False
        row=c.execute("SELECT l.email,q.state FROM leads l JOIN ops_lead_queue q ON q.tenant=l.tenant_id AND q.lead_id=l.id WHERE l.id=? AND l.tenant_id=?",(lead,t)).fetchone()
        if not row or row["state"]=="opted_out":return False
        if not commercial_growth.reserve_once(c,key(t,"ack-sent:"+lead)):return False
        dest=row["email"]
    # Only a requested one-time transactional acknowledgement, no promotions or lead content.
    accepted=await asyncio.to_thread(send_mail,dest,"Acknowledgement of your business enquiry","Thank you. Your enquiry submitted through VAYRAI has been received by the business you contacted. This is an automated receipt, not a quote, appointment confirmation or marketing message. No further automated promotional messages will be sent on the basis of this acknowledgement.")
    with db() as c:set_value(c,t,"ack-result:"+lead,1 if accepted else -1)
    return bool(accepted)
async def loop(db,send_mail,smtp_configured,site):
    print("VAYRAI_TENANT_AUTOPILOT ready",flush=True)
    await asyncio.sleep(60)
    while enabled():
        try:
            now=datetime.now(timezone.utc);day=now.date().isoformat()
            with db() as c:
                rows=c.execute("SELECT id FROM tenants WHERE status IN ('active','cancelled','complimentary') AND paused=0 AND plan='professional' AND (status='complimentary' OR (paid_until>? AND EXISTS(SELECT 1 FROM payment_receipts p WHERE p.tenant_id=tenants.id))) AND NOT EXISTS(SELECT 1 FROM counters WHERE key='tenant:auto:'||tenants.id||':work:'||?) AND NOT EXISTS(SELECT 1 FROM counters WHERE key='tenant:auto:'||tenants.id||':enabled' AND count=0) ORDER BY id LIMIT 30",(now.isoformat(),day)).fetchall()
            for r in rows:
                try:await work(db,r[0],day)
                except Exception as exc:print("VAYRAI_TENANT_AUTOPILOT work_error="+type(exc).__name__,flush=True)
            try:
                from . import enterprise_evidence
                await enterprise_evidence.scheduled_tick(db)
            except Exception as exc:print("VAYRAI_TENANT_AUDIT error="+type(exc).__name__,flush=True)
            if smtp_configured():
                with db() as c:
                    ack_rows=c.execute("SELECT l.tenant_id,l.id FROM leads l WHERE EXISTS(SELECT 1 FROM counters WHERE key='tenant:auto:'||l.tenant_id||':ack-consent:'||l.id AND count=1) AND NOT EXISTS(SELECT 1 FROM counters WHERE key='tenant:auto:'||l.tenant_id||':ack-sent:'||l.id) AND created_at>=? ORDER BY created_at LIMIT 30",((now-timedelta(days=1)).isoformat(),)).fetchall()
                for r in ack_rows:
                    try:
                        with db() as c:
                            if can_ack(c,r[0]) and business_ops.eligible(c,r[0]):business_ops.sync(c,r[0])
                        await acknowledge(db,r[0],r[1],send_mail)
                    except Exception as exc:print("VAYRAI_TENANT_AUTOPILOT ack_error="+type(exc).__name__,flush=True)
                if now.astimezone(SAST).hour>=18:
                    with db() as c:
                        recipients=c.execute("SELECT id FROM tenants WHERE status IN ('active','cancelled','complimentary') AND paused=0 AND plan='professional' AND (status='complimentary' OR (paid_until>? AND EXISTS(SELECT 1 FROM payment_receipts p WHERE p.tenant_id=tenants.id))) AND NOT EXISTS(SELECT 1 FROM counters WHERE key='tenant:auto:'||tenants.id||':report:'||?) AND NOT EXISTS(SELECT 1 FROM counters WHERE key='tenant:auto:'||tenants.id||':reports' AND count=0) AND NOT EXISTS(SELECT 1 FROM counters WHERE key='tenant:auto:'||tenants.id||':enabled' AND count=0) ORDER BY id LIMIT 30",(now.isoformat(),day)).fetchall()
                    for r in recipients:
                        try:await report(db,r[0],send_mail,site,day)
                        except Exception as exc:print("VAYRAI_TENANT_AUTOPILOT report_error="+type(exc).__name__,flush=True)
        except Exception as exc:print("VAYRAI_TENANT_AUTOPILOT error="+type(exc).__name__,flush=True)
        await asyncio.sleep(300)
