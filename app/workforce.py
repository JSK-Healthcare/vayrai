"""VAYRAI Workforce: bounded, review-first missions and encrypted resumable state.

Public missions use synthetic examples; optional model calls receive only fixed
nonconfidential choices. No external publishing, spending, browsing, or outreach.
"""
import csv, io, json, os, secrets, uuid, re, hashlib
from datetime import datetime, timezone, timedelta
from html import escape
from . import autonomy, model_router, nexus_intelligence, growth_scorecard
from cryptography.fernet import InvalidToken

INDUSTRIES={"retail":"Retail and e-commerce","services":"Professional services","hospitality":"Hospitality","other":"Small business"}
OBJECTIVES={"growth":"Grow qualified enquiries","campaign":"Launch a campaign","operations":"Improve operations","profit":"Improve profitability"}
CHANNELS={"website":"Website","linkedin":"LinkedIn","instagram":"Instagram"}
TOPICS={"growth":"lead follow-up","campaign":"content planning","operations":"business efficiency","profit":"business efficiency"}
SAMPLES={"retail":"Example retail business","services":"Example service business","hospitality":"Example hospitality business","other":"Example small business"}
GRAPH=(
 ("coordinate","Mission coordinator",()),
 ("research","Market research specialist",("coordinate",)),
 ("strategy","Business strategist",("coordinate","research")),
 ("creative","Creative director",("strategy",)),
 ("sales","Customer growth specialist",("strategy",)),
 ("operations","Workflow engineer",("strategy","sales")),
 ("review","Quality and governance specialist",("research","creative","operations")),
)
SCHEMA="""CREATE TABLE IF NOT EXISTS workforce_missions(
 id TEXT PRIMARY KEY, scope TEXT NOT NULL, version INTEGER NOT NULL, state TEXT NOT NULL,
 ciphertext BLOB NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 lease TEXT, lease_until TEXT);
CREATE INDEX IF NOT EXISTS workforce_queue ON workforce_missions(state,created_at);
CREATE INDEX IF NOT EXISTS workforce_scope ON workforce_missions(scope,created_at);
CREATE TABLE IF NOT EXISTS workforce_brand_runs(week TEXT PRIMARY KEY, mission_id TEXT NOT NULL);"""
def init(c):c.executescript(SCHEMA)
def stamp():return datetime.now(timezone.utc).isoformat()
def ready():
    return (model_router.flag("WORKFORCE_ENABLED") and nexus_intelligence.knowledge_ready())
def worker_ready(c):
    return ready() and autonomy.enabled() and not autonomy.emergency_stopped(c)
def settings(industry,objective,channel):
    if industry not in INDUSTRIES or objective not in OBJECTIVES or channel not in CHANNELS:
        raise ValueError("Unsupported mission selection")
    return {"industry":industry,"objective":objective,"channel":channel}
def mission(industry,objective,channel,brand=False,use_models=False):
    facts=settings(industry,objective,channel)
    return {"facts":facts,"business":"VAYRAI" if brand else SAMPLES[industry],
      "brand":brand,"use_models":bool(use_models),"state":"queued","tasks":[
      {"id":k,"agent":a,"depends":list(d),"state":"pending","artifact":None,"model":None} for k,a,d in GRAPH],
      "events":[],"external_actions":0}
def event(p,name,task=None):
    p["events"].append({"event":name,"task":task,"at":stamp()})
