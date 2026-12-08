"""VAYRAI agent operating system: bounded, durable, auditable and consent-first.

No agent can spend money, edit prices, provision paid service, call third-party
marketing APIs, run shell commands, or autonomously alter source code.

The application stores work as idempotent jobs. External side effects are OFF
by default. This is a single-worker SQLite foundation, not a distributed queue.
"""
import json
import os
import re
import secrets
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse
from . import intelligence, growth, nurture, agents

SCHEMA = """
CREATE TABLE IF NOT EXISTS ops_state (
 name TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS agent_jobs (
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, dedup_key TEXT NOT NULL UNIQUE,
 payload_json TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'queued',
 attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL DEFAULT 4,
 run_after TEXT NOT NULL, locked_until TEXT, created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL, last_error TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS idx_agent_jobs_ready ON agent_jobs(state,run_after,kind);
CREATE TABLE IF NOT EXISTS lead_notifications (
 lead_id TEXT PRIMARY KEY, delivery_state TEXT NOT NULL DEFAULT 'pending',
 attempted_at TEXT, sent_at TEXT,
 FOREIGN KEY(lead_id) REFERENCES leads(id));
CREATE TABLE IF NOT EXISTS audit_context (
 audit_id TEXT PRIMARY KEY, industry TEXT NOT NULL DEFAULT 'general',
 goal TEXT NOT NULL DEFAULT 'lead_capture', ai_optin INTEGER NOT NULL DEFAULT 0,
 FOREIGN KEY(audit_id) REFERENCES audit_requests(id));
CREATE TABLE IF NOT EXISTS audit_reports (
 audit_id TEXT PRIMARY KEY, report_text TEXT NOT NULL, created_at TEXT NOT NULL,
 delivery_state TEXT NOT NULL DEFAULT 'pending', sent_at TEXT,
 FOREIGN KEY(audit_id) REFERENCES audit_requests(id));
CREATE TABLE IF NOT EXISTS agent_incidents (
 id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, kind TEXT NOT NULL,
 description TEXT NOT NULL, severity TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'open',
 first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, occurrences INTEGER NOT NULL DEFAULT 1);
CREATE UNIQUE INDEX IF NOT EXISTS idx_incident_fingerprint ON agent_incidents(fingerprint,state);
CREATE TABLE IF NOT EXISTS agent_cycle_log (
 id TEXT PRIMARY KEY, started_at TEXT NOT NULL, finished_at TEXT NOT NULL,
 processed INTEGER NOT NULL, blocked INTEGER NOT NULL, summary_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS content_library (
 slug TEXT PRIMARY KEY, title TEXT NOT NULL, summary TEXT NOT NULL,
 body_text TEXT NOT NULL, approved INTEGER NOT NULL DEFAULT 0,
 publish_after TEXT NOT NULL, published_at TEXT);
CREATE TABLE IF NOT EXISTS customer_feedback (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, rating INTEGER NOT NULL,
 note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
 FOREIGN KEY(tenant_id) REFERENCES tenants(id));
"""

