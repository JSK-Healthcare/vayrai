"""Owner-authorised internal JSK enterprise pilot, isolated from paid tenants.
Dedicated encrypted records on the verified persistent mount. No commercial
ledger writes, fabricated entitlements, patient data, or external publication.
"""
import asyncio,json,os,sqlite3,time
from contextlib import contextmanager
from datetime import datetime,timezone,date,timedelta
from pathlib import Path
import httpx
from . import workforce,nexus_intelligence,omni4,research_live
SCOPE="pilot:jsk-healthcare-software"
DOMAIN="https://www.jskhealthcare.co.za"
PROFILE={"business":"JSK Healthcare","website":DOMAIN,"division":"HIMS, CIMS and healthcare software",
 "market":"South Africa","model":"B2B healthcare technology","objective":"Qualified software demonstrations and enterprise sales",
 "audiences":["Hospital executives and IT managers","Clinic owners and operations managers","Doctors and practice managers","Healthcare finance and procurement teams"],
 "products":["HIMS","CIMS","Electronic health records","Medical billing","Telemedicine","Healthcare analytics"],
 "rules":["No patient or clinical data","No clinical decisions","No claims of certification, integration or results without verification","No external publishing, outreach or spending without authorisation"],
 "entitlement":"Internal owner enterprise pilot; no paid subscription"}
METRICS={"qualified_enquiries":"Qualified enquiries","demos":"Completed demonstrations","proposals":"Proposals issued","contracts":"Contracts signed","retained_accounts":"Retained accounts","revenue_zar":"Revenue (ZAR)","delivery_cost_zar":"Delivery cost (ZAR)","marketing_cost_zar":"Marketing cost (ZAR)"}
PATHS=("/", "/products/hmis","/products/cmis","/products/ehr","/medical-billing","/contact")
MISSIONS={
 "acquisition":("growth","linkedin","Hospital and clinic demo acquisition",[
 "Create distinct HIMS and CIMS landing-page briefs for hospital IT and clinic operators.",
 "CTA: Request a healthcare software demonstration. Qualify facility type, location, user count and procurement timeline; never ask for patient details.",
 "Measure qualified enquiries, completed demos, proposals and contracts separately."]),
 "creative":("campaign","website","Healthcare software campaign",[
 "Draft a HIMS workflow explainer, CIMS administrative checklist and medical billing FAQ.",
 "Use verified screenshots only; use synthetic clinical examples and never imply patient outcomes.",
 "Draft headline: Connect hospital and clinical administration with JSK Healthcare. CTA: Request a demonstration."]),
 "operations":("operations","website","Enterprise sales and implementation workflow",[
 "Assign an owner to each enquiry and record consent, facility requirements and next follow-up.",
 "Prepare an implementation discovery checklist: interoperability, training, access control, backup, migration and support.",
 "Keep technical due diligence and clinical validation under authorised human review."]),
 "financial":("profit","website","Healthcare software commercial economics",[
 "Track implementation and subscription revenue, delivery costs and support time separately.",
 "Compare contribution by HIMS and CIMS contract cohort; do not infer profit from revenue.",
 "Leave all unmeasured values blank; require approved budget before paid acquisition."])
}
def enabled():return os.getenv("JSK_ENTERPRISE_PILOT_ENABLED")=="true" and omni4.enabled()
def stamp():return datetime.now(timezone.utc).isoformat()
def day():return stamp()[:10]
@contextmanager
def store():
    mount=Path(os.getenv("VAYRAI_PERSISTENT_MOUNT","/nonexistent")).resolve()
    if not enabled() or not mount.is_mount() or not nexus_intelligence.knowledge_ready():raise ValueError("Pilot storage not ready")
    folder=mount/"private-enterprise-pilots"
    folder.mkdir(mode=0o700,exist_ok=True)
    folder.chmod(0o700)
    p=folder/"jsk-healthcare.sqlite3"
    if p.is_symlink():raise ValueError("Invalid pilot store")
    fd=os.open(p,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600);os.close(fd);p.chmod(0o600)
    c=sqlite3.connect(p,timeout=15,isolation_level=None);c.row_factory=sqlite3.Row
    try:
        c.execute("PRAGMA busy_timeout=15000")
        c.execute("CREATE TABLE IF NOT EXISTS pilot_records (id TEXT PRIMARY KEY, kind TEXT NOT NULL, created_at TEXT NOT NULL, ciphertext BLOB NOT NULL)")
        yield c
    finally:c.close()
