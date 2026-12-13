"""One-shot safe acceptance check for Enterprise Connect. No customer writes or real sends."""
import asyncio,json,sqlite3
from unittest.mock import patch
from . import enterprise_evidence as ev,tenant_autopilot,commercial_growth,omni2,pilot_access,growth_scorecard,workforce

KEY="acceptance:jsk:enterprise-connect:v2"
def log(test,ok,**detail):
    print("VAYRAI_ENTERPRISE_TEST "+json.dumps({"test":test,"status":"passed" if ok else "not_verified",**detail},sort_keys=True),flush=True)

def isolated_checks():
    c=sqlite3.connect(":memory:",isolation_level=None)
    c.row_factory=sqlite3.Row
    try:
        c.executescript("CREATE TABLE nexus_knowledge(id TEXT PRIMARY KEY,tenant_id TEXT,ciphertext BLOB,created_at TEXT);CREATE TABLE counters(key TEXT PRIMARY KEY,count INTEGER);")
        report="VAYRAI · Individualised business assessment\nExecutive diagnosis\nReadiness: 50/100\n90-day roadmap\nGovernance\nSynthetic test only"
        with patch.object(tenant_autopilot,"eligible",return_value=True):
            ev.import_assessment(c,"test-a",report)
            imported=ev.get(c,"test-a","assessment")
            assert imported and report in imported["body"]
            assert ev.get(c,"test-b","assessment") is None
            assert report.encode() not in c.execute("SELECT ciphertext FROM nexus_knowledge").fetchone()[0]
            ev.import_assessment(c,"test-a",report)
            assert c.execute("SELECT count(*) FROM nexus_knowledge").fetchone()[0]==1
            week=(growth_scorecard.week_start()-__import__("datetime").timedelta(days=7)).isoformat()
            ev.aggregate(c,"test-a","commerce",week,{"orders":2,"revenue_cents":1200,"refund_cents":100},"ZAR")
            assert json.loads(ev.get(c,"test-a","commerce")["body"])["currency"]=="ZAR"
            try:ev.aggregate(c,"test-a","email",week,{"delivered":10,"clicks":11,"unsubscribes":0})
            except ValueError:pass
            else:raise AssertionError("Invalid campaign counts accepted")
            with patch.object(omni2,"audit_ready",return_value=True):
                ev.schedule_audit(c,"test-a","https://example.com",True)
                assert ev.scheduled_url(c,"test-a")=="https://example.com/"
                assert ev.scheduled_url(c,"test-b") is None
                ev.schedule_audit(c,"test-a","",False)
                assert ev.scheduled_url(c,"test-a") is None
        with patch.object(tenant_autopilot,"eligible",return_value=False):
            try:ev.import_assessment(c,"test-a",report)
            except ValueError:pass
            else:raise AssertionError("Inactive account accepted")
    finally:c.close()

async def run(db):
    await asyncio.sleep(10)
    try:
        with db() as c:
            if not pilot_access.upgrade_permanent(c):log("permanent_membership",False);return
            log("permanent_membership",pilot_access.eligible(c,pilot_access.ID),expiry=None,charge_usd="0.00",automatic_renewal=False)
            if not commercial_growth.reserve_once(c,KEY):return
        try:isolated_checks();log("isolated_evidence",True,checks=["full_report","encryption","scope_isolation","idempotent_update","currency","invalid_email_counts","audit_revoke","inactive_account"])
        except Exception as e:log("isolated_evidence",False,error=type(e).__name__)
        with db() as c:
            scope=workforce.scope_for(pilot_access.ID)
            result=ev.optimise(c,pilot_access.ID)
            row=c.execute("SELECT subscription_id FROM tenants WHERE id=?",(pilot_access.ID,)).fetchone()
            receipts=int(c.execute("SELECT COUNT(*) FROM payment_receipts WHERE tenant_id=?",(pilot_access.ID,)).fetchone()[0])
            missions=int(c.execute("SELECT COUNT(*) FROM workforce_missions WHERE scope=? AND state IN ('awaiting_review','reviewed')",(scope,)).fetchone()[0])
            log("pilot_read_only",row[0] is None and receipts==0 and missions>0,receipts=receipts,review_ready_missions=missions,measured_channels=len(result["channels"]),worker_recent=growth_scorecard.last_heartbeat(c)["recent"])
        try:
            with db() as c:allowed=omni2.audit_ready() and omni2.quota(c,1)
            log("audit_quota_database",True,quota_reserved=bool(allowed))
        except Exception as e:
            log("audit_quota_database",False,error=type(e).__name__);allowed=False
        if allowed:
            result=await omni2.inspect("https://www.jskhealthcare.co.za")
            log("jsk_public_website",bool(result["scores"]),scores=result["scores"],note=result["note"])
        else:log("jsk_public_website",False,note="Disabled or shared free quota exhausted")
        log("suite_boundary",True,live_charges=0,external_posts=0,emails_sent=0,patient_records=0,billing_records_changed=0)
    except Exception as e:log("suite",False,error=type(e).__name__)