# Reviewed, evergreen, general-purpose educational resources. Never assert
# unverifiable client results or use mass-generated industry/location pages.
APPROVED_RESOURCES = [
    ("respond-to-business-enquiries", "How to respond to business enquiries more reliably",
     "A practical checklist for receiving and following up on customer enquiries.",
     "Start with a reliable contact form, a confirmation message and a designated business inbox. Keep a record of when each enquiry arrived and whether a staff member has acknowledged it. Offer booking links only for real available appointments. Stop follow-ups when a customer declines further contact. Compare enquiry-to-appointment rates over time, but do not mistake enquiries for completed sales."),
    ("choose-an-ai-lead-workflow", "Choosing an AI lead workflow without losing control",
     "What to automate first, and what decisions should remain constrained.",
     "Start with structured lead capture and routing rather than a fully autonomous sales representative. Provide the automation with a factual business knowledge base, approved responses and clear exception rules. Never let an agent invent prices, appointment availability, warranties or business results. Measure accurate routing, delivery errors and customer satisfaction before expanding. Give customers the ability to pause automation."),
    ("measure-automation-value", "How to measure whether business automation is helping",
     "Use a small number of honest metrics to decide what is working.",
     "Track qualified enquiries, median acknowledgement time, booked appointments, missed notifications and cancellations. Define what a qualified enquiry means before measuring it. Test only one message change at a time and avoid declaring a winner from very small samples. Separate revenue collected from projected revenue, and include the cost of software and communications when evaluating value."),
    ("responsible-ai-customer-messages", "Responsible AI messaging for small businesses",
     "Practical safeguards for customer-facing automations.",
     "Make automated communications accurate, clear and easy to stop. Use verified business facts, avoid invented testimonials and do not claim to be human. Send promotional messages only through compliant channels with a valid opt-out. Restrict access to customer information, use vendor agreements where appropriate and retain data only as long as needed. A safe system stops when it is uncertain rather than guessing."),
]

ALLOWED_KINDS = {"prepare_audit", "deliver_audit", "deliver_client_lead", "send_optin_confirmation", "send_nurture", "publish_resource", "daily_guardrails", "draft_agent_playbook", "review_agent_playbook"}
SIDE_EFFECT_KINDS = {"deliver_audit", "deliver_client_lead", "send_optin_confirmation", "send_nurture", "publish_resource"}
MAX_JOBS_PER_CYCLE = 20


def utcnow():
    return datetime.now(timezone.utc)


def stamp(t=None):
    return (t or utcnow()).isoformat()


def flag(name, default=False):
    return os.getenv(name, "true" if default else "false").lower() == "true"


def enabled():
    return flag("AUTONOMY_ENABLED") and not flag("AUTONOMY_KILL_SWITCH", True)


def init(conn):
    conn.executescript(SCHEMA)
    nurture.setup(conn)
    agents.initialise(conn)
    conn.execute("INSERT OR IGNORE INTO ops_state(name,value,updated_at) VALUES('emergency_stop','0',?)",(stamp(),))
    for index, (slug, title, summary, body) in enumerate(APPROVED_RESOURCES):
        # Never overwrite text on an existing approved or published record.
        future = stamp(utcnow()+timedelta(days=7*index))
        conn.execute("INSERT OR IGNORE INTO content_library(slug,title,summary,body_text,approved,publish_after) VALUES(?,?,?,?,?,?)",
                     (slug, title, summary, body, 1, future))


def emergency_stopped(conn):
    row=conn.execute("SELECT value FROM ops_state WHERE name='emergency_stop'").fetchone()
    return bool(row and row['value']=='1')


def emergency_stop(conn):
    """One-way emergency DB kill, requires deliberate operator recovery."""
    with conn:
        conn.execute("UPDATE ops_state SET value='1',updated_at=? WHERE name='emergency_stop'",(stamp(),))
        incident(conn,'emergency-stop','operations','Owner-initiated emergency stop. Requires manual review before restart.','critical')