def encode(ident,kind,data):
    return nexus_intelligence.cipher().encrypt(json.dumps({"scope":SCOPE,"id":ident,"kind":kind,"data":data},ensure_ascii=False,allow_nan=False).encode())
def decode(row):
    x=json.loads(nexus_intelligence.cipher().decrypt(row["ciphertext"]))
    if x["scope"]!=SCOPE or x["id"]!=row["id"] or x["kind"]!=row["kind"]:raise ValueError("Pilot record binding invalid")
    return x["data"]
def save(c,ident,kind,data,replace=False):
    sql="INSERT INTO pilot_records(id,kind,created_at,ciphertext) VALUES(?,?,?,?)"
    sql+=" ON CONFLICT(id) DO UPDATE SET ciphertext=excluded.ciphertext,created_at=excluded.created_at" if replace else " ON CONFLICT(id) DO NOTHING"
    c.execute(sql,(ident,kind,stamp(),encode(ident,kind,data)))
def records(c,kind,limit=12):
    return [decode(r) for r in c.execute("SELECT * FROM pilot_records WHERE kind=? ORDER BY created_at DESC,id LIMIT ?",(kind,limit))]
def build_mission(key):
    objective,channel,title,actions=MISSIONS[key]
    p=workforce.mission("services",objective,channel)
    p["business"]="JSK Healthcare — healthcare software"
    p["private_context"]=[{"kind":"brand","title":"Enterprise","body":PROFILE["division"]},{"kind":"product","title":"Offer","body":", ".join(PROFILE["products"])},{"kind":"objective","title":"Pilot objective","body":title},{"kind":"policy","title":"Review requirements","body":"; ".join(PROFILE["rules"])}]
    while workforce.next_task(p):workforce.advance(p)
    return {"key":key,"title":title,"actions":actions,"mission":p,"created_at":stamp(),"execution":"local specialist workflow; not model-generated","external_actions":0}
def establish():
    with store() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            save(c,"profile","profile",PROFILE)
            for key in MISSIONS:
                ident="initial:"+key
                if not c.execute("SELECT 1 FROM pilot_records WHERE id=?",(ident,)).fetchone():save(c,ident,"mission",build_mission(key))
            # Validate encryption and reject records relabelled into another identity.
            row=c.execute("SELECT * FROM pilot_records WHERE id='profile'").fetchone()
            assert decode(row)["website"]==DOMAIN
            try:decode({**dict(row),"id":"other"});raise AssertionError("binding not enforced")
            except ValueError:pass
            c.execute("COMMIT")
        except Exception:c.execute("ROLLBACK");raise
def normalise(values):
    from decimal import Decimal,InvalidOperation
    if not isinstance(values,dict) or set(values)!=set(METRICS):raise ValueError("Invalid measurement fields")
    out={}
    for k,v in values.items():
        if v is None or v=="":out[k]=None;continue
        if not isinstance(v,str) or len(v)>24:raise ValueError("Use numeric strings")
        try:n=Decimal(v)
        except InvalidOperation:raise ValueError("Invalid number") from None
        if not n.is_finite() or n<0 or n>1000000000000 or n.as_tuple().exponent< -2:raise ValueError("Invalid measurement")
        if not k.endswith("_zar") and n!=n.to_integral_value():raise ValueError("Counts must be whole numbers")
        out[k]=str(n)
    if all(v is None for v in out.values()):raise ValueError("Enter at least one actual measurement")
    return out
def record_baseline(period,values):
    d=date.fromisoformat(period)
    if d>=datetime.now(timezone.utc).date() or d<datetime.now(timezone.utc).date()-timedelta(days=730):raise ValueError("Choose a past 30-day period end within two years")
    data={"period_end":d.isoformat(),"values":normalise(values),"source":"owner-reported rolling 30-day aggregates","recorded_at":stamp()}
    with store() as c:save(c,"baseline:"+d.isoformat(),"baseline",data,replace=True)
    return data
def status():
    if not enabled():return {"status":"disabled"}
    with store() as c:
        p=records(c,"profile",1);m=records(c,"mission",12);cycles=records(c,"cycle",7);baseline=records(c,"baseline",12)
        return {"status":"active" if p else "initialising","profile":p[0] if p else None,"missions":m,
                "mission_count":int(c.execute("SELECT COUNT(*) FROM pilot_records WHERE kind='mission'").fetchone()[0]),
                "latest_cycle":cycles[0] if cycles else None,"baselines":baseline,"metric_labels":METRICS,
                "storage":"dedicated encrypted persistent store","model_inference":"Not enabled for this pilot; existing brand quota and authorisations remain separate","external_writes":0}
