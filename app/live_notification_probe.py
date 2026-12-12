"""One-time live PayPal approval-pending probe; no buyer, approval, capture or charge.
The test URL is never exposed. Provider API and signed webhook ledger are compared.
"""
import asyncio
import json
import os
import re
from pathlib import Path
from datetime import datetime, timedelta, timezone
import httpx

API="https://api-m.paypal.com"
PROBE="vayrai-release-created-20261212-01"
def stamp(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

async def run(db,plan_valid,site):
    if (os.getenv("PAYPAL_MODE")!="live" or os.getenv("APP_ENV")!="production" or
        os.getenv("VAYRAI_DATABASE_BACKEND")!="postgres_commercial" or
        os.getenv("BILLING_CHECKOUT_ENABLED")!="false" or os.getenv("VAYRAI_RUNTIME_ROLE_REQUIRED")!="true"):
        raise RuntimeError("Closed commercial runtime required")
    with db() as c:
        if c.execute("SELECT count(*) FROM tenants").fetchone()[0] or c.execute("SELECT count(*) FROM payment_receipts").fetchone()[0]:
            raise RuntimeError("No real customer accounts permitted for this probe")
    mount=Path(os.environ["VAYRAI_PERSISTENT_MOUNT"]).resolve()
    if not mount.is_mount():raise RuntimeError("Persistent mount required")
    marker=mount/(PROBE+".json")
    phase="authentication"
    try:
        async with httpx.AsyncClient(timeout=15,follow_redirects=False) as client:
            token=await client.post(API+"/v1/oauth2/token",auth=(os.environ["PAYPAL_CLIENT_ID"],os.environ["PAYPAL_CLIENT_SECRET"]),data={"grant_type":"client_credentials"})
            token.raise_for_status()
            h={"Authorization":"Bearer "+token.json()["access_token"]}
            phase="contract"
            pid=os.environ["PAYPAL_PLAN_PRO"]
            plan=await client.get(API+"/v1/billing/plans/"+pid,headers=h)
            plan.raise_for_status()
            if not plan_valid(plan.json()):raise RuntimeError("Plan mismatch")
            hook=await client.get(API+"/v1/notifications/webhooks/"+os.environ["PAYPAL_WEBHOOK_ID"],headers=h)
            hook.raise_for_status()
            config=hook.json()
            if config.get("url")!=site.rstrip("/")+"/paypal/webhook":raise RuntimeError("Webhook destination mismatch")
            types={e.get("name") for e in config.get("event_types",[])}
            if not ({"*","BILLING.SUBSCRIPTION.CREATED"} & types):raise RuntimeError("Created event not registered")
            phase="pending_creation"
            # Persist start time and use a fixed provider request id to prevent duplicate creation.
            if marker.is_file():
                if marker.is_symlink() or marker.stat().st_mode & 0o077:raise RuntimeError("Unsafe probe state")
                state=json.loads(marker.read_text())
            else:
                state={"started":stamp(datetime.now(timezone.utc)-timedelta(minutes=1))}
                fd=os.open(marker,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                with os.fdopen(fd,"w") as f:json.dump(state,f)
            if not state.get("id"):
                if datetime.now(timezone.utc)-datetime.fromisoformat(state["started"].replace("Z","+00:00"))>timedelta(hours=3):
                    raise RuntimeError("Old incomplete probe; manual reconciliation required")
                # Intentionally omit subscriber and payment_source. No buyer authorization can occur.
                payload={"plan_id":pid,"custom_id":PROBE,"application_context":{
                    "brand_name":"VAYRAI","user_action":"SUBSCRIBE_NOW",
                    "return_url":site+"/checkout-return","cancel_url":site+"/checkout-cancel"}}
                response=await client.post(API+"/v1/billing/subscriptions",json=payload,headers={**h,"PayPal-Request-Id":PROBE})
                response.raise_for_status()
                result=response.json()
                ident=result.get("id","")
                if not re.fullmatch(r"I-[A-Za-z0-9]+",ident) or result.get("status")!="APPROVAL_PENDING":
                    raise RuntimeError("Unexpected subscription status")
                state["id"]=ident
                fd=os.open(marker,os.O_WRONLY|os.O_TRUNC,0o600)
                with os.fdopen(fd,"w") as f:json.dump(state,f)
            ident=state["id"]
            phase="provider_reconciliation"
            response=await client.get(API+"/v1/billing/subscriptions/"+ident,headers=h)
            response.raise_for_status()
            sub=response.json()
            if sub.get("status")!="APPROVAL_PENDING" or sub.get("plan_id")!=pid or sub.get("custom_id")!=PROBE:
                raise RuntimeError("Unexpected provider record")
            print("VAYRAI_LIVE_NOTIFICATION approval_pending=true plan_verified=true no_buyer=true",flush=True)
            phase="signed_event_reconciliation"
            # Retrieve only this event type, bounded time window and page count.
            for _ in range(12):
                # Provider list views can lag delivery. Use the actual signed
                # ledger IDs to query provider event details directly.
                with db() as c:
                    recorded_ids=[r[0] for r in c.execute("SELECT id FROM webhook_events ORDER BY id LIMIT 20").fetchall()]
                for eid in recorded_ids:
                    if not isinstance(eid,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,120}",eid):
                        continue
                    details=await client.get(API+"/v1/notifications/webhooks-events/"+eid,headers=h)
                    if details.status_code!=200:
                        print("VAYRAI_LIVE_NOTIFICATION direct_event_http="+str(details.status_code),flush=True)
                        continue
                    e=details.json()
                    if e.get("id")==eid and e.get("event_type")=="BILLING.SUBSCRIPTION.CREATED" and e.get("resource",{}).get("id")==ident:
                        with db() as c:
                            tenants=c.execute("SELECT count(*) FROM tenants").fetchone()[0]
                            receipts=c.execute("SELECT count(*) FROM payment_receipts").fetchone()[0]
                        if tenants or receipts:raise RuntimeError("Unexpected real account or receipt")
                        print("VAYRAI_LIVE_NOTIFICATION PASSED signed_created_event=true provider_record_matched=true customer_accounts=0 payment_receipts=0 real_charges=0",flush=True)
                        return
                found=None
                for page in range(1,4):
                    response=await client.get(API+"/v1/notifications/webhooks-events",headers=h,params={"start_time":state["started"],"event_type":"BILLING.SUBSCRIPTION.CREATED","page_size":20,"page":page})
                    response.raise_for_status()
                    data=response.json()
                    events=data.get("events",[])
                    for e in events:
                        if e.get("event_type")=="BILLING.SUBSCRIPTION.CREATED" and e.get("resource",{}).get("id")==ident:
                            found=e.get("id")
                            break
                    if found or len(events)<20:break
                if found and re.fullmatch(r"[A-Za-z0-9_-]{1,120}",found):
                    with db() as c:
                        recorded=c.execute("SELECT 1 FROM webhook_events WHERE id=?",(found,)).fetchone()
                        tenants=c.execute("SELECT count(*) FROM tenants").fetchone()[0]
                        receipts=c.execute("SELECT count(*) FROM payment_receipts").fetchone()[0]
                    if recorded and not tenants and not receipts:
                        print("VAYRAI_LIVE_NOTIFICATION PASSED signed_created_event=true provider_record_matched=true customer_accounts=0 payment_receipts=0 real_charges=0",flush=True)
                        return
                await asyncio.sleep(5)
            print("VAYRAI_LIVE_NOTIFICATION pending_event_delivery no_charge_authorized=true",flush=True)
    except Exception as exc:
        print("VAYRAI_LIVE_NOTIFICATION failed phase="+phase+" type="+type(exc).__name__,flush=True)