def output(p,key):
    f=p["facts"];b=p["business"];goal=OBJECTIVES[f["objective"]];channel=CHANNELS[f["channel"]];industry=INDUSTRIES[f["industry"]]
    aim={
      "growth":("Increase relevant enquiries","Qualified enquiries per week","Clarify the offer and improve the enquiry process"),
      "campaign":("Build a consistent campaign","Approved content pieces and qualified enquiries","Choose one audience and one message"),
      "operations":("Reduce repetitive work","Minutes per task and number of exceptions","Document a repeatable process"),
      "profit":("Improve contribution per sale","Contribution per sale and variable costs","Collect verified costs before pricing changes")
    }[f["objective"]]
    if key=="coordinate":
        return {"title":"Mission brief","items":[b+" | "+industry,goal,"Channel: "+channel,aim[2],"Constraints: no spend, external publishing or private data transfer."]} 
    if key=="research":
        return {"title":"Research brief and evidence checklist","items":[
         "Research question: which customer problem and offer best support "+goal.lower()+"?",
         "Compare three relevant competitors using official pages, public prices and dated sources.",
         "Evidence ledger fields: source URL, publisher, date, claim, comparison basis and confidence.",
         "Record search terms: "+industry+" services, "+industry+" customer questions, "+industry+" pricing.",
         "No live sources retrieved. Findings and competitor names remain unverified."]}
    if key=="strategy":
        return {"title":"30-day business strategy","items":[
         "Week 1: "+aim[2]+". Establish a baseline for "+aim[1].lower()+".",
         "Week 2: prepare a clear offer, one customer journey and approved content.",
         "Week 3: test with a limited, authorized audience; monitor exceptions.",
         "Week 4: compare measured outcomes with baseline, document lessons and propose next experiment.",
         "No guaranteed revenue or improvement."]}
    if key=="creative":
        headline="More time for what matters. More room to grow." if p["brand"] else aim[0]
        cta="Start your free business assessment at vayrai.com." if p["brand"] else "Explore our services and ask us a question."
        return {"title":"Campaign creative pack","items":[
          "Headline: "+headline,"Educational caption: "+aim[2]+". Start with one measurable improvement. "+cta,
          "Short video script: open with a common customer challenge; explain one practical step; invite the next action.",
          "Creative direction: navy and teal, bold type, high contrast, original assets.",
          "Calendar: Monday educational post; Wednesday short video; Friday FAQ. Draft only, not scheduled or published."],
          "headline":headline,"cta":cta}
    if key=="sales":
        return {"title":"Enquiry and conversion playbook","items":[
         "Qualification questions: desired outcome, timeframe and fit for the offer.",
         "Workflow: new enquiry → qualified → proposal → won/lost.",
         "Draft response: Thank you for your enquiry. What would you most like to achieve? We can discuss the next suitable step.",
         "Log consent and honor opt-outs. Do not send messages until authorized.",
         "Primary measure: "+aim[1]+"."]}
    if key=="operations":
        return {"title":"Execution plan and workflow specification","items":[
         "Trigger: approved weekly business review.",
         "Inputs: verified enquiry count, approved content, documented costs or task timings.",
         "Actions: prepare report; flag exceptions; assign approved internal follow-up.",
         "Outputs: review-ready report and action list. No external API mutations.",
         "Owner confirms permissions, limits and escalation before connecting a live workflow."]}
    if key=="finance":
        return {"title":"Financial intelligence and budget review","items":["Compare comparable reported revenue, contribution and acquisition costs. Do not assume revenue is profit.","Identify missing fees, refunds, labour, operating costs and tax reserves.","Recommend only reversible, zero-spend tests until verified economics and approved budget exist."]}
    if key=="retention":
        return {"title":"Customer success and retention plan","items":["Record first-value milestone, unresolved service issues and repeat outcomes.","Prioritise timely service support for customers who have requested or purchased the service.","Review renewal risks using observed evidence; separate service notices from promotional consent."]}
    if key=="reputation":
        return {"title":"Reputation and customer trust review","items":["Use owner-approved review themes; verify public source and date before stating findings.","Draft a factual, courteous response and escalate sensitive matters privately.","Never fabricate reviews, expose customer details or post externally without permission."]}
    if key=="review":
        return {"title":"Quality review and launch checklist","items":[
         "Confirm all preceding artifacts exist; review each draft for accuracy.",
         "Separate verified evidence from assumptions; do not present the research brief as completed research.",
         "Verify brand rights, consent, pricing and claims before marketing.",
         "Review provider output before use; no model can authorize a payment or publish a post.",
         "Approve the internal work products or cancel the mission."]}
    raise ValueError("Unknown task")
def next_task(p):
    if p["state"]!="queued":return None
    completed={t["id"] for t in p["tasks"] if t["state"]=="complete"}
    return next((t for t in p["tasks"] if t["state"]=="pending" and set(t["depends"])<=completed),None)
