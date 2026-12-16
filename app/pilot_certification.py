"""Owner-authorised, one-shot certification of the existing JSK pilot.
No new account, payment, customer data changes or stored provider token.
The access email rotates only the existing pilot login token.
"""
import asyncio
import os
from . import pilot_access, commercial_growth, shopify_pilot

KEY="certification:jsk:20261216:v1"

async def run(db,issue_link,smtp_configured):
    await asyncio.sleep(15)
    if os.getenv("JSK_CERTIFICATION_20261216")!="true":
        return
    try:
        with db() as c:
            if not pilot_access.eligible(c,pilot_access.ID):
                print("VAYRAI_CERTIFICATION pilot=not_entitled",flush=True)
                return
            email_attempt=smtp_configured() and commercial_growth.reserve_once(c,KEY+":login")
            shopify_attempt=shopify_pilot.ready(pilot_access.ID) and commercial_growth.reserve_once(c,KEY+":shopify:diagnostic-v2")
        if email_attempt:
            try:
                accepted=await asyncio.to_thread(issue_link,pilot_access.ID)
                print("VAYRAI_CERTIFICATION login_smtp_accepted="+str(bool(accepted)).lower(),flush=True)
            except Exception as exc:
                print("VAYRAI_CERTIFICATION login_error="+type(exc).__name__,flush=True)
        if shopify_attempt:
            try:
                result=await shopify_pilot.observe(pilot_access.ID)
                if result.get("provenance")!="provider_response":
                    raise ValueError("Missing provider evidence")
                print("VAYRAI_CERTIFICATION shopify=passed scope=catalogue_count",flush=True)
            except Exception as exc:
                print("VAYRAI_CERTIFICATION shopify=not_verified reason="+(exc.code if isinstance(exc,shopify_pilot.PilotError) else type(exc).__name__),flush=True)
    except Exception as exc:
        print("VAYRAI_CERTIFICATION error="+type(exc).__name__,flush=True)
