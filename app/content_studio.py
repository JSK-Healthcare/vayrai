"""VAYRAI Content Studio: private subscription-gated, approval-first editorial work.

No external publishing, posting, or simulated engagement. Scheduled entries are
calendar plans, not promises that social platforms have accepted a post.
"""
import json
import re
import uuid
from datetime import datetime, timezone, timedelta

PLATFORMS = ("linkedin","facebook","instagram","x","threads","tiktok","youtube","pinterest")
TONES = ("professional","warm","educational","confident")
MONTHLY_PREVIEW_LIMITS = {"starter":12,"growth":40}
SCHEMA = """
CREATE TABLE IF NOT EXISTS studio_posts (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL,
 platform TEXT NOT NULL, topic TEXT NOT NULL, audience TEXT NOT NULL,
 tone TEXT NOT NULL, caption TEXT NOT NULL, media_brief TEXT NOT NULL,
 state TEXT NOT NULL DEFAULT 'draft', scheduled_for TEXT, created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL, FOREIGN KEY(tenant_id) REFERENCES tenants(id));
CREATE INDEX IF NOT EXISTS idx_studio_tenant ON studio_posts(tenant_id, created_at);
CREATE TABLE IF NOT EXISTS studio_audit (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, post_id TEXT NOT NULL,
 event TEXT NOT NULL, at TEXT NOT NULL, FOREIGN KEY(tenant_id) REFERENCES tenants(id));
"""

def init(conn):
    conn.executescript(SCHEMA)

def utc():
    return datetime.now(timezone.utc)

def stamp():
    return utc().isoformat()

def _text(value, field, limit=140):
    if not isinstance(value,str) or not value.strip() or len(value)>limit:
        raise ValueError("Invalid "+field)
    if any(ord(ch)<32 and ch not in "\t" for ch in value):
        raise ValueError("Invalid "+field)
    return re.sub(r"\s+"," ",value).strip()

def _quota(conn, tenant):
    plan=tenant["plan"]
    limit=MONTHLY_PREVIEW_LIMITS.get(plan,0)
    if not limit: raise ValueError("Content Studio is not enabled for this plan")
    used=conn.execute("SELECT COUNT(*) FROM studio_posts WHERE tenant_id=? AND created_at>=?",
                      (tenant["id"], utc().strftime("%Y-%m-01"))).fetchone()[0]
    return {"used":used,"limit":limit,"remaining":max(0,limit-used)}

def _copy(platform, topic, audience, tone, facts):
    # Deliberately steer clear of testimonials, numerical promises and unverified claims.
    opening={"professional":"A practical idea for","warm":"Here's a useful way to think about",
             "educational":"A quick guide to","confident":"A smarter starting point for"}[tone]
    call_to_action={"linkedin":"What has worked for your team?",
                    "facebook":"What would you add to this checklist?",
                    "instagram":"Save this idea for your next planning session.",
                    "x":"What's your first step?","threads":"How would you approach it?",
                    "tiktok":"Share your next question in the comments.",
                    "youtube":"Explore the topic and tell us which questions matter most.",
                    "pinterest":"Save this checklist for later."}[platform]
    text=f"{opening} {topic}.\n\nFor {audience}, begin with a clear goal, check the facts, choose one measurable improvement, and review the outcome before expanding.\n\n"
    if facts: text+=f"Verified information supplied by your business: {facts}\n\n"
    text+=call_to_action
    media=f"Create an original {platform} graphic or short video: clear headline about {topic}, brand-safe typography, accessible contrast and captions. Verify all pictured products and claims. Use licensed assets only."
    if platform=="x" and len(text)>275:
        text=(f"{topic[:95]}: Set one clear goal, verify your facts, test one improvement, and review the result. {call_to_action}")[:275]
    return text,media

def create(conn, tenant, data):
    if not isinstance(data,dict):raise ValueError("Invalid draft")
    p=data.get("platform","")
    tone=data.get("tone","professional")
    if p not in PLATFORMS or tone not in TONES:raise ValueError("Unsupported platform or tone")
    topic=_text(data.get("topic",""),"topic",130)
    audience=_text(data.get("audience",""),"audience",125)
    facts=data.get("facts","")
    facts=_text(facts,"verified facts",400) if facts and isinstance(facts,str) else ""
    if data.get("facts") and not facts:raise ValueError("Invalid facts")
    quota=_quota(conn,tenant)
    if quota["remaining"]<1:raise ValueError("Monthly editorial draft limit reached")
    caption,media=_copy(p,topic,audience,tone,facts)
    id=uuid.uuid4().hex; t=stamp()
    conn.execute("INSERT INTO studio_posts(id,tenant_id,platform,topic,audience,tone,caption,media_brief,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                 (id,tenant["id"],p,topic,audience,tone,caption,media,t,t))
    conn.execute("INSERT INTO studio_audit VALUES(?,?,?,?,?)",
                 (uuid.uuid4().hex,tenant["id"],id,"draft_created",t))
    return id

def listing(conn,tenant):
    posts=conn.execute("SELECT id,platform,topic,audience,tone,caption,media_brief,state,scheduled_for,created_at FROM studio_posts WHERE tenant_id=? ORDER BY created_at DESC LIMIT 60",
                      (tenant["id"],)).fetchall()
    return {"quota":_quota(conn,tenant),"posts":[dict(r) for r in posts]}

def transition(conn,tenant,post_id,action,when=None):
    if not isinstance(post_id,str) or not re.fullmatch(r"[a-f0-9]{32}",post_id):
        raise ValueError("Unknown post")
    current=conn.execute("SELECT state FROM studio_posts WHERE id=? AND tenant_id=?",(post_id,tenant["id"])).fetchone()
    if not current:raise ValueError("Unknown post")
    if action=="approve" and current["state"]=="draft":
        state="approved"; scheduled=None
    elif action=="schedule" and current["state"]=="approved":
        # Approval creates a calendar reservation, not an outbound social publication.
        try:
            dt=datetime.fromisoformat(when.replace("Z","+00:00")) if isinstance(when,str) else None
            if not dt or not dt.tzinfo:raise ValueError()
            dt=dt.astimezone(timezone.utc)
        except (ValueError,TypeError,AttributeError):
            raise ValueError("Use an ISO-8601 date and timezone")
        if not utc()+timedelta(minutes=5)<dt<utc()+timedelta(days=91):
            raise ValueError("Schedule must be between 5 minutes and 90 days ahead")
        state="calendar_planned"; scheduled=dt.isoformat()
    elif action=="revert" and current["state"] in ("approved","calendar_planned"):
        state="draft";scheduled=None
    else:raise ValueError("Invalid review transition")
    t=stamp()
    conn.execute("UPDATE studio_posts SET state=?,scheduled_for=?,updated_at=? WHERE id=? AND tenant_id=?",
                 (state,scheduled,t,post_id,tenant["id"]))
    conn.execute("INSERT INTO studio_audit VALUES(?,?,?,?,?)",
                 (uuid.uuid4().hex,tenant["id"],post_id,action,t))
    return state