def advance(p,model=None):
    t=next_task(p)
    if not t:raise ValueError("Mission not runnable")
    t["artifact"]=output(p,t["id"]);t["model"]=model;t["state"]="complete"
    if p.get("private_context"):
        relevant={"coordinate":("brand","objective"),"research":("competitor","product"),"strategy":("objective","product","brand"),"creative":("brand","product","policy"),"sales":("product","faq"),"operations":("objective","policy","faq"),"review":("policy","reputation"),"finance":("objective","product"),"retention":("objective","faq","policy"),"reputation":("reputation","policy")}[t["id"]]
        t["artifact"]["items"].extend("Owner-entered context (verify before use): "+r["title"]+" — "+r["body"] for r in p["private_context"] if r["kind"] in relevant)
    if t["id"] in ("coordinate","strategy","review","finance","retention") and p.get("private_metrics"):
        t["artifact"]["items"].extend("Subscriber-reported change: "+r["label"]+" "+str(r["delta"])+" "+r["unit"]+" ("+r["direction"]+"). Review comparable periods." for r in p["private_metrics"])
    event(p,"task_completed",t["id"])
    if all(x["state"]=="complete" for x in p["tasks"]):
        p["state"]="awaiting_review";event(p,"review_required")
    return p
def demo(industry,objective,channel,brand=False):
    p=mission(industry,objective,channel,brand)
    while next_task(p):advance(p)
    return p
def model_task(p,t):
    # Only fixed, generic selections. No client identifiers, brief, facts or
    # prior model output travel to any free-tier provider.
    if not p["use_models"]:return None
    f=p["facts"]
    if t["id"]=="strategy":return ("strategy",{"objective":f["objective"],"industry":f["industry"]})
    # Existing marketing prompt specifically drafts VAYRAI marketing; use it only for brand.
    if t["id"]=="creative" and p["brand"]:return ("marketing",{"channel":f["channel"],"topic":TOPICS[f["objective"]]})
    if t["id"]=="creative":return ("creative",{"industry":f["industry"],"objective":f["objective"],"channel":f["channel"]})
    if t["id"]=="research":return ("research",{"industry":f["industry"],"objective":f["objective"]})
    return None
def scope_for(tenant):return "tenant:"+tenant
def eligible(c,scope):
    if scope=="brand":return model_router.flag("WORKFORCE_BRAND_ENABLED")
    if not scope.startswith("tenant:"):return False
    from . import pilot_access
    if scope[7:]==pilot_access.ID:return pilot_access.eligible(c,scope[7:])
    t=c.execute("SELECT status,paused,paid_until,plan FROM tenants WHERE id=?",(scope[7:],)).fetchone()
    if not t or t["status"] not in ("active","cancelled") or t["paused"] or t["plan"]!="professional":return False
    if os.getenv("VAYRAI_DATABASE_BACKEND")=="postgres_commercial" and not c.execute("SELECT 1 FROM payment_receipts WHERE tenant_id=?",(scope[7:],)).fetchone():return False
    try:return datetime.fromisoformat(t["paid_until"])>datetime.now(timezone.utc)
    except (TypeError,ValueError):return False
def _encode(p,scope,ident,version):
    if not ready():raise ValueError("Workforce storage disabled")
    return nexus_intelligence.cipher().encrypt(json.dumps({"scope":scope,"id":ident,"version":version,"mission":p},ensure_ascii=False).encode())
def _decode(row):
    try:
        d=json.loads(nexus_intelligence.cipher().decrypt(row["ciphertext"]))
        if d["scope"]!=row["scope"] or d["id"]!=row["id"] or d["version"]!=row["version"] or d["mission"]["state"]!=row["state"]:raise ValueError()
        return {"id":row["id"],"version":row["version"],"mission":d["mission"],"updated_at":row["updated_at"]}
    except (InvalidToken,KeyError,ValueError,TypeError):raise ValueError("Mission integrity check failed") from None
def activation_id(scope):return hashlib.sha256(("plugplay-v1:"+scope).encode()).hexdigest()[:32]

