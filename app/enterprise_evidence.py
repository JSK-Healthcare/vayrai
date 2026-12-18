"""Private evidence hub: consented public diagnostics, full report import, aggregate metrics.
No arbitrary target HTTP requests, credential collection, or promotional sends."""
import hashlib,json,re,math
from datetime import datetime,timezone,timedelta
from . import nexus_intelligence,tenant_autopilot,omni2,business_ops,growth_scorecard,workforce

KINDS={"assessment":"Full imported assessment","audit":"Observed public website diagnostic","commerce":"Commerce aggregate import","email":"Opt-in email aggregate import"}
KINDS.update({"growth-ga4":"Google Analytics 4 aggregate evidence","growth-gsc":"Search Console aggregate evidence","growth-shopify":"Shopify aggregate evidence","growth-woocommerce":"WooCommerce aggregate evidence","growth-crm":"CRM aggregate evidence","growth-campaign":"Campaign economics aggregate evidence"})
def ident(t,k):return hashlib.sha256(("enterprise-evidence-v1:"+t+":"+k).encode()).hexdigest()[:32]
def save(c,t,k,body):
    if k not in KINDS or not isinstance(body,str) or not 1<=len(body)<=24000:raise ValueError("Invalid evidence")
    if not tenant_autopilot.eligible(c,t):raise ValueError("Workspace unavailable")
    key=ident(t,k)
    data={"tenant":t,"id":key,"kind":"objective" if k=="assessment" else "brand","title":KINDS[k],"body":body}
    blob=nexus_intelligence.cipher().encrypt(json.dumps(data,ensure_ascii=False).encode())
    c.execute("BEGIN IMMEDIATE")
    try:
        if not tenant_autopilot.eligible(c,t):raise ValueError("Account inactive")
        if not c.execute("SELECT 1 FROM nexus_knowledge WHERE tenant_id=? AND id=?",(t,key)).fetchone() and c.execute("SELECT COUNT(*) FROM nexus_knowledge WHERE tenant_id=?",(t,)).fetchone()[0]>=30:raise ValueError("Private knowledge capacity reached")
        c.execute("INSERT INTO nexus_knowledge(id,tenant_id,ciphertext,created_at) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET ciphertext=excluded.ciphertext,created_at=excluded.created_at WHERE nexus_knowledge.tenant_id=excluded.tenant_id",(key,t,blob,nexus_intelligence.stamp()))
        c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise
def get(c,t,k):
    row=c.execute("SELECT ciphertext,created_at FROM nexus_knowledge WHERE tenant_id=? AND id=?",(t,ident(t,k))).fetchone()
    if not row:return None
    d=json.loads(nexus_intelligence.cipher().decrypt(row[0]))
    if d.get("tenant")!=t or d.get("id")!=ident(t,k) or d.get("title")!=KINDS[k]:raise ValueError("Evidence integrity failed")
    return {"body":d["body"],"saved":row[1]}
def import_assessment(c,t,report):
    # Entire existing downloadable text report, including baseline and roadmap.
    # User provided, not independently verified. No automatic model transmission.
    report=report.strip()
    legacy=report.startswith("VAYRAI · Individualised business assessment") and all(x in report for x in ("Executive diagnosis","Readiness:","90-day roadmap","Governance"))
    current=report.startswith("VAYRAI | AI-powered business growth\nBusiness growth report: ") and all(x in report for x in ("Executive summary","90-day action plan","Important safeguards","How VAYRAI can support you"))
    if not (legacy or current):raise ValueError("Paste the complete VAYRAI assessment text export")
    if len(report)>22000 or any(ord(x)<32 and x not in "\n\r\t" for x in report):raise ValueError("Invalid assessment export")
    save(c,t,"assessment","Customer-supplied assessment; self-reported, not independently verified.\n"+report)
def aggregate(c,t,k,week,values,currency=""):
    if k not in ("commerce","email"):raise ValueError("Unknown source")
    week=growth_scorecard.check_week(week)
    names=("orders","revenue_cents","refund_cents") if k=="commerce" else ("delivered","clicks","unsubscribes")
    if set(values)!=set(names) or any(type(v)!=int or not 0<=v<=100000000000 for v in values.values()):raise ValueError("Invalid aggregate figures")
    if k=="email" and (values["clicks"]>values["delivered"] or values["unsubscribes"]>values["delivered"]):raise ValueError("Use unique recipient counts from the same period")
    if k=="commerce" and currency not in growth_scorecard.CURRENCIES:raise ValueError("Select currency")
    save(c,t,k,json.dumps({"period":week,"source":"subscriber_reported","values":values,"currency":currency if k=="commerce" else None},sort_keys=True))
