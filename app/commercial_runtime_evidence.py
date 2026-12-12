"""Commercial runtime evidence. No customer charges or public messaging."""
import asyncio
import os
import re
import ssl
import smtplib
from email.message import EmailMessage
from datetime import datetime, timezone
from pathlib import Path

GATES=("COMMERCIAL_RELEASE_APPROVED","OFFSITE_RECOVERY_VERIFIED","PAYPAL_LIVE_BUTTON_ENABLED",
"PORTAL_ACCESS_REQUESTS_ENABLED","CUSTOMER_WORKER_VERIFIED","SMTP_DELIVERY_VERIFIED",
"US_MARKET_COMPLIANCE_APPROVED","LEGAL_APPROVED","PRIVACY_TERMS_APPROVED","PAYPAL_WEBHOOK_TESTED",
"PAYPAL_BILLING_RECONCILED","PORTAL_SECURITY_REVIEWED","CANCELLATION_REFUND_TESTED",
"DATABASE_BACKUP_VERIFIED","HOSTING_SECURITY_TESTED","BILLING_CHECKOUT_ENABLED")

def email_probe():
    # Explicitly enabled, one message to the owner's authorized verification mailbox.
    recipient=os.getenv("OWNER_DELIVERY_PROBE_TO","").strip()
    nonce=os.getenv("OWNER_DELIVERY_PROBE_ID","")
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}",nonce) or not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+",recipient):
        print("VAYRAI_OWNER_DELIVERY invalid_configuration",flush=True)
        return
    mount=Path(os.environ["VAYRAI_PERSISTENT_MOUNT"]).resolve()
    if not mount.is_mount():raise RuntimeError("Persistent mount required")
    marker=mount/("owner-delivery-"+nonce+".attempt")
    try:
        fd=os.open(marker,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError:
        print("VAYRAI_OWNER_DELIVERY already_attempted",flush=True)
        return
    with os.fdopen(fd,"w") as f:f.write(datetime.now(timezone.utc).isoformat())
    try:
        msg=EmailMessage()
        msg["From"]=os.environ["SMTP_FROM"].strip()
        msg["To"]=recipient
        msg["Subject"]="VAYRAI commercial delivery verification "+nonce
        msg.set_content("Internal VAYRAI email delivery test. No subscription, charge, or customer account was created.")
        if os.getenv("SMTP_USE_TLS","true").lower()!="true":raise RuntimeError("TLS required")
        with smtplib.SMTP(os.environ["SMTP_HOST"],int(os.getenv("SMTP_PORT","587")),timeout=15) as server:
            server.ehlo()
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
            server.login(os.environ["SMTP_USERNAME"].strip(),os.environ["SMTP_PASSWORD"].strip())
            rejected=server.send_message(msg)
            if rejected:raise RuntimeError("Recipient rejected")
        print("VAYRAI_OWNER_DELIVERY smtp_accepted=true inbox_unverified=true id="+nonce,flush=True)
    except Exception as exc:
        print("VAYRAI_OWNER_DELIVERY failed="+type(exc).__name__,flush=True)

async def run(site,plan_valid,db):
    from . import growth_scorecard, paypal_preflight
    await asyncio.sleep(3)
    with db() as c:
        role=c.execute("SELECT current_user").fetchone()[0]
        count=c.execute("SELECT count(*) FROM tenants").fetchone()[0]
        recent=growth_scorecard.last_heartbeat(c)["recent"]
    print("VAYRAI_COMMERCIAL_EVIDENCE restricted="+str(role=="vayrai_runtime_app").lower()+" worker_recent="+str(recent).lower()+" tenants="+str(count),flush=True)
    print("VAYRAI_COMMERCIAL_GATES missing="+",".join(k for k in GATES if os.getenv(k,"false").lower()!="true"),flush=True)
    await paypal_preflight.run("live",site,plan_valid)
    if os.getenv("OWNER_DELIVERY_PROBE_ENABLED","false")=="true":
        await asyncio.to_thread(email_probe)
    if os.getenv("OWNER_RECOVERY_COPY_ENABLED","false")=="true":
        from scripts import deliver_recovery_copy
        try:
            await asyncio.to_thread(deliver_recovery_copy.run)
        except Exception as exc:
            print("VAYRAI_OFFSITE_COPY failed="+type(exc).__name__,flush=True)
