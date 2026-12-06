"""VAYRAI Growth OS: bounded, private, draft-only specialist agents.

These agents prepare structured work from operator-provided information only.
No browsing, social posting, customer messages, spending, or model calls.
"""
import json
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_playbooks (
 id TEXT PRIMARY KEY, business TEXT NOT NULL, website TEXT NOT NULL DEFAULT '',
 audience TEXT NOT NULL, objective TEXT NOT NULL, channels_json TEXT NOT NULL,
 state TEXT NOT NULL DEFAULT 'queued', report_json TEXT,
 quality_json TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_agent_playbooks_state ON agent_playbooks(state, created_at);
"""

ROLES = (
 ("market_research", "Market Intelligence", "Build a research brief and evidence checklist", "strategy"),
 ("audience", "Audience & Positioning", "Define buyer questions and value propositions", "strategy"),
 ("search", "SEO Opportunity", "Prepare technical SEO and topic audit checklist", "organic"),
 ("content", "Content Studio", "Draft educational content angles and review criteria", "organic"),
 ("social", "Social Campaign Planner", "Create platform-specific, approval-ready post ideas", "social"),
 ("lead", "Lead Qualification", "Design consensual lead routing and escalation rules", "sales"),
 ("conversion", "Conversion Optimiser", "Suggest measurable funnel experiments", "conversion"),
 ("retention", "Lifecycle & Retention", "Design customer check-ins without unsolicited contact", "retention"),
 ("governance", "Safety & Brand Guardian", "Review evidence, privacy, claims and approvals", "governance"),
)
CHANNELS = ("website", "seo", "linkedin", "facebook", "instagram", "x", "tiktok", "youtube", "threads", "pinterest", "email")
OBJECTIVES = ("lead_capture", "qualified_enquiries", "bookings", "content_visibility", "retention")


def roles():
    return [{"id":r[0], "name":r[1], "description":r[2], "track":r[3], "mode":"draft_only"} for r in ROLES]


def validate_context(data):
    if not isinstance(data, dict):
        raise ValueError("Invalid request")
    business=data.get("business", "")
    audience=data.get("audience", "")
    objective=data.get("objective", "lead_capture")
    website=data.get("website", "")
    channels=data.get("channels", ["website"])
    for label,value,length in [("business",business,100),("audience",audience,220)]:
        if not isinstance(value,str) or not value.strip() or len(value)>length or any(c in value for c in "\r\n\x00"):
            raise ValueError("Invalid "+label)
    if not isinstance(website,str) or len(website)>300:
        raise ValueError("Invalid website")
    if website:
        u=urlparse(website)
        if u.scheme!="https" or not u.hostname or u.username or u.password:
            raise ValueError("Website must be an HTTPS URL")
    if objective not in OBJECTIVES:
        raise ValueError("Unknown objective")
    if not isinstance(channels,list) or not channels or len(channels)>6 or len(set(map(str,channels)))!=len(channels) or any(c not in CHANNELS for c in channels):
        raise ValueError("Select up to six supported channels")
    return {"business":business.strip(),"audience":audience.strip(),"objective":objective,"website":website,"channels":channels}


def initialise(conn):
    conn.executescript(SCHEMA)


def create_request(conn,data):
    """Create a private draft request; the caller verifies global safety gates."""
    from . import autonomy
    payload=validate_context(data)
    today=datetime.now(timezone.utc).date().isoformat()
    n=conn.execute("SELECT COUNT(*) FROM agent_playbooks WHERE created_at>=?",(today,)).fetchone()[0]
    if n>=10:
        raise ValueError("Daily planning limit reached")
    playbook_id=uuid.uuid4().hex
    now=datetime.now(timezone.utc).isoformat()
    conn.execute("INSERT INTO agent_playbooks(id,business,website,audience,objective,channels_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
                 (playbook_id,payload["business"],payload["website"],payload["audience"],payload["objective"],json.dumps(payload["channels"]),now,now))
    autonomy.enqueue(conn,"draft_agent_playbook",{"playbook_id":playbook_id},"agent-playbook:"+playbook_id)
    return playbook_id


def _tasks(role, c):
    objective=c["objective"].replace("_"," ")
    audience=c["audience"]
    channels=", ".join(c["channels"])
    plans={
      "market_research":[
        "Validate audience demand with authorised market research before drawing conclusions",
        "Collect source URLs, publication dates and geographical relevance for review",
        "Document three direct competitors only after verifying them"],
      "audience":[
        "Draft customer questions and buying objections for "+audience,
        "Write one factual positioning statement for human approval",
        "Verify the offer, geography, language and actual service availability"],
      "search":[
        "Check crawling, indexing, page titles and mobile performance with authorised tools",
        "Prepare a topic map aligned with "+objective,
        "Prioritise technical fixes only after reviewing verified performance data"],
      "content":[
        "Outline a helpful comparison or buyer guide; no fabricated results or testimonials",
        "Draft an FAQ based on verified customer questions and approved product facts",
        "Create a two-week editorial calendar for human sign-off"],
      "social":[
        "Plan native creative concepts for "+channels,
        "Write draft captions with accessible alt-text proposals and source checks",
        "Review platform rules, permissions and the brand account before scheduling anything"],
      "lead":[
        "Draft consent-first intake fields and a clear qualification rubric",
        "Create routing rules for legitimate enquiries and human escalation",
        "Design duplicate detection and opt-out / suppression handling"],
      "conversion":[
        "Map the landing-page journey from visit to approved enquiry",
        "Propose one measurable test without assuming a baseline",
        "Require sample-size and attribution checks before making performance claims"],
      "retention":[
        "Draft post-onboarding check-ins only for customers who opted in",
        "Plan service-health questions and renewal support for human review",
        "Provide unsubscribe, retention and deletion checks"],
      "governance":[
        "Check proposed claims against verified evidence and business facts",
        "Review personal-data minimisation, consent, copyright and platform terms",
        "Require human approval before any external publication, outreach or spend"],
    }
    return plans[role]


def generate(conn, playbook_id):
    record=conn.execute("SELECT * FROM agent_playbooks WHERE id=?",(playbook_id,)).fetchone()
    if not record:
        raise ValueError("Unknown playbook")
    if record["state"] in ("awaiting_review","quality_review"):
        return "already_drafted"
    if record["state"]!="queued":
        raise ValueError("Playbook not queued")
    c={"audience":record["audience"],"business":record["business"],"objective":record["objective"],"channels":json.loads(record["channels_json"])}
    sections=[]
    for role,name,description,track in ROLES:
        sections.append({"agent":role,"name":name,"track":track,"status":"draft","actions":_tasks(role,c),
                         "evidence":"Owner-provided context only; external research not performed"})
    report={"version":"v6-preview","business":record["business"],"objective":record["objective"],"channels":c["channels"],
            "sections":sections,"status":"awaiting_human_review",
            "limitations":"Structured planning draft only. No live research, autonomous posting, CRM integration, outreach or paid advertising.",
            "requires_approval":["any factual claim","customer communications","social posting","account access","new software costs","paid advertising"]}
    conn.execute("UPDATE agent_playbooks SET report_json=?,state=?,updated_at=? WHERE id=? AND state=?",
                 (json.dumps(report,ensure_ascii=False),"quality_review",datetime.now(timezone.utc).isoformat(),playbook_id,"queued"))
    from . import autonomy
    autonomy.enqueue(conn,"review_agent_playbook",{"playbook_id":playbook_id},"agent-review:"+playbook_id)
    return "draft_created"


def review(conn, playbook_id):
    row=conn.execute("SELECT state,report_json FROM agent_playbooks WHERE id=?",(playbook_id,)).fetchone()
    if not row: raise ValueError("Playbook not found")
    if row["state"]=="awaiting_review": return "already_reviewed"
    if row["state"]!="quality_review" or not row["report_json"]:
        raise ValueError("Playbook draft missing")
    obj=json.loads(row["report_json"])
    issues=[]
    if len(obj.get("sections",[]))!=len(ROLES):issues.append("Agent section count mismatch")
    if any("evidence" not in s or "actions" not in s for s in obj.get("sections",[])):
        issues.append("Missing evidence notices")
    if obj.get("status")!="awaiting_human_review":issues.append("Missing approval gate")
    result={"passed":not issues,"issues":issues,"outbound_actions":0,"review_required":True}
    conn.execute("UPDATE agent_playbooks SET quality_json=?,state=?,updated_at=? WHERE id=?",
                 (json.dumps(result),"awaiting_review" if not issues else "review_required",datetime.now(timezone.utc).isoformat(),playbook_id))
    return "awaiting_review" if not issues else "review_required"


def status(conn,playbook_id):
    row=conn.execute("SELECT id,business,objective,state,report_json,quality_json,created_at FROM agent_playbooks WHERE id=?",(playbook_id,)).fetchone()
    if not row: raise ValueError("Playbook not found")
    return {"id":row["id"],"business":row["business"],"objective":row["objective"],"state":row["state"],
            "report":json.loads(row["report_json"]) if row["report_json"] else None,
            "quality":json.loads(row["quality_json"]) if row["quality_json"] else None,
            "created_at":row["created_at"]}


def snapshot(conn):
    return {row["state"]:row["n"] for row in conn.execute("SELECT state,COUNT(*) n FROM agent_playbooks GROUP BY state")}
