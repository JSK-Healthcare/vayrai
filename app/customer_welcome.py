"""Send the owner-requested one-time welcome to the existing authorised customer mailbox."""
import asyncio
from . import pilot_access,commercial_growth
KEY="jsk:professional:branded-welcome:20261213:v1"
async def send_once(db,issue_link,smtp_configured):
    await asyncio.sleep(8)
    try:
        from . import branded_mail
        if not branded_mail.self_check():return
        print("VAYRAI_WELCOME brand_mime_test=passed",flush=True)
        if not smtp_configured():
            print("VAYRAI_WELCOME smtp_unavailable",flush=True);return
        with db() as c:
            if not pilot_access.eligible(c,pilot_access.ID):
                print("VAYRAI_WELCOME entitlement_unavailable",flush=True);return
            if not commercial_growth.reserve_once(c,KEY):return
        accepted=await asyncio.to_thread(issue_link,pilot_access.ID)
        with db() as c:
            c.execute("INSERT INTO counters(key,count) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET count=excluded.count",(KEY+":smtp-result",1 if accepted else -1))
        print("VAYRAI_WELCOME smtp_accepted="+str(bool(accepted)).lower()+" billing_writes=0",flush=True)
    except Exception as exc:
        print("VAYRAI_WELCOME error="+type(exc).__name__,flush=True)
