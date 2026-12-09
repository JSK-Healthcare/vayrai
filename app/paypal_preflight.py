"""Read-only PayPal readiness probe; no subscription creation or charges."""
import logging
import os
import re
import httpx

LOG = logging.getLogger("uvicorn.error")
REQUIRED = ("PAYPAL_CLIENT_ID","PAYPAL_CLIENT_SECRET","PAYPAL_PLAN_PRO","PAYPAL_WEBHOOK_ID")
EVENTS = frozenset(("PAYMENT.SALE.COMPLETED","PAYMENT.SALE.REFUNDED","PAYMENT.SALE.REVERSED","BILLING.SUBSCRIPTION.CANCELLED","BILLING.SUBSCRIPTION.SUSPENDED","BILLING.SUBSCRIPTION.EXPIRED","BILLING.SUBSCRIPTION.PAYMENT.FAILED"))

async def check(mode, site, plan_valid):
    missing = [k for k in REQUIRED if not os.getenv(k,"").strip()]
    if missing:
        return "missing_configuration:" + ",".join(missing)
    if mode not in ("sandbox","live") or not site.startswith("https://"):
        return "invalid_environment_or_origin"
    plan, hook = os.environ["PAYPAL_PLAN_PRO"], os.environ["PAYPAL_WEBHOOK_ID"]
    if not re.fullmatch(r"P-[A-Za-z0-9]+",plan) or not re.fullmatch(r"[A-Za-z0-9]+",hook):
        return "invalid_plan_or_webhook_id"
    base = "https://api-m.paypal.com" if mode == "live" else "https://api-m.sandbox.paypal.com"
    phase = "authentication"
    try:
        async with httpx.AsyncClient(timeout=10,follow_redirects=False) as client:
            t = await client.post(base+"/v1/oauth2/token",auth=(os.environ["PAYPAL_CLIENT_ID"],os.environ["PAYPAL_CLIENT_SECRET"]),data={"grant_type":"client_credentials"})
            t.raise_for_status()
            headers = {"Authorization":"Bearer "+t.json()["access_token"]}
            phase = "plan"
            r = await client.get(base+"/v1/billing/plans/"+plan,headers=headers)
            r.raise_for_status()
            if not plan_valid(r.json()):
                return "plan_contract_mismatch"
            phase = "webhook"
            r = await client.get(base+"/v1/notifications/webhooks/"+hook,headers=headers)
            r.raise_for_status()
            data = r.json()
            if data.get("url") != site.rstrip("/")+"/paypal/webhook":
                return "webhook_url_mismatch"
            events = {e.get("name") for e in data.get("event_types",[])}
            if "*" not in events and not EVENTS.issubset(events):
                return "webhook_events_incomplete"
        return "provider_configuration_verified_not_end_to_end"
    except Exception:
        return phase+"_check_failed"

async def run(mode,site,plan_valid):
    status = await check(mode,site,plan_valid)
    LOG.info("VAYRAI_PAYPAL_PREFLIGHT mode=%s status=%s",mode if mode in ("sandbox","live") else "invalid",status)
    return status
