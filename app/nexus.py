"""NEXUS: bounded business planning and private workspaces; no external execution."""
import json
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

AGENTS = (
 ("chief","Chief AI Coordinator","strategy","Define the objective, dependencies, owner and review sequence."),
 ("market","Market Intelligence","strategy","Gather verifiable market sources and date-stamped competitor evidence."),
 ("audience","Audience & Positioning","strategy","Identify buyer objections and draft a factual value proposition."),
 ("seo","SEO Opportunity","marketing","Prepare a search topic map and technical audit checklist."),
 ("content","Content Creator","marketing","Draft an article outline, CTA and two-week content plan."),
 ("social","Social Media","marketing","Prepare channel-native captions and approval checks."),
 ("creative","Creative Designer","marketing","Specify a branded graphic, alt text and asset rights."),
 ("video","Video Producer","marketing","Prepare a short video script, shots and captions; no rendered video."),
 ("sales","Sales & CRM","sales","Define qualification criteria, follow-up ownership and pipeline stages."),
 ("email","Email Marketing","sales","Draft an opt-in email sequence with unsubscribe requirements."),
 ("service","Customer Service","operations","Prepare FAQ answers and human escalation criteria."),
 ("retention","Customer Success","operations","Plan customer check-ins and service quality review."),
 ("conversion","Conversion Optimiser","analytics","Design one controlled conversion experiment and success metric."),
 ("analytics","Business Intelligence","analytics","Define actual measurements, sources and review intervals."),
 ("finance","Financial Intelligence","analytics","Prepare a revenue, cost and margin worksheet outline."),
 ("commerce","E-commerce","operations","Prepare product accuracy, inventory and checkout review steps."),
 ("software","Software & Integrations","operations","Draft integration requirements, test cases and rollback checks."),
 ("executive","Executive Assistant","operations","Prepare a prioritised agenda and owner assignments."),
 ("documents","Document Agent","operations","Draft a proposal or decision memo structure with evidence checks."),
 ("guardian","Compliance & Automation","governance","Verify claims, consent, credentials, spend and approval before execution."),
)
OBJECTIVES={"growth":("Grow qualified enquiries",("chief","market","audience","seo","content","social","sales","conversion","analytics","guardian")),
 "campaign":("Create a marketing campaign",("chief","audience","content","creative","video","social","email","analytics","guardian")),
 "operations":("Improve business operations",("chief","service","retention","commerce","software","executive","documents","analytics","guardian")),
 "profit":("Improve profitability",("chief","market","sales","finance","commerce","conversion","analytics","guardian"))}
DEMO_BUSINESSES={"retail":"Example retail store","services":"Example local services firm","consulting":"Example consultancy"}
STAGES=("new","qualified","proposal","won","lost")
TRIGGERS=("manual","new_lead","weekly_review")
ACTIONS=("prepare_campaign","review_leads","draft_report","review_service")
PLATFORMS=("linkedin","facebook","instagram","x","threads","tiktok","youtube","pinterest","bluesky","whatsapp")
SCHEMA="""
CREATE TABLE IF NOT EXISTS nexus_plans(
 id TEXT PRIMARY KEY,tenant_id TEXT NOT NULL,objective TEXT NOT NULL,brief TEXT NOT NULL,
 plan_json TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'draft',created_at TEXT NOT NULL,
 FOREIGN KEY(tenant_id) REFERENCES tenants(id));
CREATE TABLE IF NOT EXISTS nexus_workflows(
 id TEXT PRIMARY KEY,tenant_id TEXT NOT NULL,name TEXT NOT NULL,trigger_name TEXT NOT NULL,
 action_name TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'draft',created_at TEXT NOT NULL,
 FOREIGN KEY(tenant_id) REFERENCES tenants(id));
CREATE TABLE IF NOT EXISTS nexus_lead_stage(
 lead_id TEXT PRIMARY KEY,tenant_id TEXT NOT NULL,stage TEXT NOT NULL,updated_at TEXT NOT NULL,
 FOREIGN KEY(lead_id) REFERENCES leads(id) ON DELETE CASCADE,FOREIGN KEY(tenant_id) REFERENCES tenants(id));
CREATE TABLE IF NOT EXISTS nexus_audit(
 id TEXT PRIMARY KEY,tenant_id TEXT NOT NULL,object_id TEXT NOT NULL,event TEXT NOT NULL,
 created_at TEXT NOT NULL,FOREIGN KEY(tenant_id) REFERENCES tenants(id));
"""
def stamp():
    return datetime.now(timezone.utc).isoformat()
def init(c):
    c.executescript(SCHEMA)
def catalog():
    return [{"id":a,"name":b,"track":c,"description":d} for a,b,c,d in AGENTS]
