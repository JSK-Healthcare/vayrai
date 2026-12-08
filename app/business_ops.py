"""Tenant operations: evidence-based lead triage, approved FAQ responses,
booking requests and recorded campaign outcomes. No outbound delivery or claims
of external conversions. Model calls never receive customer records here.
"""
import json,re,uuid
from datetime import datetime,timezone,timedelta
from decimal import Decimal,InvalidOperation
from . import nexus_intelligence,model_router,workforce,autonomy
from cryptography.fernet import InvalidToken
SCHEMA="""CREATE TABLE IF NOT EXISTS ops_lead_queue(
 tenant TEXT NOT NULL, lead_id TEXT NOT NULL, state TEXT NOT NULL, category TEXT NOT NULL,
 updated TEXT NOT NULL, PRIMARY KEY(tenant,lead_id));
CREATE TABLE IF NOT EXISTS ops_faq(
 tenant TEXT NOT NULL, category TEXT NOT NULL, ciphertext BLOB NOT NULL, updated TEXT NOT NULL, PRIMARY KEY(tenant,category));
CREATE TABLE IF NOT EXISTS ops_campaign_outcomes(
 tenant TEXT NOT NULL, post_id TEXT NOT NULL, week TEXT NOT NULL, ciphertext BLOB NOT NULL,
 PRIMARY KEY(tenant,post_id,week));
CREATE TABLE IF NOT EXISTS ops_review_runs(
 tenant TEXT NOT NULL, day TEXT NOT NULL, ciphertext BLOB NOT NULL,PRIMARY KEY(tenant,day));"""
CATEGORIES={"booking":"Appointment enquiry","pricing":"Pricing enquiry","product":"Product or service enquiry","handoff":"Human assistance"}
STATES=("new","reviewed","contacted","closed","opted_out")
def stamp():return datetime.now(timezone.utc).isoformat()
def init(c):c.executescript(SCHEMA)
def ready():return model_router.flag("BUSINESS_OPS_ENABLED") and model_router.flag("PRIVACY_TERMS_APPROVED") and nexus_intelligence.knowledge_ready()
def eligible(c,tenant):return ready() and workforce.eligible(c,"tenant:"+tenant)
def require(c,tenant):
    if not eligible(c,tenant):raise ValueError("Business operations unavailable")
def encode(data):
    return nexus_intelligence.cipher().encrypt(json.dumps(data,ensure_ascii=False,separators=(",",":")).encode())
def decode(blob,tenant):
    try:
        data=json.loads(nexus_intelligence.cipher().decrypt(blob))
        if data["tenant"]!=tenant:raise ValueError()
        return data
    except (InvalidToken,ValueError,KeyError,TypeError):raise ValueError("Record integrity failed") from None
def category(question):
    # Explicit rules, not AI confidence or inferred intent. Unknown requires human review.
    q=question.casefold()
    if re.search(r"\b(unsubscribe|opt.out|stop contacting|do not contact)\b",q):return "handoff","opted_out"
    if re.search(r"\b(appointment|book|booking|availability)\b",q):return "booking","new"
    if re.search(r"\b(price|pricing|quote|cost|fees)\b",q):return "pricing","new"
    if re.search(r"\b(product|service|stock)\b",q):return "product","new"
    return "handoff","new"
def sync(c,tenant):
    require(c,tenant)
    rows=c.execute("""SELECT l.id,l.question FROM leads l WHERE l.tenant_id=? AND NOT EXISTS
      (SELECT 1 FROM ops_lead_queue q WHERE q.tenant=l.tenant_id AND q.lead_id=l.id)
      ORDER BY l.created_at LIMIT 50""",(tenant,)).fetchall()
    for r in rows:
        k,s=category(r["question"])
        c.execute("INSERT OR IGNORE INTO ops_lead_queue VALUES(?,?,?,?,?)",(tenant,r["id"],s,k,stamp()))
    return len(rows)
def transition(c,tenant,lead,state):
    require(c,tenant)
    row=c.execute("SELECT state FROM ops_lead_queue WHERE tenant=? AND lead_id=?",(tenant,lead)).fetchone()
    if not row or state not in STATES:raise ValueError("Unknown enquiry or state")
    allowed={"new":{"reviewed","opted_out","closed"},"reviewed":{"contacted","opted_out","closed"},"contacted":{"closed","opted_out"},"closed":{"opted_out"},"opted_out":set()}
    if state not in allowed[row["state"]]:raise ValueError("Invalid transition")
    if c.execute("UPDATE ops_lead_queue SET state=?,updated=? WHERE tenant=? AND lead_id=? AND state=?",(state,stamp(),tenant,lead,row["state"])).rowcount!=1:raise ValueError("Enquiry changed")
