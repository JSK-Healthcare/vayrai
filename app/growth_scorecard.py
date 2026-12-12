"""Tenant-scoped growth evidence and weekly review-first mission scheduling.

Reported measurements are never presented as independently verified business outcomes.
Only aggregate numeric data, no customer names, no model transmission.
"""
import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from . import nexus_intelligence, model_router
from cryptography.fernet import InvalidToken

METRICS={
 "revenue":("Revenue","currency",True,"profit"),
 "gross_profit":("Gross profit","currency",True,"profit"),
 "qualified_leads":("Qualified enquiries","count",True,"growth"),
 "sales":("Completed sales","count",True,"growth"),
 "repeat_sales":("Repeat customer sales","count",True,"growth"),
 "response_minutes":("Median response time","minutes",False,"operations"),
 "admin_hours":("Weekly administrative hours","hours",False,"operations"),
 "approved_content":("Approved content pieces","count",True,"campaign"),
}
CURRENCIES=("ZAR","USD","GBP","EUR","AUD","CAD","INR","NZD","AED","OTHER")
SCHEMA="""CREATE TABLE IF NOT EXISTS growth_measurements(
 scope TEXT NOT NULL, week TEXT NOT NULL, ciphertext BLOB NOT NULL,
 PRIMARY KEY(scope,week));
CREATE TABLE IF NOT EXISTS growth_schedule(
 scope TEXT PRIMARY KEY, industry TEXT NOT NULL, channel TEXT NOT NULL,
 enabled INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS workforce_tenant_runs(
 scope TEXT NOT NULL, week TEXT NOT NULL, mission_id TEXT NOT NULL,
 PRIMARY KEY(scope,week));
CREATE TABLE IF NOT EXISTS workforce_heartbeat(
 name TEXT PRIMARY KEY, observed_at TEXT NOT NULL);"""
def init(c):c.executescript(SCHEMA)
def ready():
    return (model_router.flag("GROWTH_SCORECARD_ENABLED") and nexus_intelligence.knowledge_ready()
            and model_router.flag("PRIVACY_TERMS_APPROVED"))
def utc():return datetime.now(timezone.utc)
def week_start():
    d=utc().date()
    return d-timedelta(days=d.weekday())
def check_week(week):
    d=date.fromisoformat(week)
    if d.weekday()!=0 or d>=week_start() or d<week_start()-timedelta(weeks=105):
        raise ValueError("Choose a completed Monday-start week in the last two years")
    return d.isoformat()
def normalize(values):
    if set(values)!=set(METRICS):raise ValueError("Invalid measurement fields")
    out={}
    for k,v in values.items():
        if v is None or v=="":out[k]=None;continue
        if not isinstance(v,str) or len(v)>24:raise ValueError("Invalid measurement")
        try:n=Decimal(v)
        except InvalidOperation:raise ValueError("Invalid measurement") from None
        if not n.is_finite() or abs(n)>Decimal("1000000000") or (k!="gross_profit" and n<0):
            raise ValueError("Invalid measurement")
        if METRICS[k][1]=="count" and n!=n.to_integral_value():raise ValueError("Use whole counts")
        if n.as_tuple().exponent < -2:raise ValueError("Use at most two decimal places")
        out[k]=format(n,"f")
    if all(v is None for v in out.values()):raise ValueError("Enter at least one actual measurement")
    return out
def save(c,scope,week,currency,values):
    if not ready():raise ValueError("Growth storage not enabled")
    if currency not in CURRENCIES:raise ValueError("Choose a currency")
    week=check_week(week);values=normalize(values)
    blob=nexus_intelligence.cipher().encrypt(json.dumps({"scope":scope,"week":week,"currency":currency,"values":values,"source":"subscriber_reported"},separators=(",",":")).encode())
    c.execute("BEGIN IMMEDIATE")
    try:
        if c.execute("SELECT 1 FROM growth_measurements WHERE scope=? AND week=?",(scope,week)).fetchone():
            raise ValueError("Week already recorded; original measurement retained")
        c.execute("INSERT INTO growth_measurements VALUES(?,?,?)",(scope,week,blob))
        c.execute("COMMIT")
    except Exception:c.execute("ROLLBACK");raise
def records(c,scope):
    if not ready():return []
    out=[]
    for r in c.execute("SELECT week,ciphertext FROM growth_measurements WHERE scope=? ORDER BY week",(scope,)):
        try:
            d=json.loads(nexus_intelligence.cipher().decrypt(r["ciphertext"]))
            if d["scope"]!=scope or d["week"]!=r["week"] or d["source"]!="subscriber_reported":raise ValueError()
            out.append(d)
        except (InvalidToken,ValueError,KeyError,TypeError):raise ValueError("Growth evidence integrity check failed") from None
    return out
