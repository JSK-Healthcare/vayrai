"""First-party commercial operations. No cold outreach, ad spend or external posting."""
import json
import hashlib
import os
from datetime import datetime, timedelta, timezone
from . import growth_director, model_router, free_generation, nurture
import httpx
import asyncio

def flag(key):
    return os.getenv(key,"false").lower()=="true"

REFERRAL_SOURCES=("community","assessment","insights","guide","campaign")
def referral_source(value):
    return value if value in REFERRAL_SOURCES else ""

def snapshot(c, include_referrals=True):
    counts={r[0]:int(r[1]) for r in c.execute("SELECT status,COUNT(*) FROM tenants GROUP BY status")}
    receipts=c.execute("SELECT COUNT(*),COALESCE(SUM(amount_cents),0) FROM payment_receipts").fetchone()
    active=c.execute("SELECT COUNT(*) FROM tenants t WHERE status='active' AND paused=0 AND paid_until>? AND EXISTS (SELECT 1 FROM payment_receipts p WHERE p.tenant_id=t.id)",(datetime.now(timezone.utc).isoformat(),)).fetchone()[0]
    onboarding=c.execute("SELECT COUNT(*) FROM tenants t WHERE status='active' AND portal_token_hash IS NOT NULL AND EXISTS (SELECT 1 FROM payment_receipts p WHERE p.tenant_id=t.id)").fetchone()[0]
    sources={key:{"checkouts":0,"paid_accounts":0} for key in REFERRAL_SOURCES+("direct_or_unknown",)}
    if include_referrals:
        for r in c.execute("SELECT checkout_consent, CASE WHEN EXISTS (SELECT 1 FROM payment_receipts p WHERE p.tenant_id=t.id) THEN 1 ELSE 0 END FROM tenants t WHERE checkout_consent IS NOT NULL AND status<>'complimentary'"):
            try:
                key=referral_source(json.loads(r[0]).get("referral_source")) or "direct_or_unknown"
            except (ValueError,TypeError,AttributeError):
                key="direct_or_unknown"
            sources[key]["checkouts"]+=1
            sources[key]["paid_accounts"]+=int(r[1])
    return {"account_status":counts,"verified_active_accounts":int(active),
        "estimated_mrr_usd":int(active)*300,"gross_receipts_usd":int(receipts[1])/100,
        "receipt_count":int(receipts[0]),"paid_portal_tokens_issued":int(onboarding),
        "referral_checkouts":sources["community"]["checkouts"],"source_breakdown":sources,
        "verified_notifications":int(c.execute("SELECT COUNT(*) FROM webhook_events").fetchone()[0]),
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
    # Separate strictly free, public-brand-only route. No customer records.
    strict_free=flag("COMMERCIAL_BRAND_FREE_AI_ENABLED") and flag("MODEL_OPENROUTER_FREE_VERIFIED") and flag("MODEL_OPENROUTER_TERMS_REVIEWED") and bool(os.getenv("OPENROUTER_API_KEY"))
    provider_ready=strict_free or model_router.available()
    with db() as c:
        result=growth_director.cycle(c)
        ai_attempt=flag("COMMERCIAL_AI_DRAFTS_ENABLED") and provider_ready and reserve_once(c,"commercial:ai:"+day)
    generated=False
    model_status="not_requested" if not flag("COMMERCIAL_AI_DRAFTS_ENABLED") else ("attempted" if ai_attempt else ("daily_attempt_reserved" if provider_ready else "no_approved_provider_available"))
    if ai_attempt:
        try:
            # Only fixed public brand context, no customer data or paid model fallback.
            if strict_free:
                async with httpx.AsyncClient(timeout=httpx.Timeout(35,connect=5),follow_redirects=False,trust_env=False) as client:
                    out=await free_generation.generate(client,"marketing",{"channel":"linkedin","topic":"free assessment"})
                if out.get("result")!="passed_zero_cost_structured_output":raise ValueError("Unverified free output")
            else:
                out=await model_router.run(db,"marketing",{"channel":"linkedin","topic":"free assessment"},consent=True)
            with db() as c:
                c.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body,state) VALUES(?,?,?,?,?,?)",
                    (day+":ai_review",day,"ai_review","AI campaign concept — review required",json.dumps(out,ensure_ascii=False),"awaiting_review"))
            generated=True
            model_status="generated"
        except (httpx.HTTPError,ValueError,RuntimeError,TypeError,KeyError) as exc:
            model_status=free_generation.safe_error(exc) if strict_free else "provider_or_quota_unavailable"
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
            accepted=await asyncio.to_thread(send_mail,row["email"],"VAYRAI subscription service reminder",
                "Your current paid access period is approaching its end. Your subscription is USD 300 monthly until cancelled. Review or cancel upcoming automatic payments in your PayPal account: https://www.paypal.com/myaccount/autopay/ . For account assistance visit "+site+"/portal/access or contact support@vayrai.com. This is an account service notice, not a promotional message.")
            reminders+=int(bool(accepted))
    marketing_sent=0
    if newsletter_ready():
        with db() as c:
            due=nurture.due(c,limit=10)
            batch=bool(due) and reserve_once(c,"commercial:newsletter-batch:"+day)
        if batch:
            for contact in due:
                def send_one():
                    with db() as c:
                        return nurture.send_step(c,contact["email"],contact["step"],site,send_mail,os.environ["VAYRAI_MARKETING_ADDRESS"])
                try:
                    marketing_sent+=int(await asyncio.to_thread(send_one)=="sent")
                except (RuntimeError,ValueError):
                    print("VAYRAI_NEWSLETTER delivery_uncertain_or_unavailable",flush=True)
    return {"enabled":True,"daily_draft_created":result.get("generated",False),"ai_draft_created":generated,"ai_draft_status":model_status,"service_reminders_accepted":reminders,"opted_in_marketing_sent":marketing_sent}

def newsletter_ready():
    return (flag("COMMERCIAL_NEWSLETTER_ENABLED") and flag("PRIVACY_TERMS_APPROVED")
        and bool(os.getenv("VAYRAI_MARKETING_ADDRESS","").strip())
        and len(os.getenv("MARKETING_OPT_OUT_SECRET",""))>=32
        and all(os.getenv(k) for k in ("SMTP_HOST","SMTP_FROM","SMTP_USERNAME","SMTP_PASSWORD")))

