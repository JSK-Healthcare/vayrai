"""First-party conversion measurement and bounded contractual service support."""
import asyncio
import hashlib
import os
from datetime import datetime, timedelta, timezone
from . import growth, autonomy

GOALS={
 "customers":("Find qualified customers","Use your diagnostic to prioritise one acquisition channel, draft useful content and track enquiries."),
 "sales":("Convert more enquiries","Start with a structured enquiry workflow, response checklist and conversion scorecard."),
 "content":("Improve content consistency","Build a reviewed editorial calendar and channel-specific creative drafts."),
 "operations":("Reduce repetitive work","Map one repeatable administrative workflow and test it with human oversight."),
 "profit":("Understand commercial value","Record a baseline, compare contribution and measure whether a pilot justifies its cost."),
 "retention":("Improve customer retention","Design consent-aware service follow-through and measure repeat outcomes.")
}
EXPERIMENT="assessment_funnel_v1"
def enabled():return os.getenv("CUSTOMER_SUCCESS_ENABLED")=="true"
def utc():return datetime.now(timezone.utc)
def goal(value):return value if value in GOALS else ""
def marker(tenant_id):return "success:started:"+hashlib.sha256(tenant_id.encode()).hexdigest()
def mark_started(c,tenant_id):
    c.execute("INSERT OR IGNORE INTO counters(key,count) VALUES(?,1)",(marker(tenant_id),))
def started(c,tenant_id):
    return bool(c.execute("SELECT 1 FROM counters WHERE key=?",(marker(tenant_id),)).fetchone())
def record(c,event,visitor):
    if event not in ("assessment_completed","assessment_checkout_view") or not growth.visitor_ok(visitor):return False
    actor=hashlib.sha256(visitor.encode()).hexdigest()
    if event=="assessment_checkout_view" and not c.execute("SELECT 1 FROM growth_events WHERE experiment=? AND event_name='assessment_completed' AND actor_hash=?",(EXPERIMENT,actor)).fetchone():return False
    return c.execute("INSERT OR IGNORE INTO growth_events(event_name,experiment,actor_hash,created_at) VALUES(?,?,?,?)",(event,EXPERIMENT,actor,growth.stamp())).rowcount>0
def snapshot(c):
    since=(utc()-timedelta(days=30)).isoformat()
    completed=c.execute("SELECT COUNT(*) FROM growth_events WHERE experiment=? AND event_name='assessment_completed' AND created_at>=?",(EXPERIMENT,since)).fetchone()[0]
    viewed=c.execute("""SELECT COUNT(*) FROM growth_events x JOIN growth_events y ON x.actor_hash=y.actor_hash AND x.experiment=y.experiment WHERE x.experiment=? AND x.event_name='assessment_checkout_view' AND y.event_name='assessment_completed' AND y.created_at>=?""",(EXPERIMENT,since)).fetchone()[0]
    paid=c.execute("SELECT id FROM tenants t WHERE status='active' AND paused=0 AND paid_until>? AND EXISTS (SELECT 1 FROM payment_receipts p WHERE p.tenant_id=t.id)",(utc().isoformat(),)).fetchall()
    return {"assessment_completed_30d":int(completed),"assessment_checkout_views_30d":int(viewed),"checkout_view_rate":round(viewed/completed,4) if completed else None,
        "active_verified_paid_accounts":len(paid),"explicit_first_step_completed":sum(started(c,r[0]) for r in paid),
        "activation_help_attempts":int(c.execute("SELECT COUNT(*) FROM counters WHERE key LIKE 'success:help:%'").fetchone()[0]),
        "note":"Consented unique browser counts, not all visitors or paid conversions. First step is customer-confirmed; not proof of business results."}
async def daily(db,send_mail,site,reserve_once):
    if not enabled() or not autonomy.enabled():return {"enabled":False}
    now=utc();sent=0
    with db() as c:
        if autonomy.emergency_stopped(c):return {"enabled":True,"stopped":True}
        # Only recently verified, currently entitled customers. No prospect or cancelled-account email.
        rows=c.execute("""SELECT t.id,t.email,MIN(p.received_at) first_paid FROM tenants t JOIN payment_receipts p ON p.tenant_id=t.id WHERE t.status='active' AND t.paused=0 AND t.paid_until>? GROUP BY t.id,t.email HAVING MIN(p.received_at)<=? AND MIN(p.received_at)>=? ORDER BY MIN(p.received_at) LIMIT 20""",(now.isoformat(),(now-timedelta(days=2)).isoformat(),(now-timedelta(days=14)).isoformat())).fetchall()
    for row in rows:
        with db() as c:
            if autonomy.emergency_stopped(c):break
            if not c.execute("SELECT 1 FROM tenants WHERE id=? AND status='active' AND paused=0 AND paid_until>?",(row["id"],utc().isoformat())).fetchone() or started(c,row["id"]):continue
            if not reserve_once(c,"success:help:"+hashlib.sha256(row["id"].encode()).hexdigest()):continue
        # One service message per account; no retry of uncertain SMTP delivery.
        accepted=await asyncio.to_thread(send_mail,row["email"],"Help getting started with your VAYRAI account",
            "Your paid VAYRAI workspace is available. If you have not started yet, request a secure access link at "+site+"/portal/access . Choose one business objective, open the relevant workspace, and record a starting baseline. Need help? Reply to support@vayrai.com. This is a service message about your existing account, not a marketing email. Manage or cancel future renewals in your PayPal account: https://www.paypal.com/myaccount/autopay/ .")
        sent+=int(bool(accepted))
    return {"enabled":True,"service_help_accepted":sent}


def entry(c, visitor, src):
    """Anonymous first touch only. Never persist query strings, names or form values."""
    from .editorial import SOURCES
    if not enabled() or not growth.visitor_ok(visitor):
        return False
    source = src if src in SOURCES else "unattributed"
    return c.execute("""INSERT OR IGNORE INTO growth_events
        (event_name,experiment,actor_hash,variant,created_at)
        VALUES('assessment_entry',?,?,?,?)""",
        (EXPERIMENT, growth.anonymize(visitor), source, growth.stamp())).rowcount > 0


def sources(c, now):
    """First recorded entry in the last 30 days. Require events in order."""
    from .editorial import SOURCES
    if not enabled():
        return None
    rows = c.execute("""SELECT a.variant, COUNT(*), COUNT(b.actor_hash), COUNT(d.actor_hash)
        FROM growth_events a
        LEFT JOIN growth_events b ON a.experiment=b.experiment AND a.actor_hash=b.actor_hash
            AND b.event_name='assessment_completed' AND b.created_at>=a.created_at AND b.created_at<=?
        LEFT JOIN growth_events d ON b.experiment=d.experiment AND b.actor_hash=d.actor_hash
            AND d.event_name='assessment_checkout_view' AND d.created_at>=b.created_at AND d.created_at<=?
        WHERE a.experiment=? AND a.event_name='assessment_entry' AND a.created_at>=?
            AND a.created_at<=? GROUP BY a.variant ORDER BY COUNT(*) DESC, a.variant""",
        (now.isoformat(), now.isoformat(), EXPERIMENT, (now-timedelta(days=30)).isoformat(), now.isoformat()))
    return [{"source":row[0],"entries":int(row[1]),"completed":int(row[2]),"plan_views":int(row[3])}
            for row in rows if row[0] in SOURCES or row[0]=="unattributed"]
