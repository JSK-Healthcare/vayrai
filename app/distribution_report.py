"""Private operational evidence. No provider actions or identifiers."""
from datetime import timedelta
import json
import os
from . import (brand_media, customer_success, editorial, ga4_public, growth,
               network_identity, posthog_analytics, publishing, tenant_social,
               tenant_social_extra, youtube_identity)


def channels():
    """Read local capabilities only. Never infer provider approval from config."""
    return {
        "TikTok": network_identity.tiktok_status(),
        "LinkedIn": ("Company connection available" if tenant_social_extra.li_ready()
                     else "Check API approval, client settings and company authorisation"),
        "YouTube": ("Read-only connection available" if youtube_identity.ready()
                    else "Read-only verification unavailable for public accounts"),
        "Meta": ("Page connection available" if tenant_social.configured()
                 else "Check developer verification, app settings and Page permissions"),
        "PostHog": ("Configured, verify event receipt" if posthog_analytics.configured()
                    else "Check project settings and privacy review"),
        "Google Analytics": ("Tag configured, verify consented events" if ga4_public.measurement_id()
                             else "Public tag disabled or unavailable"),
    }


def snapshot(c, now):
    day = now.date().isoformat()
    def read(fn):
        # Keep the rest of the owner dashboard available if one measurement is offline.
        try:
            return fn()
        except Exception:
            return None

    def creative():
        row = c.execute("SELECT body FROM growth_director_drafts WHERE run_day=? AND channel='os_nextgen'",
                        (day,)).fetchone()
        if not row:
            return None
        records = json.loads(row[0])["social"]
        items = {x["platform"]:x for x in records if x["platform"] in editorial.CHANNELS and x.get("caption")}
        return {"variants":len(items), "flagged":sum(bool(x.get("review_flags")) for x in items.values()),
                "reviewed":sum("review_flags" in x for x in items.values())}

    def payment():
        row = c.execute("""SELECT COUNT(DISTINCT t.id) FROM tenants t
            JOIN payment_receipts p ON p.tenant_id=t.id
            WHERE p.amount_cents=30000 AND t.plan='professional' AND t.status='active'
            AND t.paused=0 AND t.paid_until>? AND t.subscription_id IS NOT NULL
            AND t.subscription_id<>''""",(now.isoformat(),)).fetchone()
        return int(row[0])

    def traffic():
        return int(c.execute("""SELECT COUNT(*) FROM growth_events
            WHERE event_name='landing_view' AND experiment=? AND created_at>=? AND created_at<=?""",
            (growth.EXPERIMENT,(now-timedelta(days=30)).isoformat(),now.isoformat())).fetchone()[0])

    def assets():
        folder = brand_media.root()/day
        return [k for k, f in (("png","campaign.png"),("mp4","campaign.mp4"),("zip","creative-pack.zip"))
                if (folder/f).is_file() and (folder/f).stat().st_size>0]

    return {"day":day, "creative":read(creative), "assets":read(assets),
            "traffic":read(traffic), "sources":read(lambda:customer_success.sources(c,now)),
            "paid_evidence":read(payment), "channels":read(channels),
            "delivery":read(lambda:publishing.delivery_counts(c,day)),
            "worker_configured":bool(os.getenv("PUBLISH_WORKER_SECRET") and len(os.environ["PUBLISH_WORKER_SECRET"])>=32),
            "publishing_switch":publishing.enabled(),
            "targets":[ch for ch in editorial.CHANNELS if publishing.target(ch)]}


def describe(s):
    creative, delivery = s["creative"], s["delivery"]
    lines = []
    if creative is None:
        lines.append("No channel draft batch verified today.")
    else:
        lines.append(f"{creative['variants']} channel drafts today, {creative['reviewed']} checked for copy issues, "
                     f"{creative['flagged']} flagged. Human approval still required.")
    if s["assets"] is not None:
        lines.append("Owner downloads available today — " + (", ".join(s["assets"]).upper() or "none"))
    lines.append("Brand publishing switch " + ("on" if s["publishing_switch"] else "off") +
                 ". Configured destinations — " + (", ".join(s["targets"]) or "none") + ".")
    if delivery is None:
        lines.append("Brand delivery records unavailable.")
    else:
        lines.append(f"Brand worker receipts today — {delivery['confirmed_today']}. "
                     f"Open queue — {delivery['queued']} waiting, {delivery['claimed']} in progress, "
                     f"{delivery['review']} needing reconciliation.")
    lines.append("Native schedules and posts made directly on social networks are excluded. Check native analytics for reach and clicks.")
    if s["traffic"] is not None:
        lines.append(f"First recorded homepage views from opted-in browsers over 30 days — {s['traffic']}.")
    if s["sources"]:
        lines.append("First recorded assessment source in 30 days, consenting browsers only")
        for item in s["sources"]:
            lines.append(f"{item['source']} — {item['entries']} entries, {item['completed']} completions, {item['plan_views']} subsequent plan views.")
    elif s["sources"] is None:
        lines.append("Assessment source measurement unavailable.")
    else:
        lines.append("No consented assessment entries in the last 30 days. Conversion rate unavailable.")
    if s["paid_evidence"] is not None:
        lines.append(f"Active Professional accounts with a USD 300 receipt and subscription reference — {s['paid_evidence']}. "
                     "Reconcile these with the payment provider before certifying a sale. No channel attribution.")
    else:
        lines.append("Professional receipt evidence unavailable.")
    lines.extend(k+" — "+v for k,v in (s["channels"] or {}).items())
    return lines
