"""Owner-authorised, one-shot certification of the existing JSK pilot.
No new account, payment, customer data changes or stored provider token.
The access email rotates only the existing pilot login token.
"""
import asyncio
import hashlib
import os
from . import pilot_access, commercial_growth, shopify_pilot

KEY="certification:jsk:20261216:v1"

# Fingerprint of the public client identifier reported by the installed JSK app.
# Never log credentials, provider response bodies, or credential hashes.
def installation_matches(client_id):
    expected = "903f88d46380f340f0cee07d827c07a9795952efcbf4a4cf2513f75ffb8da9d1"
    return hashlib.sha256(client_id.strip().encode()).hexdigest() == expected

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
            shopify_attempt=shopify_pilot.ready(pilot_access.ID) and commercial_growth.reserve_once(c,KEY+":shopify:canonical-domain-v5")
        if email_attempt:
            try:
                accepted=await asyncio.to_thread(issue_link,pilot_access.ID)
                print("VAYRAI_CERTIFICATION login_smtp_accepted="+str(bool(accepted)).lower(),flush=True)
            except Exception as exc:
                print("VAYRAI_CERTIFICATION login_error="+type(exc).__name__,flush=True)
        if shopify_attempt:
            try:
                matches = installation_matches(os.getenv("SHOPIFY_PILOT_CLIENT_ID", ""))
                print("VAYRAI_CERTIFICATION shopify_installation_match="+str(matches).lower(),flush=True)
                result=await shopify_pilot.observe(pilot_access.ID)
                if result.get("provenance")!="provider_response":
                    raise ValueError("Missing provider evidence")
                print("VAYRAI_CERTIFICATION shopify=passed scope=catalogue_count",flush=True)
            except Exception as exc:
                print("VAYRAI_CERTIFICATION shopify=not_verified reason="+(exc.code if isinstance(exc,shopify_pilot.PilotError) else type(exc).__name__),flush=True)
    except Exception as exc:
        print("VAYRAI_CERTIFICATION error="+type(exc).__name__,flush=True)