def optimise(c,t):
    scope=workforce.scope_for(t)
    prefs=tenant_autopilot.onboarding_preferences(c,t)
    snap=growth_scorecard.snapshot(c,scope)
    declined=[r for r in snap["rows"] if r["direction"]=="declined"]
    objective=snap["next_objective"] if declined else prefs["objective"]
    outcome=[]
    if business_ops.eligible(c,t):
        s=business_ops.snapshot(c,t)
        posts={p["id"]:p["platform"] for p in s["posts"]}
        week=(growth_scorecard.week_start()-timedelta(days=7)).isoformat()
        groups={}
        for o in s["outcomes"]:
            if o["week"]!=week or o["post"] not in posts:continue
            p=posts[o["post"]]
            g=groups.setdefault(p,{"channel":p,"impressions":0,"clicks":0,"leads":0,"posts":0})
            for k in ("impressions","clicks","leads"):g[k]+=o[k]
            g["posts"]+=1
        for g in groups.values():
            g["ctr"]=round(100*g["clicks"]/g["impressions"],2) if g["impressions"] else None
            g["conversion"]=round(100*g["leads"]/g["clicks"],2) if g["clicks"] else None
            outcome.append(g)
    supported=[g for g in outcome if g["impressions"]>=500 and g["clicks"]>=30 and g["posts"]>=2]
    best=max(supported,key=lambda g:(g["leads"]/g["clicks"],g["clicks"])) if supported else None
    suggestion="Collect comparable campaign outcomes for the same completed week before ranking channels."
    if best and len(supported)>=2:
        suggestion="Test a reviewed creative variant on "+best["channel"]+"; it has the highest observed lead-to-click rate among measured channels meeting the minimum sample rule. This is descriptive, not causal. Keep budget fixed."
    elif best:suggestion="Repeat the measured campaign with one controlled creative change; there is not enough comparable channel evidence to rank alternatives."
    return {"objective":objective,"declined":len(declined),"channels":sorted(outcome,key=lambda g:g["channel"]),"suggestion":suggestion}

def schedule_audit(c,t,url,enabled):
    # The canonical public hostname is stored encrypted separately from the last result.
    if not tenant_autopilot.eligible(c,t):raise ValueError("Workspace unavailable")
    if not enabled:
        tenant_autopilot.set_value(c,t,"audit-weekly",0)
        return
    if not omni2.audit_ready():raise ValueError("Website diagnostic unavailable")
    url=omni2.canonical(url)
    key=ident(t,"audit-schedule")
    data={"tenant":t,"id":key,"kind":"policy","title":"Website diagnostic permission","body":url}
    blob=nexus_intelligence.cipher().encrypt(json.dumps(data).encode())
    c.execute("BEGIN IMMEDIATE")
    try:
        if not tenant_autopilot.eligible(c,t):raise ValueError("Account inactive")
        if not c.execute("SELECT 1 FROM nexus_knowledge WHERE tenant_id=? AND id=?",(t,key)).fetchone() and c.execute("SELECT COUNT(*) FROM nexus_knowledge WHERE tenant_id=?",(t,)).fetchone()[0]>=30:raise ValueError("Private knowledge capacity reached")
        c.execute("INSERT INTO nexus_knowledge(id,tenant_id,ciphertext,created_at) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET ciphertext=excluded.ciphertext,created_at=excluded.created_at WHERE nexus_knowledge.tenant_id=excluded.tenant_id",(key,t,blob,nexus_intelligence.stamp()))
        tenant_autopilot.set_value(c,t,"audit-weekly",1)
        c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise
def scheduled_url(c,t):
    if not tenant_autopilot.value(c,t,"audit-weekly"):return None
    key=ident(t,"audit-schedule")
    row=c.execute("SELECT ciphertext FROM nexus_knowledge WHERE tenant_id=? AND id=?",(t,key)).fetchone()
    if not row:return None
    data=json.loads(nexus_intelligence.cipher().decrypt(row[0]))
    if data.get("tenant")!=t or data.get("id")!=key or data.get("title")!="Website diagnostic permission":raise ValueError("Audit permission integrity failed")
    return omni2.canonical(data["body"])
async def scheduled_tick(db):
    # One attempted public audit per scheduler tick, with the shared daily provider cap.
    # A failed call is recorded as attempted for this week, never as observed data.
    if not omni2.audit_ready():return
    from . import commercial_growth
    week=growth_scorecard.week_start().isoformat()
    with db() as c:
        rows=c.execute("SELECT t.id FROM tenants t JOIN counters q ON q.key='tenant:auto:'||t.id||':audit-weekly' AND q.count=1 WHERE t.paused=0 AND t.plan='professional' AND (t.status='complimentary' OR (t.status IN ('active','cancelled') AND t.paid_until>?)) AND NOT EXISTS(SELECT 1 FROM counters r WHERE r.key='tenant:auto:'||t.id||':audit-attempt:'||?) ORDER BY t.id LIMIT 10",(datetime.now(timezone.utc).isoformat(),week)).fetchall()
        selected=None
        for row in rows:
            t=row[0]
            if not tenant_autopilot.gate(c,t):continue
            url=scheduled_url(c,t)
            if not url:continue
            if not omni2.quota(c,1):return
            if commercial_growth.reserve_once(c,tenant_autopilot.key(t,"audit-attempt:"+week)):
                selected=(t,url);break
    if not selected:return
    t,url=selected
    with db() as c:
        if not tenant_autopilot.gate(c,t) or scheduled_url(c,t)!=url:return
    result=await omni2.inspect(url)
    with db() as c:
        if not tenant_autopilot.gate(c,t) or scheduled_url(c,t)!=url:return
        if result["scores"]:save(c,t,"audit",json.dumps(result,ensure_ascii=False,indent=2))
        tenant_autopilot.set_value(c,t,"audit-result:"+week,1 if result["scores"] else -1)