async def daily(db):
    with db() as c:
        if not enabled() or not omni4.gate(c):return {"status":"paused"}
    await asyncio.to_thread(establish)
    d=day()
    with store() as c:
        if c.execute("SELECT 1 FROM pilot_records WHERE id=?",("cycle:"+d,)).fetchone():return {"status":"already_recorded"}
    observations=[]
    async with httpx.AsyncClient(timeout=httpx.Timeout(10,connect=5),follow_redirects=False,trust_env=False) as client:
        for path in PATHS:
            started=time.monotonic()
            try:
                # Fixed public owned-site reads only, no crawling or credentials.
                async with client.stream("GET",DOMAIN+path) as r:
                    observations.append({"path":path,"http":r.status_code,"ms":round((time.monotonic()-started)*1000),"ok":r.status_code==200})
            except Exception as exc:observations.append({"path":path,"ok":False,"error":type(exc).__name__})
        market=None
        if research_live.ready():
            try:market=await research_live.market(client,"ZA")
            except Exception as exc:market={"status":"unavailable","error":type(exc).__name__}
    with db() as c:
        if not omni4.gate(c):return {"status":"paused"}
    with store() as c:
        baseline=records(c,"baseline",1)
        missing=[k for k in METRICS if not baseline or baseline[0]["values"].get(k) is None]
        priority="Investigate unsuccessful website observations" if any(not x["ok"] for x in observations) else ("Collect missing aggregate sales and financial baselines" if missing else "Review reported commercial baseline and prioritise qualified demonstrations")
        report={"observed_at":stamp(),"website":observations,"market":market,"priority":priority,"missing_metrics":missing,"external_writes":0,
                "note":"Public network observations are not SEO, clinical or commercial outcome certification."}
        save(c,"cycle:"+d,"cycle",report)
        week=datetime.now(timezone.utc).strftime("%G-W%V")
        if not c.execute("SELECT 1 FROM pilot_records WHERE id=?",("weekly:"+week,)).fetchone():save(c,"weekly:"+week,"mission",build_mission("acquisition"))
        count=c.execute("SELECT COUNT(*) FROM pilot_records WHERE kind='mission'").fetchone()[0]
    return {"status":"recorded","scope":SCOPE,"website_passed":sum(x["ok"] for x in observations),"website_total":len(observations),
            "market_indicators":len((market or {}).get("rows",[])),"missions":count,"missing_metrics":len(missing),"external_writes":0}
async def autonomous_work(db):
    """One daily public-context specialist package, with encrypted local fallback."""
    from . import commercial_growth, model_router
    if os.getenv("JSK_DAILY_AI_WORK_ENABLED")!="true" or not enabled():
        return {"status":"disabled"}
    d=day()
    with store() as c:
        if c.execute("SELECT 1 FROM pilot_records WHERE id=?",("work:"+d,)).fetchone():
            return {"status":"already_recorded"}
    with db() as c:
        if not omni4.gate(c):return {"status":"paused"}
        if not commercial_growth.reserve_once(c,"jsk:daily-ai-work:"+d):
            return {"status":"already_reserved"}
    keys=tuple(MISSIONS)
    objective=keys[date.fromisoformat(d).toordinal()%len(keys)]
    package=await asyncio.to_thread(build_mission,objective)
    package["day"]=d
    try:
        result=await model_router.run(db,"jsk_public_work",{"objective":objective},consent=True)
        package["model_output"]=result["result"]
        package["model_provider"]=result["provider"]
        package["execution"]="verified structured model output; internal draft, not external action"
    except (ValueError,RuntimeError):
        package["execution"]="local specialist fallback; approved model unavailable or quota exhausted"
    with db() as c:
        if not omni4.gate(c):return {"status":"paused_after_work"}
    with store() as c:
        save(c,"work:"+d,"mission",package)
    return {"status":"recorded","objective":objective,"model_used":"model_output" in package,"external_actions":0}

async def loop(db):
    await asyncio.sleep(20)
    while enabled():
        try:
            result=await daily(db)
            print("VAYRAI_JSK_PILOT "+json.dumps(result,sort_keys=True),flush=True)
            work=await autonomous_work(db)
            if work.get("status")=="recorded":print("VAYRAI_JSK_DAILY_WORK "+json.dumps(work,sort_keys=True),flush=True)
        except Exception as exc:print("VAYRAI_JSK_PILOT error="+type(exc).__name__,flush=True)
        await asyncio.sleep(3600)