def enqueue(conn, kind, payload, dedup_key, run_after=None):
    if kind not in ALLOWED_KINDS:
        raise ValueError("Unapproved agent job kind")
    if len(dedup_key) > 180:
        raise ValueError("Bad job idempotency key")
    raw = json.dumps(payload, separators=(",", ":"))
    if len(raw) > 4000:
        raise ValueError("Agent task payload too large")
    jid = uuid.uuid4().hex
    t = stamp()
    conn.execute("INSERT OR IGNORE INTO agent_jobs(id,kind,dedup_key,payload_json,run_after,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                 (jid,kind,dedup_key,raw,run_after or t,t,t))
    row=conn.execute("SELECT id FROM agent_jobs WHERE dedup_key=?", (dedup_key,)).fetchone()
    return row["id"]


def incident(conn, fingerprint, kind, description, severity="warning"):
    if severity not in {"info","warning","critical"}:
        raise ValueError("Invalid severity")
    t=stamp()
    conn.execute("""INSERT INTO agent_incidents(id,fingerprint,kind,description,severity,first_seen,last_seen)
                    VALUES(?,?,?,?,?,?,?)
                    ON CONFLICT(fingerprint,state) DO UPDATE SET last_seen=excluded.last_seen,
                    occurrences=occurrences+1,description=excluded.description""",
                 (uuid.uuid4().hex,fingerprint[:120],kind,description[:700],severity,t,t))


def permission(kind, smtp_ready=False):
    if not enabled():
        return False, "Autonomy disabled or global kill switch active"
    if kind == "prepare_audit":
        return True, ""
    if kind in {"draft_agent_playbook", "review_agent_playbook"}:
        return True, ""  # Private draft-only planning; global kill switch still applies
    if kind == "daily_guardrails":
        return True, ""
    if kind == "deliver_audit":
        if not flag('LEGAL_APPROVED') or not flag('PRIVACY_TERMS_APPROVED'):
            return False, "Legal and privacy policy review not confirmed"
        if not flag("AUDIT_EMAIL_ENABLED") or not smtp_ready:
            return False, "Audit email delivery disabled or SMTP unavailable"
        return True, ""
    if kind == "deliver_client_lead":
        if not flag('LEGAL_APPROVED') or not flag('PRIVACY_TERMS_APPROVED'):
            return False, "Legal and privacy policy review not confirmed"
        if not flag("CLIENT_LEAD_DELIVERY_ENABLED") or not smtp_ready:
            return False, "Client lead delivery disabled or SMTP unavailable"
        return True, ""
    if kind in {'send_optin_confirmation','send_nurture'}:
        if not flag('LEGAL_APPROVED') or not flag('PRIVACY_TERMS_APPROVED') or not smtp_ready:
            return False, 'Marketing legal policies or SMTP not ready'
        optout=os.getenv('MARKETING_OPT_OUT_SECRET','')
        if len(optout)<32 or optout.startswith('REPLACE_') or not os.getenv('PUBLIC_BUSINESS_ADDRESS'):
            return False, 'Marketing opt-out or sender physical address missing'
        if not os.getenv('APP_BASE_URL','').startswith('https://'):
            return False, 'Marketing messages require public HTTPS site'
        key='OPTIN_CONFIRMATION_ENABLED' if kind=='send_optin_confirmation' else 'NURTURE_EMAIL_ENABLED'
        return (flag(key), '' if flag(key) else 'Marketing feature disabled')
    if kind == "publish_resource":
        if not flag("CONTENT_AUTOPUBLISH_ENABLED"):
            return False, "Content publishing disabled"
        if not flag("LEGAL_APPROVED") or not flag('PRIVACY_TERMS_APPROVED'):
            return False, "Legal and privacy launch gates not approved"
        return True, ""
    return False, "Unsupported job kind"


def is_web_address(url):
    try:
        u = urlparse(url)
        return u.scheme in ("http","https") and bool(u.hostname) and len(u.hostname) <= 253
    except ValueError:
        return False


def report_from_request(row):
    """Faithful structured audit -- NOT a website scan or a claim of findings."""
    if not is_web_address(row["website"]):
        raise ValueError("Invalid website address in request")
    host = urlparse(row["website"]).hostname.lower()
    business = row["business"]
    # No model or website fetch is needed to issue a factually honest first pass.
    return (
        "VAYRAI | Preliminary Automation Opportunity Review\n"
        f"Business: {business}\nSubmitted website: {host}\nMarket: {row['country_code'] if 'country_code' in row.keys() else 'US'}\n\n"
        "This is a preliminary workflow checklist based only on information you submitted. "
        "We have NOT inspected or tested your website, advertising account or current results.\n\n"
        "1. Lead capture: Check that all enquiry forms route to one controlled inbox or CRM.\n"
        "2. Response speed: Use an accurate acknowledgement and notify the appropriate team.\n"
        "3. Booking: Offer verified appointment availability rather than inventing time slots.\n"
        "4. Follow-up: Define a short, consent-respecting sequence with an opt-out.\n"
        "5. Measurement: Track submissions, qualified enquiries, booked appointments and failures separately.\n"
        "6. Safety: Define permission boundaries, retention periods and a human escalation route.\n\n"
        "Next step: Compare these options with your actual customer journey and choose "
        "one process to automate first. We make no guarantee of leads, rankings or sales.\n"
        + ("\nView VAYRAI service options: " + os.getenv('APP_BASE_URL','').rstrip('/') + "/#pricing\n"
           if os.getenv('APP_BASE_URL','').startswith('https://') else "\nService options are shown on the VAYRAI website at launch.\n")
    )


def store_report(conn, audit_id, ai_reserve=None):
    row=conn.execute("SELECT id,email,website,business,consent,country_code FROM audit_requests WHERE id=?",(audit_id,)).fetchone()
    if not row or row["consent"]!=1:
        raise ValueError("Audit missing or consent not recorded")
    if not conn.execute("SELECT 1 FROM audit_reports WHERE audit_id=?",(audit_id,)).fetchone():
        report = report_from_request(row)
        context=conn.execute("SELECT industry,goal,ai_optin FROM audit_context WHERE audit_id=?",(audit_id,)).fetchone()
        if context:
            report += "\nYour selected priority: " + intelligence.ALLOWED_GOALS.get(context['goal'], "Improve enquiry handling") + ".\n"
            report += "Suggested first step: " + intelligence.design_recommendation(context['goal']) + "\n"
            if context['ai_optin'] and intelligence.permitted() and ai_reserve and ai_reserve('__agency_audit__'):
                from urllib.parse import urlparse
                addition = intelligence.model_enhancement(row['business'],urlparse(row['website']).hostname,context['industry'],context['goal'])
                if addition:
                    report += "\nOptional AI suggestion (not a site inspection): " + addition + "\n"
        conn.execute("INSERT INTO audit_reports(audit_id,report_text,created_at) VALUES(?,?,?)",
                     (audit_id, report,stamp()))
    enqueue(conn,"deliver_audit",{"audit_id":audit_id},f"audit-delivery:{audit_id}")


def report_delivery(conn, audit_id, send_mail):
    # Read data in transaction; reserve a single send attempt before the
    # external call so a restarted worker cannot blindly duplicate an email.
    conn.execute("BEGIN IMMEDIATE")
    item=conn.execute("""SELECT a.email,a.consent,r.report_text,r.delivery_state
                         FROM audit_requests a JOIN audit_reports r ON r.audit_id=a.id
                         WHERE a.id=?""",(audit_id,)).fetchone()
    if not item or not item["consent"]:
        conn.execute("ROLLBACK")
        raise ValueError("No valid consented audit report")
    if item["delivery_state"]=="sent":
        conn.execute("COMMIT")
        return "already_sent"
    if item["delivery_state"]=="sending":
        conn.execute("COMMIT")
        raise RuntimeError("Unknown send result after interruption; manual reconciliation required")
    conn.execute("UPDATE audit_reports SET delivery_state='sending' WHERE audit_id=?",(audit_id,))
    conn.execute("COMMIT")
    ok=send_mail(item["email"],"Your VAYRAI automation opportunity review",item["report_text"])
    if ok:
        conn.execute("UPDATE audit_reports SET delivery_state='sent',sent_at=? WHERE audit_id=?",(stamp(),audit_id))
        return "delivered"
    # SMTP failures are ambiguous, so do not silently resend and risk duplicates.
    conn.execute("UPDATE audit_reports SET delivery_state='unknown' WHERE audit_id=?",(audit_id,))
    raise RuntimeError("Delivery result uncertain; manual reconciliation required")


def deliver_client_lead(conn, lead_id, send_mail):
    """At-most-once attempt; after an ambiguous SMTP result enter review state."""
    conn.execute("BEGIN IMMEDIATE")
    record=conn.execute("""SELECT l.id,l.name,l.email,l.question,l.summary,l.tenant_id,
      t.business,t.notify_email,t.status,t.paid_until,t.paused,
      n.delivery_state FROM leads l JOIN tenants t ON t.id=l.tenant_id
      JOIN lead_notifications n ON n.lead_id=l.id WHERE l.id=?""",(lead_id,)).fetchone()
    if not record:
        conn.execute('ROLLBACK')
        raise ValueError('Lead record missing')
    if record['delivery_state']=='sent':
        conn.execute('COMMIT')
        return 'already_sent'
    if record['delivery_state']!='pending':
        conn.execute('COMMIT')
        raise RuntimeError('Lead email outcome uncertain; reconcile rather than duplicate')
    try:
        eligible=record['status']=='active' and not record['paused'] and record['paid_until'] and datetime.fromisoformat(record['paid_until'])>utcnow()
    except (ValueError,TypeError):
        eligible=False
    if not eligible:
        conn.execute('ROLLBACK')
        raise RuntimeError('Paid service no longer active; notification not sent')
    if not record['notify_email']:
        conn.execute('ROLLBACK')
        raise RuntimeError('Client has not configured a notification address')
    conn.execute("UPDATE lead_notifications SET delivery_state='sending',attempted_at=? WHERE lead_id=?",(stamp(),lead_id))
    conn.execute('COMMIT')
    content=(f"A customer submitted an enquiry to {record['business']}.\n\n"
            f"Name: {record['name']}\nReply-to: {record['email']}\n"
            f"Enquiry: {record['question']}\n\n"
            "Please use only approved business information in any response. "
            "This notification is not evidence of a sale.\n")
    ok=send_mail(record['notify_email'],f"New VAYRAI lead for {record['business']}",content)
    if ok:
        conn.execute("UPDATE lead_notifications SET delivery_state='sent',sent_at=? WHERE lead_id=?",(stamp(),lead_id))
        return 'delivered'
    conn.execute("UPDATE lead_notifications SET delivery_state='unknown' WHERE lead_id=?",(lead_id,))
    raise RuntimeError('Client notification outcome uncertain; do not resend without reconciliation')


def schedule_resources(conn, current=None):
    current = current or utcnow()
    # Limit one resource to a seven-day window. Operator can move preapproved
    # publish_after timestamps forward; agent cannot author or bulk-publish.
    last=conn.execute("SELECT MAX(published_at) p FROM content_library WHERE published_at IS NOT NULL").fetchone()["p"]
    if last and datetime.fromisoformat(last)>current-timedelta(days=7):
        return 0
    approved=conn.execute("SELECT slug FROM content_library WHERE approved=1 AND published_at IS NULL AND publish_after<=? ORDER BY publish_after,slug LIMIT 1",(stamp(current),)).fetchone()
    if not approved:
        return 0
    enqueue(conn,"publish_resource",{"slug":approved["slug"]},f"publish:{approved['slug']}")
    return 1


def publish_resource(conn, slug):
    row=conn.execute("SELECT approved,published_at,publish_after FROM content_library WHERE slug=?",(slug,)).fetchone()
    if not row or not row["approved"]:
        raise ValueError("Unapproved content cannot be published")
    if row["published_at"]:
        return "already_published"
    if row["publish_after"]>stamp():
        raise RuntimeError("Resource not yet scheduled")
    conn.execute("UPDATE content_library SET published_at=? WHERE slug=? AND approved=1 AND published_at IS NULL",(stamp(),slug))
    return "published"


def check_guardrails(conn):
    rows=conn.execute("SELECT kind,state,COUNT(*) n FROM agent_jobs GROUP BY kind,state").fetchall()
    by_state={f"{r['kind']}:{r['state']}":int(r['n']) for r in rows}
    unknown=int(conn.execute("SELECT COUNT(*) FROM audit_reports WHERE delivery_state IN ('unknown','sending')").fetchone()[0])
    unknown+=int(conn.execute("SELECT COUNT(*) FROM lead_notifications WHERE delivery_state IN ('unknown','sending')").fetchone()[0])
    if unknown:
        incident(conn,"audit_delivery_uncertain","delivery","Audit email delivery outcome uncertain. Do not automatically resend.","warning")
    ratings=conn.execute("SELECT AVG(rating) average,COUNT(*) n FROM customer_feedback WHERE created_at>=?",(stamp(utcnow()-timedelta(days=30)),)).fetchone()
    if ratings['n']>=5 and float(ratings['average'])<3.0:
        incident(conn,"low_customer_satisfaction","customer_success","Average verified client satisfaction has dropped below 3/5 with 5+ recent responses.","warning")
    failed=int(conn.execute("SELECT COUNT(*) FROM agent_jobs WHERE state='dead'").fetchone()[0])
    if failed:
        incident(conn,"agent_dead_letter","agent_queue",f"{failed} jobs need investigation", "warning")
    return {"queue":by_state,"uncertain_email_delivery":unknown,"dead_letter_jobs":failed}


def _claim(conn, allowed_kinds):
    if not allowed_kinds:
        return None
    placeholders=','.join('?' for _ in allowed_kinds)
    conn.execute("BEGIN IMMEDIATE")
    # Safety over liveness: stale jobs are NOT blindly retried after potentially
    # irreversible side effects. They enter review state.
    stale=conn.execute("SELECT id FROM agent_jobs WHERE state='running' AND locked_until<?",(stamp(),)).fetchall()
    for row in stale:
        conn.execute("UPDATE agent_jobs SET state='review',last_error='Worker interrupted; outcome unknown',updated_at=? WHERE id=?",(stamp(),row['id']))
        incident(conn,f"stale:{row['id']}","worker","Interrupted job requires reconciliation","warning")
    job=conn.execute(f"SELECT * FROM agent_jobs WHERE state='queued' AND run_after<=? AND kind IN ({placeholders}) ORDER BY created_at LIMIT 1",(stamp(),*allowed_kinds)).fetchone()
    if job:
        conn.execute("UPDATE agent_jobs SET state='running',attempts=attempts+1,locked_until=?,updated_at=? WHERE id=?",
                     (stamp(utcnow()+timedelta(minutes=5)),stamp(),job['id']))
    conn.execute("COMMIT")
    return dict(job) if job else None


def _finish(conn, job, action, error=""):
    if action not in {"done","dead","review","queued"}:
        raise ValueError("Bad job state")
    with conn:
        attempts=job['attempts']+1
        if action=="queued" and attempts>=job['max_attempts']:
            action="dead"
        delay=min(3600,30*2**min(attempts,6)) if action=="queued" else 0
        run_after=stamp(utcnow()+timedelta(seconds=delay))
        conn.execute("UPDATE agent_jobs SET state=?,last_error=?,run_after=?,locked_until=NULL,updated_at=? WHERE id=?",
                     (action,str(error)[:350],run_after,stamp(),job['id']))
        if action in ("dead","review"):
            incident(conn,f"job:{job['id']}",job['kind'],f"Job paused after error: {error}","warning")


def run_cycle(db_factory, send_mail, smtp_ready=False, maximum=10, ai_reserve=None):
    """Run one bounded worker cycle. Invoke only on a trusted private scheduler."""
    start=stamp()
    maximum=max(1,min(int(maximum),MAX_JOBS_PER_CYCLE))
    results=[]
    permitted=[kind for kind in sorted(ALLOWED_KINDS) if permission(kind,smtp_ready)[0]]
    if not enabled():
        return {"enabled":False,"processed":0,"reason":"Environment kill switch active or agents disabled","jobs":[]}
    with db_factory() as c:
        if emergency_stopped(c):
            return {"enabled":False,"processed":0,"reason":"Database emergency stop is active","jobs":[]}
        schedule_resources(c)
        if permission('send_nurture',smtp_ready)[0]:
            for item in nurture.due(c,min(10,int(os.getenv('MAX_MARKETING_EMAIL_PER_DAY','20')))):
                enqueue(c,'send_nurture',{'email':item['email'],'step':item['step']},f"nurture:{item['email']}:{item['step']}")
        enqueue(c,"daily_guardrails",{"date":utcnow().date().isoformat()},f"daily:{utcnow().date().isoformat()}")
    for _ in range(maximum):
        with db_factory() as c:
            if emergency_stopped(c) or not enabled():
                break
            job=_claim(c,permitted)
        if not job: break
        action="done"
        detail=""
        try:
            payload=json.loads(job['payload_json'])
            with db_factory() as c:
                if job['kind']=="prepare_audit":
                    store_report(c,payload['audit_id'],ai_reserve=ai_reserve)
                    detail="report_prepared"
                elif job['kind']=="deliver_audit":
                    detail=report_delivery(c,payload['audit_id'],send_mail)
                elif job['kind']=="deliver_client_lead":
                    detail=deliver_client_lead(c,payload['lead_id'],send_mail)
                    if detail=='delivered':
                        growth.add_event(c,'client_alert_delivered',payload['lead_id'])
                elif job['kind']=='send_optin_confirmation':
                    detail=nurture.send_confirmation(c,payload['email'],payload['token'],os.getenv('APP_BASE_URL','').rstrip('/'),send_mail)
                elif job['kind']=='send_nurture':
                    # Daily cap enforced atomically before external delivery;
                    # exhausted jobs remain queued until next worker cycle/date.
                    day=utcnow().strftime('%Y%m%d')
                    k=f'marketing:daily:{day}'
                    c.execute('BEGIN IMMEDIATE')
                    used=(c.execute('SELECT count FROM counters WHERE key=?',(k,)).fetchone() or {'count':0})['count']
                    limit=max(1,min(int(os.getenv('MAX_MARKETING_EMAIL_PER_DAY','20')),50))
                    if used>=limit:
                        c.execute('ROLLBACK')
                        raise RuntimeError('Marketing daily cap exhausted; message not sent')
                    c.execute('INSERT INTO counters(key,count) VALUES(?,1) ON CONFLICT(key) DO UPDATE SET count=count+1',(k,))
                    c.execute('COMMIT')
                    detail=nurture.send_step(c,payload['email'],int(payload['step']),os.getenv('APP_BASE_URL','').rstrip('/'),send_mail,os.getenv('PUBLIC_BUSINESS_ADDRESS',''))
                elif job['kind']=="publish_resource":
                    with c:
                        detail=publish_resource(c,payload['slug'])
                elif job['kind']=="draft_agent_playbook":
                    with c:
                        detail=agents.generate(c,payload['playbook_id'])
                elif job['kind']=="review_agent_playbook":
                    with c:
                        detail=agents.review(c,payload['playbook_id'])
                elif job['kind']=="daily_guardrails":
                    with c:
                        detail=check_guardrails(c)
        except (OSError, ValueError, RuntimeError, sqlite3.Error, KeyError) as e:
            detail=str(e)[:180]
            action="review" if job['kind'] in {"deliver_audit","deliver_client_lead","send_optin_confirmation","send_nurture"} else "queued"
            if job['kind']=='deliver_client_lead':
                with db_factory() as c:
                    growth.add_event(c,'client_alert_failed',payload.get('lead_id',job['id']))
        with db_factory() as c:
            _finish(c,job,action,str(detail) if action!="done" else "")
        results.append({"job_id":job['id'],"kind":job['kind'],"state":action,"result":detail})
    summary={"enabled":True,"processed":len(results),"jobs":results,"side_effects":{"audit_email":'deliver_audit' in permitted,"client_notifications":'deliver_client_lead' in permitted,"optin_confirmation":'send_optin_confirmation' in permitted,"marketing_nurture":'send_nurture' in permitted,"content":'publish_resource' in permitted}}
    with db_factory() as c:
        c.execute("INSERT INTO agent_cycle_log(id,started_at,finished_at,processed,blocked,summary_json) VALUES(?,?,?,?,?,?)",
                  (uuid.uuid4().hex,start,stamp(),len(results),len(ALLOWED_KINDS)-len(permitted),json.dumps({"processed":len(results),"states":[r['state'] for r in results]})))
    return summary


def scorecard(conn):
    window=stamp(utcnow()-timedelta(days=30))
    audits=int(conn.execute("SELECT COUNT(*) FROM audit_requests WHERE created_at>=?",(window,)).fetchone()[0])
    prepared=int(conn.execute("SELECT COUNT(*) FROM audit_reports WHERE created_at>=?",(window,)).fetchone()[0])
    delivered=int(conn.execute("SELECT COUNT(*) FROM audit_reports WHERE sent_at>=?",(window,)).fetchone()[0])
    active=int(conn.execute("SELECT COUNT(*) FROM tenants WHERE status='active' AND paused=0 AND paid_until>?",(stamp(),)).fetchone()[0])
    eligible_plans=conn.execute("SELECT plan,COUNT(*) n FROM tenants WHERE status='active' AND paused=0 AND paid_until>? GROUP BY plan",(stamp(),)).fetchall()
    estimated_mrr=sum(int(r['n'])*(300 if r['plan']=='professional' else 199 if r['plan']=='starter' else 399 if r['plan']=='growth' else 0) for r in eligible_plans)
    jobs={r['state']:int(r['n']) for r in conn.execute("SELECT state,COUNT(*) n FROM agent_jobs GROUP BY state").fetchall()}
    inc=int(conn.execute("SELECT COUNT(*) FROM agent_incidents WHERE state='open'").fetchone()[0])
    feedback=conn.execute("SELECT AVG(rating) average,COUNT(*) n FROM customer_feedback WHERE created_at>=?",(window,)).fetchone()
    optins=conn.execute("SELECT status,COUNT(*) n FROM marketing_contacts GROUP BY status").fetchall()
    return {"last_30_days":{"consented_audits":audits,"reports_prepared":prepared,"reports_delivered":delivered},
            "active_paid_tenants":active,"contracted_mrr_estimate_usd":estimated_mrr,
            "mrr_note":"Estimate from current active subscription status, NOT verified cash receipts or profit",
            "jobs_by_state":jobs,"open_incidents":inc,
            "marketing_contacts_by_status":{r['status']:r['n'] for r in optins},
            "sent_optin_messages_30d":int(conn.execute('SELECT COUNT(*) FROM marketing_sends WHERE sent_at>=?',(window,)).fetchone()[0]),
            "customer_feedback_count":int(feedback['n']),
            "customer_satisfaction_avg":round(float(feedback['average']),2) if feedback['n'] else None,
            "autonomy_enabled":enabled() and not emergency_stopped(conn),"emergency_stop":emergency_stopped(conn),"audit_delivery_enabled":flag('AUDIT_EMAIL_ENABLED'),
            "client_notification_delivery_enabled":flag('CLIENT_LEAD_DELIVERY_ENABLED'),
            "organic_resource_publishing_enabled":flag('CONTENT_AUTOPUBLISH_ENABLED'),
            "outbound_cold_email_enabled":False,"paid_ads_autospend_enabled":False,
            "agent_playbooks":agents.snapshot(conn),"agent_roles":len(agents.ROLES)}
