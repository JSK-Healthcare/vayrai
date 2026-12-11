"""Read-only commercial pilot evidence. Never enables billing or sends messages."""
import asyncio
import os
from urllib.parse import urljoin, urlsplit
import httpx
from app import paypal_preflight, growth_director
from app.postgres_stage import staging_db, SCHEMA

HOSTS=("vayrai.com","www.vayrai.com","vayrai-nexus-preview.onrender.com")

async def checked_get(client, host, path):
    url="https://"+host+path
    for _ in range(4):
        r=await client.get(url)
        if r.status_code not in (301,302,303,307,308):
            return r
        nxt=urljoin(url,r.headers.get("location",""))
        u=urlsplit(nxt)
        if u.scheme!="https" or u.netloc not in HOSTS or u.path!=path or u.query or u.fragment:
            raise ValueError("Unexpected redirect")
        url=nxt
    raise ValueError("Redirect loop")

async def site_check(client,host):
    try:
        r=await checked_get(client,host,"/health")
        data=r.json() if r.status_code==200 else {}
        ok=(data.get("status")=="ok" and data.get("database_backend")=="postgres_pilot" and
            data.get("subscription_usd")==300 and data.get("live_payment_enabled") is False)
        insights=await checked_get(client,host,"/growth-director/insights")
        print("VAYRAI_RELEASE_ORIGIN host="+host+" health_http="+str(r.status_code)+
            " expected_pilot="+str(ok).lower()+" insights_http="+str(insights.status_code),flush=True)
    except Exception as exc:
        print("VAYRAI_RELEASE_ORIGIN host="+host+" failed="+type(exc).__name__,flush=True)

def database_check():
    try:
        with staging_db() as c:
            role=c.execute("SELECT current_user").fetchone()[0]
            limited=role=="vayrai_runtime_app"
            n=c.execute("SELECT count(*) FROM tenants").fetchone()[0]
            receipts=c.execute("SELECT count(*) FROM payment_receipts").fetchone()[0]
            articles=len(growth_director.site_articles(c))
            print("VAYRAI_RELEASE_DB restricted_runtime_role="+str(limited).lower()+
                " tenants="+str(n)+" receipts="+str(receipts)+" first_party_articles="+str(articles),flush=True)
    except Exception:
        print("VAYRAI_RELEASE_DB check_failed",flush=True)

async def run(site,plan_valid):
    if (os.getenv("VAYRAI_DATABASE_BACKEND")!="postgres_pilot" or
            os.getenv("APP_ENV")!="production" or os.getenv("BILLING_CHECKOUT_ENABLED")!="false"):
        return
    # This task runs after startup and never holds up the serving process.
    await asyncio.sleep(4)
    await asyncio.to_thread(database_check)
    async with httpx.AsyncClient(timeout=12,follow_redirects=False,trust_env=False) as client:
        await asyncio.gather(*(site_check(client,host) for host in HOSTS))
    await paypal_preflight.run(os.getenv("PAYPAL_MODE",""),site,plan_valid)
