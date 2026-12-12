"""First-party commercial operations. No cold outreach, ad spend or external posting."""
import json
import hashlib
import os
from datetime import datetime, timedelta, timezone
from . import growth_director, model_router

def flag(key):
    return os.getenv(key,"false").lower()=="true"

def snapshot(c, include_referrals=True):
    counts={r[0]:int(r[1]) for r in c.execute("SELECT status,COUNT(*) FROM tenants GROUP BY status")}
    receipts=c.execute("SELECT COUNT(*),COALESCE(SUM(amount_cents),0) FROM payment_receipts").fetchone()
    active=c.execute("SELECT COUNT(*) FROM tenants t WHERE status='active' AND paused=0 AND paid_until>? AND EXISTS (SELECT 1 FROM payment_receipts p WHERE p.tenant_id=t.id)",(datetime.now(timezone.utc).isoformat(),)).fetchone()[0]
    onboarding=c.execute("SELECT COUNT(*) FROM tenants t WHERE status='active' AND portal_token_hash IS NOT NULL AND EXISTS (SELECT 1 FROM payment_receipts p WHERE p.tenant_id=t.id)").fetchone()[0]
    referrals=0
    if include_referrals:
        for r in c.execute("SELECT checkout_consent FROM tenants WHERE checkout_consent IS NOT NULL"):
            try:
                if json.loads(r[0]).get("referral_source")=="community": referrals+=1
            except (ValueError,TypeError,AttributeError): pass
    return {"account_status":counts,"verified_active_accounts":int(active),
        "estimated_mrr_usd":int(active)*300,"gross_receipts_usd":int(receipts[1])/100,
        "receipt_count":int(receipts[0]),"paid_portal_tokens_issued":int(onboarding),
        "referral_checkouts":referrals,
        "draft_count":int(c.execute("SELECT COUNT(*) FROM growth_director_drafts").fetchone()[0]),
        "published_articles":len(growth_director.site_articles(c)),
        "service_reminders_attempted":int(c.execute("SELECT COUNT(*) FROM counters WHERE key LIKE 'commercial:renewal:%'").fetchone()[0])}

def reserve_once(c,key):
    c.execute("BEGIN IMMEDIATE")
    try:
        if c.execute("SELECT 1 FROM counters WHERE key=?",(key,)).fetchone():
            c.execute("COMMIT")
            return False
        c.execute("INSERT INTO counters(key,count) VALUES(?,1)",(key,))
        c.execute("COMMIT")
        return True
    except Exception:
        c.execute("ROLLBACK")
        raise

async def daily(db,send_mail,site):
    if not flag("COMMERCIAL_GROWTH_ENABLED") or not growth_director.enabled():
        return {"enabled":False}
    now=datetime.now(timezone.utc)
    day=now.date().isoformat()
    with db() as c:
        result=growth_director.cycle(c)
        ai_attempt=flag("COMMERCIAL_AI_DRAFTS_ENABLED") and model_router.available() and reserve_once(c,"commercial:ai:"+day)
    generated=False
    if ai_attempt:
        try:
            # Only fixed public brand context, no customer data or paid model fallback.
            out=await model_router.run(db,"marketing",{"channel":"linkedin","topic":"free assessment"},consent=True)
            with db() as c:
                c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",
                    (day+":ai_review",day,"ai_review","AI campaign concept — review required",json.dumps(out,ensure_ascii=False),"awaiting_review"))
            generated=True
        except (ValueError,RuntimeError,TypeError,KeyError):
            pass
    reminders=0
    if flag("COMMERCIAL_SERVICE_REMINDERS_ENABLED"):
        # Contractual service notice only, never a prospect or marketing list.
        # Never retry an ambiguous SMTP attempt or send more than once per paid period.
        with db() as c:
            rows=c.execute("SELECT id,email,paid_until FROM tenants t WHERE status='active' AND paused=0 AND paid_until>? AND paid_until<=? AND EXISTS (SELECT 1 FROM payment_receipts p WHERE p.tenant_id=t.id) ORDER BY paid_until LIMIT 10",
                (now.isoformat(),(now+timedelta(days=3)).isoformat())).fetchall()
        for row in rows:
            key="commercial:renewal:"+hashlib.sha256((row["id"]+":"+row["paid_until"]).encode()).hexdigest()
            with db() as c:
                if not reserve_once(c,key):continue
            import asyncio
            accepted=await asyncio.to_thread(send_mail,row["email"],"VAYRAI subscription service reminder",
                "Your current paid access period is approaching its end. Your subscription is USD 300 monthly until cancelled. Review or cancel upcoming automatic payments in your PayPal account: https://www.paypal.com/myaccount/autopay/ . For account assistance visit "+site+"/portal/access or contact support@vayrai.com. This is an account service notice, not a promotional message.")
            reminders+=int(bool(accepted))
    return {"enabled":True,"daily_draft_created":result.get("generated",False),"ai_draft_created":generated,"service_reminders_accepted":reminders}