def clean(value,limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit or any(ord(x)<32 and x not in "\n\t" for x in value):
        raise ValueError("Invalid input")
    return value.strip()
def plan(business,objective,brief):
    if objective not in OBJECTIVES: raise ValueError("Unknown objective")
    business=clean(business,180);brief=clean(brief,500)
    title,roles=OBJECTIVES[objective]
    items=[{"agent":name,"track":track,"task":task,"status":"draft"} for ident,name,track,task in AGENTS if ident in roles]
    return {"business":business,"objective":title,"brief":brief,"tasks":items,
            "mode":"structured planning, not model-generated or externally verified",
            "approval":"Human review required before any external action",
            "metrics":["Record the baseline","Track completed tasks","Review verified business outcomes weekly"]}
def demo(industry,objective):
    if industry not in DEMO_BUSINESSES: raise ValueError("Unknown example")
    return plan(DEMO_BUSINESSES[industry],objective,"Synthetic example for evaluating the planning experience.")
def audit(c,tenant,ident,event):
    c.execute("INSERT INTO nexus_audit VALUES(?,?,?,?,?)",(uuid.uuid4().hex,tenant,ident,event,stamp()))
def save_plan(c,tenant,objective,brief):
    data=plan(tenant["business"],objective,brief)
    cap=15 if tenant["plan"]=="starter" else 50
    month=stamp()[:7]
    c.execute("BEGIN IMMEDIATE")
    try:
        used=c.execute("SELECT COUNT(*) FROM nexus_plans WHERE tenant_id=? AND created_at>=?",(tenant["id"],month)).fetchone()[0]
        if used>=cap: raise ValueError("Monthly planning limit reached")
        ident=uuid.uuid4().hex
        c.execute("INSERT INTO nexus_plans VALUES(?,?,?,?,?,'draft',?)",(ident,tenant["id"],objective,brief,json.dumps(data),stamp()))
        audit(c,tenant["id"],ident,"plan_created")
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK");raise
    return ident
def review_plan(c,tenant,ident):
    c.execute("BEGIN IMMEDIATE")
    try:
        if c.execute("UPDATE nexus_plans SET state='reviewed' WHERE id=? AND tenant_id=? AND state='draft'",(ident,tenant)).rowcount!=1:
            raise ValueError("Draft not found")
        audit(c,tenant,ident,"plan_reviewed_no_execution")
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK");raise
def create_workflow(c,tenant,name,trigger,action):
    name=clean(name,100)
    if trigger not in TRIGGERS or action not in ACTIONS:raise ValueError("Unsupported workflow")
    c.execute("BEGIN IMMEDIATE")
    try:
        if c.execute("SELECT COUNT(*) FROM nexus_workflows WHERE tenant_id=?",(tenant,)).fetchone()[0]>=20:raise ValueError("Workflow limit reached")
        ident=uuid.uuid4().hex
        c.execute("INSERT INTO nexus_workflows VALUES(?,?,?,?,?,'draft',?)",(ident,tenant,name,trigger,action,stamp()))
        audit(c,tenant,ident,"workflow_drafted")
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK");raise
def simulate(c,tenant,ident):
    row=c.execute("SELECT * FROM nexus_workflows WHERE tenant_id=? AND id=?",(tenant,ident)).fetchone()
    if not row:raise ValueError("Workflow not found")
    return {"name":row["name"],"trigger":row["trigger_name"],"action":row["action_name"],"result":"Preview only. No trigger registered, no external action, no spend."}
def update_lead(c,tenant,ident,stage):
    if stage not in STAGES:raise ValueError("Invalid stage")
    c.execute("BEGIN IMMEDIATE")
    try:
        if not c.execute("SELECT 1 FROM leads WHERE tenant_id=? AND id=?",(tenant,ident)).fetchone():raise ValueError("Lead not found")
        c.execute("INSERT INTO nexus_lead_stage VALUES(?,?,?,?) ON CONFLICT(lead_id) DO UPDATE SET stage=excluded.stage,updated_at=excluded.updated_at",(ident,tenant,stage,stamp()))
        audit(c,tenant,ident,"lead_stage_changed")
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK");raise
def dashboard(c,tenant):
    leads=[dict(r) for r in c.execute("SELECT l.id,l.name,l.email,l.question,l.created_at,COALESCE(s.stage,'new') stage FROM leads l LEFT JOIN nexus_lead_stage s ON s.lead_id=l.id AND s.tenant_id=l.tenant_id WHERE l.tenant_id=? ORDER BY l.created_at DESC LIMIT 50",(tenant,))]
    counts={s:0 for s in STAGES}
    for r in c.execute("SELECT COALESCE(s.stage,'new') stage,COUNT(*) n FROM leads l LEFT JOIN nexus_lead_stage s ON s.lead_id=l.id AND s.tenant_id=l.tenant_id WHERE l.tenant_id=? GROUP BY COALESCE(s.stage,'new')",(tenant,)):
        counts[r["stage"]]=r["n"]
    plans=[{**dict(r),"plan":json.loads(r["plan_json"])} for r in c.execute("SELECT * FROM nexus_plans WHERE tenant_id=? ORDER BY created_at DESC LIMIT 15",(tenant,))]
    workflows=[dict(r) for r in c.execute("SELECT * FROM nexus_workflows WHERE tenant_id=? ORDER BY created_at DESC",(tenant,))]
    posts=[dict(r) for r in c.execute("SELECT state,COUNT(*) n FROM studio_posts WHERE tenant_id=? GROUP BY state",(tenant,))]
    return {"leads":leads,"counts":counts,"total":sum(counts.values()),"plans":plans,"workflows":workflows,"posts":posts}
