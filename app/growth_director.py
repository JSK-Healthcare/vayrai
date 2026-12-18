"""VAYRAI Growth Director: first-party, evidence-led, draft-only growth operations.

One independent VAYRAI growth cycle per UTC day. Never posts to social media,
emails prospects, buys ads, changes prices, grants entitlements or calls paid AI.
The public page is a truthful demonstration of generated planning, not proof of
outbound distribution or acquired subscribers.
"""
import json
import os
from datetime import datetime, timezone

ROLES = (
    ("intelligence", "Market Intelligence", "Choose a testable audience and customer problem"),
    ("seo", "SEO Strategist", "Prepare an original search-first educational asset"),
    ("editorial", "Content Creator", "Draft value-led copy with a real VAYRAI call to action"),
    ("social", "Social Strategist", "Adapt an approved message to each authorised channel"),
    ("conversion", "Conversion Analyst", "Review assessment-to-subscription friction"),
    ("lifecycle", "Customer Success", "Design permission-based onboarding and retention"),
    ("analytics", "Growth Analyst", "Compare verified signals with the prior cycle"),
    ("director", "Growth Director", "Prioritise the next experiment and check safeguards"),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS growth_director_cycles(
  run_day TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  status TEXT NOT NULL,
  audience TEXT NOT NULL,
  topic TEXT NOT NULL,
  metrics_json TEXT NOT NULL,
  recommendations_json TEXT NOT NULL,
  outbound_actions INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS growth_director_drafts(
  id TEXT PRIMARY KEY,
  run_day TEXT NOT NULL REFERENCES growth_director_cycles(run_day),
  channel TEXT NOT NULL,
  headline TEXT NOT NULL,
  body TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'awaiting_review',
  published_at TEXT,
  UNIQUE(run_day,channel)
);
"""

def timestamp():
    return datetime.now(timezone.utc).isoformat()

def enabled():
    return os.getenv("GROWTH_DIRECTOR_ENABLED", "false").lower() == "true" and os.getenv("GROWTH_DIRECTOR_PAUSED", "false").lower() != "true"

def initialize(conn):
    conn.executescript(SCHEMA)

def facts(conn):
    # First-party signals only. These are operational counts, not attributed
    # traffic, market share, verified audience demographics or forecasts.
    audit_count = conn.execute("SELECT COUNT(*) FROM audit_requests").fetchone()[0]
    paid_count = conn.execute("SELECT COUNT(DISTINCT tenant_id) FROM payment_receipts").fetchone()[0]
    total_usd = conn.execute("SELECT COALESCE(SUM(amount_cents),0) FROM payment_receipts").fetchone()[0] / 100
    opted_in = conn.execute("SELECT COUNT(*) FROM audit_requests WHERE consent=1").fetchone()[0]
    return {"recorded_audit_requests":int(audit_count), "recorded_paying_accounts":int(paid_count),
            "verified_receipts_gross_usd":round(total_usd,2), "consented_assessment_requests":int(opted_in)}

def plan(day, data):
    from . import editorial
    drafts = editorial.drafts(day)
    topic = drafts[0][1]
    audience = "US-focused small service businesses (hypothesis; not a verified audience)"
    if data["recorded_audit_requests"] < 10:
        priority = "Improve the clarity and usefulness of the free assessment before making traffic or conversion claims."
    elif data["recorded_paying_accounts"] == 0:
        priority = "Review the assessment-to-subscription journey and validate onboarding before scaling acquisition."
    else:
        priority = "Review consented assessment requests, verified payments and subscriber retention; test one change at a time."
    recommendations = [
        {"agent": "intelligence", "task": "Validate the target audience with documented research; no prospect list or scraping"},
        {"agent": "seo", "task": "Develop a helpful search article based on the daily topic; check sources and avoid mass-generated pages"},
        {"agent": "editorial", "task": "Prepare an original blog article, a short demonstration script and channel captions"},
        {"agent": "social", "task": "Prepare LinkedIn, YouTube and short-video variants for approved accounts"},
        {"agent": "conversion", "task": "Assess the free-assessment experience and simplify the next legitimate step"},
        {"agent": "lifecycle", "task": "Draft a helpful opted-in onboarding message and an opt-out-safe follow-up"},
        {"agent": "analytics", "task": "Collect only real, consented first-party engagement and verified subscription outcomes"},
        {"agent": "director", "task": priority},
    ]
    return audience, topic, recommendations, drafts

def cycle(conn, run_day=None):
    if not enabled():
        return {"active":False, "reason":"Growth Director is disabled or paused", "generated":False, "outbound_actions":0}
    day = run_day or datetime.now(timezone.utc).date().isoformat()
    # Ensure the idempotent daily run is bounded; never accept an arbitrary date
    # from a public requester.
    if day != datetime.now(timezone.utc).date().isoformat():
        raise ValueError("Only current UTC day may be generated")
    conn.execute("BEGIN IMMEDIATE")
    try:
        existing = conn.execute("SELECT run_day FROM growth_director_cycles WHERE run_day=?", (day,)).fetchone()
        if existing:
            conn.execute("COMMIT")
            return {"active":True, "generated":False, "run_day":day, "outbound_actions":0}
        data = facts(conn)
        audience, topic, recommendations, drafts = plan(day,data)
        now = timestamp()
        conn.execute("INSERT INTO growth_director_cycles(run_day,created_at,status,audience,topic,metrics_json,recommendations_json,outbound_actions) VALUES(?,?,?,?,?,?,?,0)",
                     (day,now,"draft_ready",audience,topic,json.dumps(data),json.dumps(recommendations)))
        for channel, headline, body in drafts:
            conn.execute("INSERT INTO growth_director_drafts(id,run_day,channel,headline,body) VALUES(?,?,?,?,?)",
                         (day+":"+channel,day,channel,headline,body))
        conn.execute("COMMIT")
        return {"active":True,"generated":True,"run_day":day,"drafts":len(drafts),"outbound_actions":0}
    except Exception:
        conn.execute("ROLLBACK")
        raise

def site_publishing_enabled():
    """VAYRAI may distribute its own, factual educational copy on its own site."""
    return enabled() and os.getenv("GROWTH_DIRECTOR_SITE_PUBLISH_ENABLED", "false").lower() == "true"


def site_articles(conn):
    if not site_publishing_enabled():
        return []
    rows=conn.execute("""SELECT c.run_day,c.topic,d.headline,d.body
          FROM growth_director_cycles c
          JOIN growth_director_drafts d ON d.run_day=c.run_day AND d.channel='website'
          ORDER BY c.run_day DESC LIMIT 30""").fetchall()
    results=[]
    seen=set()
    for row in rows:
        # The internal draft contains editorial annotations; never publish
        # those annotations as part of the customer-facing article.
        body=row["body"].split(" VAYRAI offers a free preliminary",1)[0].strip()
        if len(body)<80 or row['headline'] in seen:
            continue
        seen.add(row['headline'])
        results.append({"day":row["run_day"],"headline":row["headline"],
                        "body":body,"link":"/growth-director/insights/"+row["run_day"]})
    return results


def distribution_status(conn):
    social = ("LinkedIn","Facebook","Bluesky")
    from . import publishing
    rows = conn.execute("SELECT COUNT(*) FROM growth_director_drafts WHERE state='awaiting_review'").fetchone()
    return {"website":{"enabled":site_publishing_enabled(),
                        "articles":len(site_articles(conn))},
            "social":{"queue_enabled":publishing.enabled(),
                      "channels":{name.lower():bool(publishing.target(name.lower())) for name in social}},
            "drafts_awaiting_review":int(rows[0]),
            "outbound_spend_usd":0,
            "unsolicited_messages":0}


def snapshot(conn):
    latest = conn.execute("SELECT * FROM growth_director_cycles ORDER BY run_day DESC LIMIT 1").fetchone()
    if not latest:
        return {"enabled":enabled(),"run_day":None,"metrics":None,"agents":[],
                "drafts":[],"outbound_actions":0,"mode":"draft_only"}
    drafts = conn.execute("SELECT channel,headline,body,state FROM growth_director_drafts WHERE run_day=? AND channel<>'ai_review' AND channel NOT LIKE 'os_%' ORDER BY channel",(latest["run_day"],)).fetchall()
    return {"enabled":enabled(),"run_day":latest["run_day"],"generated_at":latest["created_at"],
            "audience":latest["audience"],"topic":latest["topic"],"metrics":json.loads(latest["metrics_json"]),
            "agents":json.loads(latest["recommendations_json"]),
            "drafts":[dict(d) for d in drafts],"outbound_actions":latest["outbound_actions"],
            "mode":"draft_only"}