def save_faq(c,tenant,key,answer):
    require(c,tenant)
    if key not in CATEGORIES or not isinstance(answer,str) or not 1<=len(answer.strip())<=600:raise ValueError("Invalid approved answer")
    data=encode({"tenant":tenant,"category":key,"answer":answer.strip()})
    c.execute("INSERT INTO ops_faq VALUES(?,?,?,?) ON CONFLICT(tenant,category) DO UPDATE SET ciphertext=excluded.ciphertext,updated=excluded.updated",(tenant,key,data,stamp()))
def answer(c,tenant,key):
    require(c,tenant)
    if key not in CATEGORIES:raise ValueError("Invalid category")
    r=c.execute("SELECT ciphertext FROM ops_faq WHERE tenant=? AND category=?",(tenant,key)).fetchone()
    if not r:return "Please contact the business team to confirm the details. No appointment or price is confirmed."
    d=decode(r["ciphertext"],tenant)
    if d["category"]!=key:raise ValueError("Record integrity failed")
    return d["answer"]
def outcome(c,tenant,post,week,impressions,clicks,leads):
    from .growth_scorecard import check_week
    require(c,tenant)
    if not c.execute("SELECT 1 FROM studio_posts WHERE tenant_id=? AND id=?",(tenant,post)).fetchone():raise ValueError("Unknown campaign")
    week=check_week(week)
    vals=(impressions,clicks,leads)
    if any(type(x)!=int or x<0 or x>1000000000 for x in vals) or not leads<=clicks<=impressions:raise ValueError("Invalid counts")
    data=encode({"tenant":tenant,"post":post,"week":week,"impressions":impressions,"clicks":clicks,"leads":leads,"source":"subscriber_reported"})
    try:c.execute("INSERT INTO ops_campaign_outcomes VALUES(?,?,?,?)",(tenant,post,week,data))
    except Exception as e:
        import sqlite3
        if isinstance(e,sqlite3.IntegrityError):raise ValueError("Campaign period already recorded") from None
        raise
def snapshot(c,tenant):
    require(c,tenant)
    counts={s:0 for s in STATES}
    for r in c.execute("SELECT state,COUNT(*) n FROM ops_lead_queue WHERE tenant=? GROUP BY state",(tenant,)):counts[r["state"]]=r["n"]
    rows=[dict(r) for r in c.execute("""SELECT q.lead_id,q.state,q.category,q.updated,l.created_at
      FROM ops_lead_queue q JOIN leads l ON l.id=q.lead_id AND l.tenant_id=q.tenant
      WHERE q.tenant=? ORDER BY q.updated DESC LIMIT 50""",(tenant,))]
    posts=[dict(r) for r in c.execute("SELECT id,platform,topic,state,scheduled_for FROM studio_posts WHERE tenant_id=? ORDER BY created_at DESC LIMIT 40",(tenant,))]
    outcomes=[]
    for r in c.execute("SELECT post_id,week,ciphertext FROM ops_campaign_outcomes WHERE tenant=? ORDER BY week DESC LIMIT 100",(tenant,)):
        d=decode(r["ciphertext"],tenant)
        if d["post"]!=r["post_id"] or d["week"]!=r["week"]:raise ValueError("Record integrity failed")
        outcomes.append(d)
    return {"counts":counts,"leads":rows,"posts":posts,"outcomes":outcomes,"faq":[{"category":k,"answer":answer(c,tenant,k)} for k in CATEGORIES]}
def review_tick(c):
    """Daily per-tenant review, triggered by authorized worker; never sends a message."""
    if not ready() or not workforce.worker_ready(c) or not model_router.flag("BUSINESS_OPS_REVIEW_ENABLED"):return None
    today=stamp()[:10]
    rows=c.execute("""SELECT id FROM tenants t WHERE t.plan='professional' AND t.status IN ('active','cancelled') AND t.paused=0 AND t.paid_until>?
      AND NOT EXISTS(SELECT 1 FROM ops_review_runs r WHERE r.tenant=t.id AND r.day=?) ORDER BY id LIMIT 10""",(stamp(),today)).fetchall()
    for r in rows:
        tenant=r["id"]
        if not eligible(c,tenant):continue
        c.execute("BEGIN IMMEDIATE")
        try:
            if not eligible(c,tenant) or c.execute("SELECT 1 FROM ops_review_runs WHERE tenant=? AND day=?",(tenant,today)).fetchone():
                c.execute("ROLLBACK");continue
            new=sync(c,tenant);s=snapshot(c,tenant)
            data=encode({"tenant":tenant,"day":today,"new_triaged":new,"pending_review":s["counts"]["new"],"opted_out":s["counts"]["opted_out"],"external_actions":0})
            c.execute("INSERT INTO ops_review_runs VALUES(?,?,?)",(tenant,today,data))
            c.execute("COMMIT");return {"processed":True,"new_triaged":new}
        except Exception:c.execute("ROLLBACK");raise
    return None
def reviews(c,tenant):
    require(c,tenant)
    return [decode(r["ciphertext"],tenant) for r in c.execute("SELECT ciphertext FROM ops_review_runs WHERE tenant=? ORDER BY day DESC LIMIT 14",(tenant,))]
