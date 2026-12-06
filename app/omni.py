"""OMNI: bounded dependency execution with review gates and encrypted project state."""
import json
import uuid
from datetime import datetime, timezone
from . import nexus, nexus_lab, nexus_intelligence as intelligence

SCHEMA="""
CREATE TABLE IF NOT EXISTS omni_projects(
 id TEXT PRIMARY KEY,tenant_id TEXT NOT NULL,version INTEGER NOT NULL,
 ciphertext BLOB NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,
 FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE CASCADE);
CREATE INDEX IF NOT EXISTS omni_tenant_idx ON omni_projects(tenant_id,updated_at);
"""
# A fixed, allowlisted graph. No executable user-supplied code or provider-controlled tools.
GRAPHS={
 "campaign":(("brief","Chief AI Coordinator",()),("position","Audience & Positioning",("brief",)),
             ("creative","Content Creator",("position",)),("calendar","Social Media",("creative",)),
             ("measure","Business Intelligence",("brief","calendar")),("review","Compliance & Automation",("measure","creative"))),
 "growth":(("brief","Chief AI Coordinator",()),("position","Audience & Positioning",("brief",)),
           ("research","Market Intelligence",("position",)),("sales","Sales & CRM",("position","research")),
           ("measure","Business Intelligence",("sales",)),("review","Compliance & Automation",("measure","sales"))),
 "operations":(("brief","Chief AI Coordinator",()),("service","Customer Service",("brief",)),
               ("workflow","Software & Integrations",("service",)),("measure","Business Intelligence",("workflow",)),
               ("review","Compliance & Automation",("measure","workflow"))),
 "profit":(("brief","Chief AI Coordinator",()),("finance","Financial Intelligence",("brief",)),
           ("commerce","E-commerce",("finance",)),("measure","Business Intelligence",("commerce",)),
           ("review","Compliance & Automation",("measure","commerce"))),
}
TITLES={"campaign":"Marketing campaign","growth":"Qualified lead growth","operations":"Business operations","profit":"Profitability improvement"}
SAMPLE_FACTS={"retail":"Synthetic retail example: customers compare products before purchasing.",
 "services":"Synthetic service example: customers ask questions before booking.",
 "consulting":"Synthetic consultancy example: business owners compare professional advice."}
def stamp():return datetime.now(timezone.utc).isoformat()
def init(c):c.executescript(SCHEMA)
def ready():return intelligence.flag("OMNI_PRIVATE_ENABLED") and intelligence.knowledge_ready()
def new_project(business,objective,brief,context=None):
    if objective not in GRAPHS:raise ValueError("Unsupported objective")
    business=nexus.clean(business,180);brief=nexus.clean(brief,500)
    return {"business":business,"objective":objective,"brief":brief,"context":context or {},
      "status":"draft","tasks":[{"id":i,"agent":a,"depends":list(d),"status":"pending","output":None} for i,a,d in GRAPHS[objective]],
      "events":[],"external_actions":0,"model_draft":None}
def _event(p,name,task=None):
    p["events"].append({"event":name,"task":task,"at":stamp()})