def create(c,scope,industry,objective,channel,use_models=False,weekly_key=None,include_context=False,initial_activation=False):
    if initial_activation and (not scope.startswith("tenant:") or weekly_key is not None):raise ValueError("Invalid activation scope")
    if weekly_key is not None and scope!="brand" and (not scope.startswith("tenant:") or not growth_scorecard.ready()):raise ValueError("Recurring schedule unavailable")
    if not ready() or not eligible(c,scope):raise ValueError("Workforce is not enabled for this account")
    p=mission(industry,objective,channel,scope=="brand",use_models)
    if scope.startswith("tenant:"):
        # Use generic project labels instead of sending or duplicating business records.
        p["business"]="Your business"
        if os.getenv("OMNI2_ENABLED")=="true" and (include_context or weekly_key is not None):
            tenant=scope[7:]
            row=c.execute("SELECT business FROM tenants WHERE id=?",(tenant,)).fetchone()
            p["business"]=str(row[0])[:180] if row else "Your business"
            records=nexus_intelligence.records(c,tenant)
            # Owner-entered facts stay inside encrypted mission storage. Never in model_task().
            p["private_context"]=[{"kind":r["kind"],"title":r["title"],"body":r["body"][:450]} for r in records if r["kind"] in ("brand","product","objective","competitor","reputation","policy","faq")][:6]
            evidence=growth_scorecard.snapshot(c,scope)
            p["private_metrics"]=[{"label":x["label"],"direction":x["direction"],"delta":x["delta"],"unit":x["unit"]} for x in evidence["rows"] if x["direction"]!="unmeasured"][:8]
            review=p["tasks"].pop()
            for key,agent,depends in (("finance","Financial intelligence specialist",["strategy"]),("retention","Customer success specialist",["sales","operations"]),("reputation","Reputation specialist",["research","sales"])):
                p["tasks"].append({"id":key,"agent":agent,"depends":depends,"state":"pending","artifact":None,"model":None})
                review["depends"].append(key)
            p["tasks"].append(review)
    ident=activation_id(scope) if initial_activation else uuid.uuid4().hex
    now=stamp();event(p,"queued")
    blob=_encode(p,scope,ident,1)
    c.execute("BEGIN IMMEDIATE")
    try:
        if not eligible(c,scope):raise ValueError("Account inactive")
        if initial_activation:
            from . import tenant_autopilot
            if not tenant_autopilot.gate(c,scope[7:]):raise ValueError("Activation paused")
            if c.execute("SELECT 1 FROM workforce_missions WHERE id=? AND scope=?",(ident,scope)).fetchone():
                c.execute("COMMIT");return ident
        if weekly_key is not None:
            if scope=="brand":
                prior=c.execute("SELECT mission_id FROM workforce_brand_runs WHERE week=?",(weekly_key,)).fetchone()
            else:
                s=c.execute("SELECT industry,channel,enabled FROM growth_schedule WHERE scope=?",(scope,)).fetchone()
                if not s or not s["enabled"] or s["industry"]!=industry or s["channel"]!=channel or not worker_ready(c) or not model_router.flag("GROWTH_RECURRING_DRAFTS_ENABLED"):
                    raise ValueError("Recurring schedule changed or paused")
                if use_models:raise ValueError("Recurring missions are local draft-only")
                if weekly_key!=growth_scorecard.week_start().isoformat():raise ValueError("Invalid schedule week")
                prior=c.execute("SELECT mission_id FROM workforce_tenant_runs WHERE scope=? AND week=?",(scope,weekly_key)).fetchone()
            if prior:c.execute("COMMIT");return prior[0]
        cap=10 if scope=="brand" else 12
        if c.execute("SELECT COUNT(*) FROM workforce_missions WHERE scope=? AND created_at>=?",(scope,now[:7]+"-01")).fetchone()[0]>=cap:raise ValueError("Monthly pilot mission quota reached")
        if c.execute("SELECT COUNT(*) FROM workforce_missions WHERE scope=?",(scope,)).fetchone()[0]>=100:raise ValueError("Mission storage capacity reached")
        c.execute("INSERT INTO workforce_missions VALUES(?,?,?,?,?,?,?,?,?)",(ident,scope,1,"queued",blob,now,now,None,None))
        if weekly_key is not None:
            if scope=="brand":c.execute("INSERT INTO workforce_brand_runs VALUES(?,?)",(weekly_key,ident))
            else:c.execute("INSERT INTO workforce_tenant_runs VALUES(?,?,?)",(scope,weekly_key,ident))
        c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise
    return ident