def compare(baseline,recent):
    rows=[]
    for k,(label,unit,higher,objective) in METRICS.items():
        a,b=baseline["values"].get(k),recent["values"].get(k)
        same=unit!="currency" or baseline["currency"]==recent["currency"]
        row={"key":k,"label":label,"unit":baseline["currency"] if unit=="currency" else unit,"baseline":a,"recent":b,"delta":None,"percent":None,"direction":"unmeasured","objective":objective}
        if a is not None and b is not None and same:
            x,y=Decimal(a),Decimal(b)
            diff=y-x
            row["delta"]=format(diff,"+f")
            if x!=0:row["percent"]=format(diff/abs(x)*100,"+.1f")
            row["direction"]="unchanged" if diff==0 else "improved" if (diff>0)==higher else "declined"
        rows.append(row)
    return rows
def snapshot(c,scope):
    rs=records(c,scope)
    if len(rs)<2:return {"records":rs,"rows":[],"next_objective":"growth"}
    rows=compare(rs[0],rs[-1])
    # Prioritize the most adverse relative change, otherwise rotate through business goals.
    worse=[r for r in rows if r["direction"]=="declined"]
    objective=max(worse,key=lambda r:abs(Decimal(r["percent"] or "0")))["objective"] if worse else "growth"
    return {"records":rs,"rows":rows,"next_objective":objective}
def activity(c,tenant):
    # Count real records created by this platform; not proof of external conversions.
    end=week_start();start=end-timedelta(days=7)
    bounds=(tenant,start.isoformat(),end.isoformat())
    leads=c.execute("SELECT COUNT(*) FROM leads WHERE tenant_id=? AND created_at>=? AND created_at<?",bounds).fetchone()[0]
    content=c.execute("SELECT COUNT(*) FROM studio_posts WHERE tenant_id=? AND created_at>=? AND created_at<?",bounds).fetchone()[0]
    drafts=c.execute("SELECT COUNT(*) FROM workforce_missions WHERE scope=? AND created_at>=? AND created_at<? AND state IN ('awaiting_review','reviewed')",("tenant:"+tenant,start.isoformat(),end.isoformat())).fetchone()[0]
    return {"week":start.isoformat(),"enquiries":leads,"content_records":content,"completed_missions_created_in_week":drafts}
def set_schedule(c,scope,industry,channel,enabled):
    from . import workforce
    if not ready() or not workforce.eligible(c,scope):raise ValueError("Schedule unavailable")
    if industry not in workforce.INDUSTRIES or channel not in workforce.CHANNELS or type(enabled)!=bool:raise ValueError("Invalid schedule")
    c.execute("INSERT INTO growth_schedule VALUES(?,?,?,?) ON CONFLICT(scope) DO UPDATE SET industry=excluded.industry,channel=excluded.channel,enabled=excluded.enabled",(scope,industry,channel,int(enabled)))
def schedule(c):
    from . import workforce
    if not ready() or not workforce.worker_ready(c) or not model_router.flag("GROWTH_RECURRING_DRAFTS_ENABLED"):return None
    week=week_start().isoformat()
    # One new tenant mission per tick; select only eligible and not-yet-scheduled scopes.
    rows=c.execute("""SELECT s.* FROM growth_schedule s JOIN tenants t ON s.scope='tenant:'||t.id
       WHERE s.enabled=1 AND t.plan='professional' AND t.paused=0
       AND ((t.status IN ('active','cancelled') AND t.paid_until>?) OR t.status='complimentary') AND NOT EXISTS(SELECT 1 FROM workforce_tenant_runs r WHERE r.scope=s.scope AND r.week=?)
       ORDER BY s.scope LIMIT 20""",(utc().isoformat(),week)).fetchall()
    for r in rows:
        if not workforce.eligible(c,r["scope"]):continue
        try:
            objective=snapshot(c,r["scope"])["next_objective"]
            return workforce.create(c,r["scope"],r["industry"],objective,r["channel"],False,weekly_key=week)
        except ValueError:continue
    return None
def heartbeat(c):
    c.execute("INSERT INTO workforce_heartbeat VALUES('worker',?) ON CONFLICT(name) DO UPDATE SET observed_at=excluded.observed_at",(utc().isoformat(),))
def last_heartbeat(c):
    row=c.execute("SELECT observed_at FROM workforce_heartbeat WHERE name='worker'").fetchone()
    if not row:return {"observed":None,"recent":False}
    return {"observed":row[0],"recent":utc()-datetime.fromisoformat(row[0])<timedelta(minutes=5)}