def _output(p,t):
    """Produce bounded work products; never claim an external action or verification."""
    key=t["id"];ctx=p["context"];b=p["business"];goal=TITLES[p["objective"]]
    by={x["id"]:x["output"] for x in p["tasks"]}
    if key=="brief":
        facts=ctx.get("facts",[])
        return {"title":"Project brief","items":[f"Business: {b}",f"Objective: {goal}",p["brief"],
          *["Owner-supplied context: "+f for f in facts[:3]],"Constraints: no outreach, spend, publication or live external research."]}
    if key=="position":
        return {"title":"Audience and positioning brief","items":[f"Draft value proposition for {b}: describe the verified offer, intended customer and benefit without unsupported guarantees.",
            "Buyer questions: What is included? What is the cost? What evidence supports the offer?",
            "Confirm audience and pricing before using externally."]}
    if key=="research":
        return {"title":"Evidence collection plan","items":[f"Compare named competitors of {b} using official websites and dated sources.",
          "Record comparable offer, geography, price basis and publication date.","No sources fetched; all findings remain unknown."]}
    if key=="creative":
        industry=ctx.get("industry")
        if industry in nexus_lab.AUDIENCES:
            pack=nexus_lab.campaign(industry,ctx.get("channel","linkedin"))
            return {"title":"Sample campaign assets","items":[pack["caption"],pack["creative"],*[s["time"]+": "+s["shot"] for s in pack["script"]]]}
        return {"title":"Campaign draft","items":[f"Headline: Discover what {b} offers.",
          "Caption: Explore our services, compare options and ask questions before deciding.",
          "Creative: branded checklist; use original or licensed assets.","Verify the offer and approved claims before use."]}
    if key=="calendar":
        return {"title":"Editorial calendar","items":["Monday: educational post based on approved campaign draft.","Wednesday: short video storyboard from campaign assets.","Friday: FAQ or comparison guide.","Dates are proposed; no schedule registered."]}
    if key=="sales":
        return {"title":"Lead qualification playbook","items":["Ask about desired outcome, timeframe and suitability; collect minimum necessary information.",
          "Stages: new → qualified → proposal → won/lost.","Human review before any follow-up; respect consent and opt-outs."]}
    if key=="service":
        return {"title":"Service improvement checklist","items":["Identify common verified customer questions.","Draft a response checklist and escalation owner.","Review unresolved service issues with authorized staff."]}
    if key=="workflow":
        return {"title":"Workflow specification","items":[s["label"]+": "+s["detail"] for s in nexus_lab.workflow("weekly_review","review_service")["steps"]]}
    if key=="finance":
        return {"title":"Unit economics worksheet","items":["Collect selling price, landed cost, variable fulfilment, fees and applicable taxes.","Contribution = selling price less variable costs and fees.","No actual costs supplied unless explicitly included in context."]}
    if key=="commerce":
        if ctx.get("industry")=="retail":
            return {"title":"Illustrative profitability scenario","items":["Example price 299; variable costs 100 + 30; platform fee 15%.","Contribution per unit: 124.15 in the same currency.","Illustrative numbers, not business records."]}
        return {"title":"Commerce improvement plan","items":["Check actual product margins and inventory data.","Compare price scenarios using verified inputs.","No inventory or price changes have been made."]}
    if key=="measure":
        metrics=ctx.get("metrics")
        return {"title":"Measurement plan","items":[f"Track verified outcomes for {goal.lower()}.","Establish baseline, reporting period and metric owner.",
            ("Observed local enquiry count: "+str(metrics["lead_count"])) if metrics else "No actual baseline supplied.",
            "No predicted improvement or attribution claim."]}
    if key=="review":
        if any(by[d] is None for d in t["depends"]):raise ValueError("Missing prerequisite")
        return {"title":"Approval checklist","items":["Verify facts, sources, permissions and claims.","Check customer consent and intellectual-property rights.","Approve internal deliverables or request revision. External execution is not available."]}
    raise ValueError("Unknown task")
def advance(p):
    if p["status"] not in ("draft","running"):raise ValueError("Project not runnable")
    finished={t["id"] for t in p["tasks"] if t["status"]=="complete"}
    t=next((t for t in p["tasks"] if t["status"]=="pending" and set(t["depends"])<=finished),None)
    if t is None:raise ValueError("No runnable task")
    t["output"]=_output(p,t);t["status"]="complete";p["status"]="running";_event(p,"task_completed",t["id"])
    if all(t["status"]=="complete" for t in p["tasks"]):
        p["status"]="awaiting_review";_event(p,"review_required")
    return p
def run(p):
    for _ in range(len(p["tasks"])):
        if p["status"] in ("draft","running"):advance(p)
    return p
def transition(p,action):
    if action=="advance":return advance(p)
    if action=="run":return run(p) if p["status"] in ("draft","running") else _reject()
    if action=="approve" and p["status"]=="awaiting_review":
        p["status"]="reviewed";_event(p,"internal_deliverables_reviewed");return p
    if action=="cancel" and p["status"] in ("draft","running","awaiting_review"):
        p["status"]="cancelled";_event(p,"cancelled");return p
    raise ValueError("Action not allowed in current state")