def listing(c,scope):
    if not ready():return []
    return [_decode(r) for r in c.execute("SELECT * FROM workforce_missions WHERE scope=? ORDER BY created_at DESC LIMIT 20",(scope,))]
def get(c,scope,ident):
    if not ready():raise ValueError("Workforce disabled")
    r=c.execute("SELECT * FROM workforce_missions WHERE scope=? AND id=?",(scope,ident)).fetchone()
    if not r:raise ValueError("Mission not found")
    return _decode(r)
def _save(c,scope,ident,version,p):
    blob=_encode(p,scope,ident,version+1)
    if c.execute("UPDATE workforce_missions SET version=?,state=?,ciphertext=?,updated_at=?,lease=NULL,lease_until=NULL WHERE scope=? AND id=? AND version=?",(version+1,p["state"],blob,stamp(),scope,ident,version)).rowcount!=1:raise ValueError("Mission changed")
def review(c,scope,ident,version,action):
    c.execute("BEGIN IMMEDIATE")
    try:
        item=get(c,scope,ident);p=item["mission"]
        if item["version"]!=version:raise ValueError("Mission changed; refresh first")
        if action=="approve" and p["state"]=="awaiting_review":p["state"]="reviewed"
        elif action=="cancel" and p["state"] in ("queued","awaiting_review"):p["state"]="cancelled"
        else:raise ValueError("Invalid mission transition")
        event(p,p["state"]);_save(c,scope,ident,version,p);c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise
def claim(c):
    if not worker_ready(c):return None
    c.execute("BEGIN IMMEDIATE")
    try:
        if not worker_ready(c):c.execute("COMMIT");return None
        rows=c.execute("""SELECT m.* FROM workforce_missions m LEFT JOIN tenants t ON m.scope='tenant:'||t.id
          WHERE m.state='queued' AND (m.lease IS NULL OR m.lease_until<=?) AND
          ((m.scope='brand' AND ?=1) OR (t.status IN ('active','cancelled') AND t.paused=0 AND t.paid_until>? AND t.plan='professional') OR (t.status='complimentary' AND t.paused=0 AND t.plan='professional'))
          ORDER BY m.updated_at,m.created_at LIMIT 100""",(stamp(),int(model_router.flag("WORKFORCE_BRAND_ENABLED")),stamp())).fetchall()
        for row in rows:
            scope=row["scope"]
            if not eligible(c,scope):continue
            item=_decode(row);p=item["mission"]
            t=next_task(p)
            if not t:continue
            # Expired lease means previous inference outcome uncertain: local only,
            # never repeat a potentially consumed provider request.
            expired=bool(row["lease"])
            lease=secrets.token_urlsafe(24)
            until=(datetime.now(timezone.utc)+timedelta(minutes=3)).isoformat()
            c.execute("UPDATE workforce_missions SET lease=?,lease_until=? WHERE id=?",(lease,until,row["id"]))
            c.execute("COMMIT")
            return {"scope":scope,"id":row["id"],"version":row["version"],"lease":lease,"mission":p,"task":t,"local_only":expired}
        c.execute("COMMIT");return None
    except Exception:c.execute("ROLLBACK");raise
def finish(c,job,model=None):
    c.execute("BEGIN IMMEDIATE")
    try:
        if not worker_ready(c) or not eligible(c,job["scope"]):
            c.execute("ROLLBACK");return False
        r=c.execute("SELECT * FROM workforce_missions WHERE id=? AND scope=?",(job["id"],job["scope"])).fetchone()
        if not r or r["version"]!=job["version"] or r["lease"]!=job["lease"] or not r["lease_until"] or r["lease_until"]<=stamp():
            c.execute("ROLLBACK");return False
        p=_decode(r)["mission"];t=next_task(p)
        if not t or t["id"]!=job["task"]["id"]:
            c.execute("ROLLBACK");return False
        advance(p,model);_save(c,job["scope"],job["id"],job["version"],p);c.execute("COMMIT");return True
    except Exception:c.execute("ROLLBACK");raise
