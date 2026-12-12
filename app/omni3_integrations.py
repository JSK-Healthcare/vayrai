"""Read-only commercial integration evidence for the brand agent network.
No payments, account creation, emails, new credentials, or posting.
Provider checks never expose credentials or customer data.
"""
import asyncio,json,os,smtplib,ssl
from datetime import datetime,timezone
from . import omni3_execution as execution,commercial_growth,paypal_preflight,posthog_analytics,publishing,growth_scorecard,global_visibility,workforce

CHANNEL="os_integration3"
def stamp():return datetime.now(timezone.utc).isoformat()
def smtp_status():
    keys=("SMTP_HOST","SMTP_USERNAME","SMTP_PASSWORD","SMTP_FROM")
    if not all(os.getenv(k) for k in keys):return "missing_configuration"
    if os.getenv("SMTP_USE_TLS","true").lower()!="true":return "tls_required"
    try:
        port=int(os.getenv("SMTP_PORT","587"))
        if port!=587:return "unsupported_tls_port_for_probe"
        with smtplib.SMTP(os.environ["SMTP_HOST"],port,timeout=10) as server:
            server.ehlo()
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
            server.login(os.environ["SMTP_USERNAME"],os.environ["SMTP_PASSWORD"])
        return "tls_authentication_verified_no_message_sent"
    except (OSError,ValueError,smtplib.SMTPException):return "authentication_or_transport_failed"
def snapshot(c):
    row=c.execute("SELECT body FROM growth_director_drafts WHERE channel=? ORDER BY run_day DESC LIMIT 1",(CHANNEL,)).fetchone()
    return json.loads(row[0]) if row else None
def current(c):
    report=snapshot(c)
    if not report:return {"status":"awaiting_verification","verified":0,"connections":{}}
    return report
async def check(db,mode,site,plan_valid):
    day=stamp()[:10]
    with db() as c:
        if not execution.gate(c):return {"status":"paused"}
        if not c.execute("SELECT 1 FROM growth_director_cycles WHERE run_day=?",(day,)).fetchone():return {"status":"awaiting_executive_cycle"}
        if c.execute("SELECT 1 FROM growth_director_drafts WHERE id=?",(day+":"+CHANNEL,)).fetchone():return {"status":"already_recorded"}
        # All external probes are read-only and restricted to existing configured accounts.
        c.execute("SELECT COUNT(*) FROM payment_receipts").fetchone()
        heartbeat=growth_scorecard.last_heartbeat(c)
        counts=commercial_growth.snapshot(c,include_referrals=False)
        visibility=global_visibility.snapshot()
    paypal=await paypal_preflight.check(mode,site,plan_valid)
    smtp=await asyncio.to_thread(smtp_status)
    connections={
       "paypal":{"status":paypal,"verified":paypal=="provider_configuration_verified_not_end_to_end","scope":"plan and webhook read; no charges"},
       "smtp":{"status":smtp,"verified":smtp=="tls_authentication_verified_no_message_sent","scope":"TLS authentication; no messages"},
       "database":{"status":"aggregate_query_passed","verified":True,"scope":"existing production read-only commercial metrics"},
       "worker":{"status":"recent_heartbeat" if heartbeat["recent"] else "heartbeat_missing_or_stale","verified":bool(heartbeat["recent"]),"scope":"existing persistent worker"},
       "website":{"status":"all_sampled_endpoints_passed" if visibility.get("checks") and all(x.get("ok") for x in visibility["checks"]) else "not_all_endpoints_verified","verified":bool(visibility.get("checks") and all(x.get("ok") for x in visibility["checks"])),"scope":"single-region HTTPS observations"},
       "posthog":{"status":"configured_not_live_verified" if posthog_analytics.configured() else "runtime_configuration_or_privacy_review_missing","verified":False,"scope":"consented analytics only"},
       "social":{"status":"target_configured_unverified" if publishing.enabled() and any(publishing.target(p) for p in ("linkedin","facebook","bluesky")) else "no_authorised_publishing_target","verified":False,"scope":"no publishing performed"}
    }
    report={"status":"recorded","observed_at":stamp(),"verified":sum(int(x["verified"]) for x in connections.values()),
            "connections":connections,"private_metrics":{"receipt_count":counts["receipt_count"],"verified_active_accounts":counts["verified_active_accounts"]},
            "payment_writes":0,"emails_sent":0,"social_posts":0}
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            if not execution.gate(c):c.execute("COMMIT");return {"status":"paused"}
            if not c.execute("SELECT 1 FROM growth_director_drafts WHERE id=?",(day+":"+CHANNEL,)).fetchone():
                c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",
                          (day+":"+CHANNEL,day,CHANNEL,"Commercial integration verification",json.dumps(report),"awaiting_review"))
            c.execute("COMMIT")
        except Exception:c.execute("ROLLBACK");raise
    return {"status":"recorded","verified":report["verified"],"connections":{k:v["status"] for k,v in connections.items()},"external_writes":0}
async def loop(db,mode,site,plan_valid):
    await asyncio.sleep(65)
    while True:
        try:
            out=await check(db,mode,site,plan_valid)
            print("VAYRAI_INTEGRATION3 "+json.dumps(out,sort_keys=True),flush=True)
        except Exception as exc:print("VAYRAI_INTEGRATION3 error="+type(exc).__name__,flush=True)
        await asyncio.sleep(3600)