def _reject():raise ValueError("Project not runnable")
def demo(industry,objective,channel="linkedin"):
    if industry not in SAMPLE_FACTS or channel not in nexus_lab.CHANNELS:raise ValueError("Unsupported example")
    p=new_project(nexus.DEMO_BUSINESSES[industry],objective,"Prepare a review-ready business deliverable using a synthetic example.",
        {"industry":industry,"channel":channel,"facts":[SAMPLE_FACTS[industry]]})
    return run(p)
def _cipher():
    if not ready():raise ValueError("OMNI private storage is not enabled")
    return intelligence.cipher()
def _encode(p,tenant,ident,version):
    return _cipher().encrypt(json.dumps({"tenant":tenant,"id":ident,"version":version,"project":p},ensure_ascii=False).encode())
def _decode(row,tenant):
    from cryptography.fernet import InvalidToken
    try:
        data=json.loads(_cipher().decrypt(row["ciphertext"]))
        if data["tenant"]!=tenant or data["id"]!=row["id"] or data["version"]!=row["version"]:raise ValueError()
        return {"id":row["id"],"version":row["version"],"project":data["project"],"updated_at":row["updated_at"]}
    except (InvalidToken,ValueError,KeyError,TypeError):raise ValueError("Project integrity check failed") from None
def create(c,tenant,business,objective,brief,context):
    p=new_project(business,objective,brief,context);ident=uuid.uuid4().hex
    blob=_encode(p,tenant,ident,1);now=stamp()
    c.execute("BEGIN IMMEDIATE")
    try:
        if c.execute("SELECT COUNT(*) FROM omni_projects WHERE tenant_id=?",(tenant,)).fetchone()[0]>=20:raise ValueError("Project limit reached")
        c.execute("INSERT INTO omni_projects VALUES(?,?,?,?,?,?)",(ident,tenant,1,blob,now,now));c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise
    return ident
def load(c,tenant,ident):
    row=c.execute("SELECT * FROM omni_projects WHERE tenant_id=? AND id=?",(tenant,ident)).fetchone()
    if not row:raise ValueError("Project not found")
    return _decode(row,tenant)
def listing(c,tenant):
    return [_decode(r,tenant) for r in c.execute("SELECT * FROM omni_projects WHERE tenant_id=? ORDER BY updated_at DESC LIMIT 20",(tenant,))]
def update(c,tenant,ident,expected,action,model=None):
    c.execute("BEGIN IMMEDIATE")
    try:
        old=load(c,tenant,ident)
        if old["version"]!=expected:raise ValueError("Project changed; refresh and review")
        p=old["project"]
        if action=="model":
            if p["status"]!="awaiting_review" or p["model_draft"] is not None or not isinstance(model,dict):raise ValueError("Model draft not allowed")
            p["model_draft"]=model;_event(p,"model_draft_added")
        else:transition(p,action)
        blob=_encode(p,tenant,ident,expected+1)
        if c.execute("UPDATE omni_projects SET version=?,ciphertext=?,updated_at=? WHERE tenant_id=? AND id=? AND version=?",
          (expected+1,blob,stamp(),tenant,ident,expected)).rowcount!=1:raise ValueError("Project changed")
        c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise
def remove(c,tenant,ident):
    if c.execute("DELETE FROM omni_projects WHERE tenant_id=? AND id=?",(tenant,ident)).rowcount!=1:raise ValueError("Project not found")
def export_text(p):
    lines=["VAYRAI OMNI — "+TITLES[p["objective"]],p["business"],p["brief"],"State: "+p["status"],"External actions: 0",""]
    for t in p["tasks"]:
        lines.extend([t["agent"]+" — "+t["status"],"Dependencies: "+(", ".join(t["depends"]) or "none")])
        if t["output"]:lines.extend([t["output"]["title"],*t["output"]["items"]])
        lines.append("")
    if p.get("model_draft"):
        lines.append("Model-assisted draft — verify before use")
        lines.extend(k+": "+v for k,v in p["model_draft"].items())
    lines.append("Internal work products only. No publication, payment, outreach or live research.")
    return "\n".join(lines)