def schedule_brand(c):
    # An explicit opt-in creates at most one corporate draft mission per ISO week.
    if not worker_ready(c) or not eligible(c,"brand") or not model_router.flag("WORKFORCE_BRAND_AUTOSCHEDULE"):return None
    y,w,_=datetime.now(timezone.utc).isocalendar()
    week=f"{y}-W{w:02d}"
    if c.execute("SELECT 1 FROM workforce_brand_runs WHERE week=?",(week,)).fetchone():return None
    try:return create(c,"brand","services","campaign" if w%2 else "growth","linkedin" if w%2 else "website",model_router.flag("WORKFORCE_BRAND_MODEL_CONSENT"),weekly_key=week)
    except ValueError:return None
async def tick(db):
    with db() as c:
        if worker_ready(c):
            growth_scorecard.heartbeat(c)
            schedule_brand(c)
            growth_scorecard.schedule(c)
        job=claim(c)
    if not job:return {"processed":False}
    result=None
    task=None if job["local_only"] else model_task(job["mission"],job["task"])
    if task:
        try:result=await model_router.run(db,task[0],task[1],consent=True)
        except ValueError:result=None
    with db() as c:ok=finish(c,job,result)
    return {"processed":ok,"task":job["task"]["id"],"model_used":bool(ok and result)}
def export(p,kind):
    if p["state"] not in ("awaiting_review","reviewed"):raise ValueError("Complete the mission before exporting")
    if kind=="json":return json.dumps(p,ensure_ascii=False,indent=2),"application/json","vayrai-mission.json"
    if kind=="calendar":
        s=io.StringIO();w=csv.writer(s);w.writerow(["Weekday","Channel","Draft activity","Status"])
        for day,activity in (("Monday","Educational post"),("Wednesday","Short video"),("Friday","FAQ")):
            w.writerow([day,CHANNELS[p["facts"]["channel"]],activity,"Draft — not scheduled"])
        return s.getvalue(),"text/csv","vayrai-calendar.csv"
    if kind=="creative":
        a=next(t["artifact"] for t in p["tasks"] if t["id"]=="creative")
        title=escape(a["headline"])
        words=title.split();lines=[];line=""
        for word in words:
            if line and len(line)+len(word)>29:lines.append(line);line=word
            else:line=(line+" "+word).strip()
        lines.append(line)
        svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080" width="1080" height="1080"><rect width="1080" height="1080" fill="#0b2537"/><circle cx="920" cy="130" r="240" fill="#174b57"/><rect x="85" y="80" width="110" height="12" rx="6" fill="#84eed1"/><g font-family="sans-serif" fill="#f7fbfc"><text x="85" y="175" font-size="42" fill="#84eed1">VAYRAI | DRAFT CREATIVE</text>'
        for i,line in enumerate(lines):svg+='<text x="85" y="'+str(330+i*88)+'" font-size="64" font-weight="700">'+line+'</text>'
        svg+='<text x="85" y="900" font-size="34" fill="#84eed1">Review and customize before publishing.</text></g></svg>'
        return svg,"image/svg+xml","vayrai-creative.svg"
    if kind!="report":raise ValueError("Unsupported export")
    lines=["VAYRAI Workforce — "+OBJECTIVES[p["facts"]["objective"]],p["business"],"State: "+p["state"],"External actions: 0",""]
    for t in p["tasks"]:
        lines.extend([t["agent"],t["artifact"]["title"],*t["artifact"]["items"]])
        if t["model"]:
            lines.append("Model-assisted draft: "+t["model"]["provider"]+" / "+t["model"]["model"])
            lines.extend(k+": "+v for k,v in t["model"]["result"].items())
        lines.append("")
    return "\n".join(lines),"text/plain","vayrai-workforce-report.txt"
