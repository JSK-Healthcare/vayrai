"""Tenant-scoped social delivery. Facebook Pages adapter; never personal-profile posting."""
import asyncio, hashlib, hmac, json, logging, os, re, secrets, sqlite3, time
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlencode
import httpx
from . import nexus_intelligence, tenant_autopilot, omni2

ORIGIN="https://www.vayrai.com"
CALLBACK=ORIGIN+"/portal/social/callback"
COOKIE="__Host-vayrai-social"
SCOPES=("pages_show_list","pages_read_engagement","pages_manage_posts")
# OAuth token exchange uses query parameters; never log HTTP request URLs.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
def enabled():
    return os.getenv("TENANT_SOCIAL_ENABLED")=="true" and tenant_autopilot.enabled() and nexus_intelligence.knowledge_ready()
def configured():
    return enabled() and bool(re.fullmatch(r"[0-9]{5,30}",os.getenv("META_APP_ID",""))) and len(os.getenv("META_APP_SECRET",""))>=20 and bool(re.fullmatch(r"[0-9]{5,30}",os.getenv("META_LOGIN_CONFIG_ID",""))) and bool(re.fullmatch(r"v[0-9]{2}\.0",os.getenv("META_GRAPH_VERSION","")))
def version():return os.environ["META_GRAPH_VERSION"]
def now():return datetime.now(timezone.utc)
def stamp():return now().isoformat()
def hashval(v):return hashlib.sha256(v.encode()).hexdigest()
def valid_id(v):return isinstance(v,str) and bool(re.fullmatch(r"[0-9]{5,30}",v))
def valid_nonce(v):return isinstance(v,str) and bool(re.fullmatch(r"[A-Za-z0-9_-]{43}",v))
def encode(t,kind,d):
    return nexus_intelligence.cipher().encrypt(json.dumps({"tenant":t,"kind":kind,"data":d},ensure_ascii=False).encode())
def decode(t,kind,blob):
    d=json.loads(nexus_intelligence.cipher().decrypt(blob))
    if d["tenant"]!=t or d["kind"]!=kind:raise ValueError("Record binding failed")
    return d["data"]

@contextmanager
def store():
    root=Path(os.getenv("VAYRAI_PERSISTENT_MOUNT","/nonexistent")).resolve()
    if not enabled() or not root.is_mount():raise ValueError("Social storage unavailable")
    folder=root/"private-social-connections"
    folder.mkdir(mode=0o700,exist_ok=True)
    if folder.is_symlink():raise ValueError("Invalid storage")
    folder.chmod(0o700)
    p=folder/"connections.sqlite3"
    fd=os.open(p,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600);os.close(fd);p.chmod(0o600)
    c=sqlite3.connect(p,timeout=10,isolation_level=None);c.row_factory=sqlite3.Row
    try:
        c.execute("PRAGMA busy_timeout=10000")
        c.executescript("""CREATE TABLE IF NOT EXISTS oauth(state TEXT PRIMARY KEY, browser TEXT NOT NULL, tenant TEXT NOT NULL, expires INTEGER NOT NULL, stage TEXT NOT NULL, payload BLOB);
        CREATE TABLE IF NOT EXISTS accounts(tenant TEXT NOT NULL, page TEXT NOT NULL UNIQUE, label TEXT NOT NULL, token BLOB NOT NULL, status TEXT NOT NULL, connected TEXT NOT NULL, auto INTEGER NOT NULL, scanned TEXT, PRIMARY KEY(tenant,page));
        CREATE TABLE IF NOT EXISTS jobs(tenant TEXT NOT NULL, page TEXT NOT NULL, day TEXT NOT NULL, studio_id TEXT NOT NULL, state TEXT NOT NULL, receipt TEXT, updated TEXT NOT NULL, metrics TEXT, observed TEXT, metrics_attempt TEXT, PRIMARY KEY(tenant,page,day));
        CREATE INDEX IF NOT EXISTS social_jobs_recent ON jobs(tenant,day);
        """)
        yield c
    finally:c.close()
def start(t):
    if not configured():raise ValueError("Meta developer configuration missing")
    state=secrets.token_urlsafe(32);browser=secrets.token_urlsafe(32)
    with store() as c:
        c.execute("DELETE FROM oauth WHERE expires<?",(int(time.time()),))
        c.execute("DELETE FROM oauth WHERE tenant=?",(t,))
        c.execute("INSERT INTO oauth VALUES(?,?,?,?,?,NULL)",(hashval(state),hashval(browser),t,int(time.time())+900,"start"))
    args={"client_id":os.environ["META_APP_ID"],"redirect_uri":CALLBACK,"state":state,"response_type":"code","override_default_response_type":"true","config_id":os.environ["META_LOGIN_CONFIG_ID"]}
    return "https://www.facebook.com/"+version()+"/dialog/oauth?"+urlencode(args),browser
def session(c,state,browser,stage):
    if not valid_nonce(state) or not valid_nonce(browser):raise ValueError("Authorisation session invalid")
    r=c.execute("SELECT * FROM oauth WHERE state=? AND stage=? AND expires>=?",(hashval(state),stage,int(time.time()))).fetchone()
    if not r or not hmac.compare_digest(r["browser"],hashval(browser)):raise ValueError("Authorisation session expired")
    return r
def take_callback(state,browser):
    with store() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            r=session(c,state,browser,"start")
            c.execute("UPDATE oauth SET stage='exchange' WHERE state=?",(r["state"],))
            c.execute("COMMIT")
            return r["tenant"]
        except Exception:c.execute("ROLLBACK");raise
def proof(token):return hmac.new(os.environ["META_APP_SECRET"].encode(),token.encode(),hashlib.sha256).hexdigest()
def api(path):return "https://graph.facebook.com/"+version()+"/"+path
def headers(token):return {"Authorization":"Bearer "+token}
def result(r):
    if not r.is_success:raise ValueError("Meta request rejected")
    d=r.json()
    if not isinstance(d,dict) or "error" in d:raise ValueError("Meta request rejected")
    return d
async def exchange(code):
    if not isinstance(code,str) or not 1<=len(code)<=4096:raise ValueError("Invalid authorisation code")
    async with httpx.AsyncClient(timeout=20,follow_redirects=False,trust_env=False) as c:
        x=result(await c.get(api("oauth/access_token"),params={"client_id":os.environ["META_APP_ID"],"client_secret":os.environ["META_APP_SECRET"],"redirect_uri":CALLBACK,"code":code}))
        short=x["access_token"]
        x=result(await c.get(api("oauth/access_token"),params={"grant_type":"fb_exchange_token","client_id":os.environ["META_APP_ID"],"client_secret":os.environ["META_APP_SECRET"],"fb_exchange_token":short}))
        token=x["access_token"]
        p=result(await c.get(api("me/permissions"),headers=headers(token),params={"appsecret_proof":proof(token)}))
        if not set(SCOPES).issubset({r.get("permission") for r in p.get("data",[]) if r.get("status")=="granted"}):raise ValueError("Required page permissions not granted")
        p=result(await c.get(api("me/accounts"),headers=headers(token),params={"fields":"id,name,access_token,tasks","limit":100,"appsecret_proof":proof(token)}))
        pages=[]
        for row in p.get("data",[]):
            pid=row.get("id");name=row.get("name");pt=row.get("access_token")
            tasks=set(row.get("tasks") or [])
            if not valid_id(pid) or not isinstance(name,str) or not isinstance(pt,str) or not 20<=len(pt)<=8192 or not tasks.intersection({"CREATE_CONTENT","PROFILE_PLUS_CREATE_CONTENT","MANAGE","PROFILE_PLUS_FULL_CONTROL"}):continue
            # Confirm page identity using the selected page token before showing it.
            check=result(await c.get(api(pid),headers=headers(pt),params={"fields":"id,name","appsecret_proof":proof(pt)}))
            if check.get("id")==pid:pages.append({"id":pid,"name":str(check.get("name") or name)[:160],"token":pt})
            if len(pages)>=20:break
        if not pages:raise ValueError("No eligible Facebook business pages returned")
        return pages
def save_choices(t,state,browser,pages):
    with store() as c:
        r=session(c,state,browser,"exchange")
        if r["tenant"]!=t:raise ValueError("Session mismatch")
        c.execute("UPDATE oauth SET stage='choose',payload=? WHERE state=?",(encode(t,"choices:"+r["state"],pages),r["state"]))
def choose(t,state,browser,page,automatic):
    if not valid_id(page):raise ValueError("Invalid page")
    with store() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            r=session(c,state,browser,"choose")
            if r["tenant"]!=t:raise ValueError("Session mismatch")
            pages=decode(t,"choices:"+r["state"],r["payload"])
            item=next((x for x in pages if x["id"]==page),None)
            if not item:raise ValueError("Page not authorised")
            if c.execute("SELECT 1 FROM accounts WHERE page=? AND tenant<>?",(page,t)).fetchone():raise ValueError("Page unavailable for this workspace")
            if not c.execute("SELECT 1 FROM accounts WHERE page=? AND tenant=?",(page,t)).fetchone() and c.execute("SELECT COUNT(*) FROM accounts WHERE tenant=?",(t,)).fetchone()[0]>=3:raise ValueError("Maximum three pages per workspace")
            c.execute("INSERT INTO accounts(tenant,page,label,token,status,connected,auto) VALUES(?,?,?,?,?,?,?) ON CONFLICT(tenant,page) DO UPDATE SET label=excluded.label,token=excluded.token,status='connected',connected=excluded.connected,auto=excluded.auto",
                      (t,page,item["name"],encode(t,"facebook:"+page,item["token"]),"connected",stamp(),int(automatic)))
            c.execute("DELETE FROM oauth WHERE state=?",(r["state"],))
            c.execute("COMMIT")
        except Exception:c.execute("ROLLBACK");raise
def selection_tenant(state,browser):
    with store() as c:return session(c,state,browser,"choose")["tenant"]
def disconnect(t,page):
    with store() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            c.execute("DELETE FROM accounts WHERE tenant=? AND page=?",(t,page))
            c.execute("DELETE FROM oauth WHERE tenant=?",(t,))
            c.execute("COMMIT")
        except Exception:c.execute("ROLLBACK");raise
def set_auto(t,page,allow):
    with store() as c:
        if c.execute("UPDATE accounts SET auto=? WHERE tenant=? AND page=? AND status='connected'",(int(allow),t,page)).rowcount!=1:raise ValueError("Connection not available")
def listing(t):
    if not enabled():return {"accounts":[],"jobs":[]}
    with store() as c:
        rows=[dict(r) for r in c.execute("SELECT page,label,status,connected,auto FROM accounts WHERE tenant=? ORDER BY label",(t,))]
        jobs=[dict(r) for r in c.execute("SELECT page,day,state,receipt,metrics,observed FROM jobs WHERE tenant=? ORDER BY day DESC LIMIT 30",(t,))]
    for j in jobs:
        j["metrics"]=json.loads(j["metrics"]) if j["metrics"] else None
    return {"accounts":rows,"jobs":jobs}
def totals(t,day):
    from . import tenant_social_extra
    rows=listing(t)["jobs"]+tenant_social_extra.listing(t)["jobs"]
    rows=sorted(rows,key=lambda x:x["day"],reverse=True)[:30]
    today=[x for x in rows if x["day"]==day]
    observed=[x for x in rows if x["state"]=="published" and x["metrics"] is not None]
    out={"published":sum(x["state"]=="published" for x in today),"review":sum(x["state"] in ("review","claimed") for x in today),"observed_posts":len(observed)}
    for k in ("reactions","comments","shares"):
        values=[x["metrics"][k] for x in observed if k in x["metrics"]]
        out[k]=sum(values) if values else None
    return out
def social_caption(c,t,day):
    if not tenant_autopilot.gate(c,t):return None
    ident=tenant_autopilot.post_id(t,day)
    r=c.execute("SELECT caption,state FROM studio_posts WHERE id=? AND tenant_id=?",(ident,t)).fetchone()
    if not r or r["state"] not in ("draft","auto_published"):return None
    # Only the automatically produced controlled template, never arbitrary customer text.
    text=r["caption"]
    if not isinstance(text,str) or not text.startswith("Considering your next step?") or len(text)>1800:return None
    info=c.execute("SELECT public_id FROM tenants WHERE id=?",(t,)).fetchone()
    if info and omni2.intake_enabled(c,t):text+="\n\nEnquire here: "+ORIGIN+"/lead/"+str(info["public_id"])
    else:text=text.replace("Submit an enquiry if you would like to discuss your needs.","Contact this business directly to discuss your needs.")
    return ident,text
def claim(t,page,day,ident):
    with store() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            r=c.execute("SELECT * FROM accounts WHERE tenant=? AND page=? AND status='connected' AND auto=1",(t,page)).fetchone()
            if not r or c.execute("SELECT 1 FROM jobs WHERE tenant=? AND page=? AND day=?",(t,page,day)).fetchone():c.execute("COMMIT");return None
            token=decode(t,"facebook:"+page,r["token"])
            c.execute("INSERT INTO jobs(tenant,page,day,studio_id,state,updated) VALUES(?,?,?,?,?,?)",(t,page,day,ident,"claimed",stamp()))
            c.execute("COMMIT");return token
        except Exception:c.execute("ROLLBACK");raise
def finish(t,page,day,state,receipt=None,revoked=False):
    with store() as c:
        c.execute("UPDATE jobs SET state=?,receipt=?,updated=? WHERE tenant=? AND page=? AND day=? AND state='claimed'",(state,receipt,stamp(),t,page,day))
        if revoked:c.execute("UPDATE accounts SET status='reconnect',auto=0 WHERE tenant=? AND page=?",(t,page))
def still_connected(t,page,token):
    with store() as c:
        r=c.execute("SELECT token FROM accounts WHERE tenant=? AND page=? AND status='connected' AND auto=1",(t,page)).fetchone()
        return bool(r and hmac.compare_digest(decode(t,"facebook:"+page,r["token"]),token))
async def publish(db,t,page,day):
    with db() as c:source=social_caption(c,t,day)
    if not source:return
    ident,caption=source
    token=claim(t,page,day,ident)
    if not token:return
    try:
        with db() as c:allowed=tenant_autopilot.gate(c,t)
        if not allowed or not still_connected(t,page,token):finish(t,page,day,"review");return
        async with httpx.AsyncClient(timeout=20,follow_redirects=False,trust_env=False) as c:
            r=await c.post(api(page+"/feed"),headers=headers(token),data={"message":caption,"appsecret_proof":proof(token)})
            if not r.is_success:
                try:revoked=r.json().get("error",{}).get("code") in (190,102)
                except Exception:revoked=False
                finish(t,page,day,"review",revoked=revoked);return
            receipt=result(r).get("id")
            if not isinstance(receipt,str) or not re.fullmatch(re.escape(page)+r"_[0-9]{5,40}",receipt):finish(t,page,day,"review");return
            finish(t,page,day,"published",receipt)
    except Exception:
        # Do not retry an ambiguous provider write.
        finish(t,page,day,"review")
async def metrics(db,t,page,receipt,day):
    with db() as c:
        if not tenant_autopilot.gate(c,t):return
    with store() as c:
        r=c.execute("SELECT token FROM accounts WHERE tenant=? AND page=? AND status='connected'",(t,page)).fetchone()
        if not r:return
        token=decode(t,"facebook:"+page,r["token"])
    try:
        async with httpx.AsyncClient(timeout=15,follow_redirects=False,trust_env=False) as c:
            d=result(await c.get(api(receipt),headers=headers(token),params={"fields":"id,reactions.limit(0).summary(true),comments.limit(0).summary(true),shares","appsecret_proof":proof(token)}))
        if d.get("id")!=receipt:return
        out={}
        for name in ("reactions","comments"):
            n=d.get(name,{}).get("summary",{}).get("total_count")
            if type(n) is int and n>=0:out[name]=n
        n=d.get("shares",{}).get("count")
        if type(n) is int and n>=0:out["shares"]=n
        if not out:return
        with store() as c:c.execute("UPDATE jobs SET metrics=?,observed=? WHERE tenant=? AND page=? AND day=? AND receipt=?",(json.dumps(out),stamp(),t,page,day,receipt))
    except (httpx.HTTPError,ValueError,TypeError,KeyError):return
def self_check():
    assert valid_nonce(secrets.token_urlsafe(32))
    assert valid_id("123456789") and not valid_id("123/ feed")
    assert CALLBACK.startswith(ORIGIN+"/portal/")
    if enabled():
        blob=encode("test-tenant-a","test","example")
        assert decode("test-tenant-a","test",blob)=="example"
        try:decode("test-tenant-b","test",blob)
        except ValueError:pass
        else:raise AssertionError("Cross-tenant record binding failed")
        with store() as c:
            for table in ("oauth","accounts","jobs"):
                c.execute("SELECT COUNT(*) FROM "+table).fetchone()
        print("VAYRAI_TENANT_SOCIAL self_check=passed",flush=True)
async def loop(db):
    self_check()
    print("VAYRAI_TENANT_SOCIAL ready meta_configured="+str(configured()).lower(),flush=True)
    while enabled():
        try:
            from . import youtube_identity,threads_identity
            youtube_identity.cleanup()
            threads_identity.cleanup()
            if configured():
                clock=now();day=clock.date().isoformat()
                with store() as c:
                    c.execute("DELETE FROM oauth WHERE expires<?",(int(time.time()),))
                    c.execute("UPDATE jobs SET state='review' WHERE state='claimed' AND updated<?",((clock-timedelta(minutes=10)).isoformat(),))
                    accounts=[dict(r) for r in c.execute("SELECT a.tenant,a.page FROM accounts a WHERE a.status='connected' AND a.auto=1 AND NOT EXISTS(SELECT 1 FROM jobs j WHERE j.tenant=a.tenant AND j.page=a.page AND j.day=?) ORDER BY COALESCE(a.scanned,''),a.tenant,a.page LIMIT 25",(day,))]
                    observations=[dict(r) for r in c.execute("SELECT j.tenant,j.page,j.receipt,j.day FROM jobs j JOIN accounts a ON a.tenant=j.tenant AND a.page=j.page WHERE j.state='published' AND a.status='connected' AND j.day>=? AND (j.metrics_attempt IS NULL OR j.metrics_attempt<?) ORDER BY COALESCE(j.metrics_attempt,''),j.day DESC LIMIT 15",((clock.date()-timedelta(days=7)).isoformat(),(clock-timedelta(hours=12)).isoformat()))]
                # Daily window starts 10:00 SAST; no burst catch-up of old posts.
                if clock.astimezone(tenant_autopilot.SAST).hour>=10:
                    for a in accounts:
                        try:
                            with store() as c:c.execute("UPDATE accounts SET scanned=? WHERE tenant=? AND page=?",(stamp(),a["tenant"],a["page"]))
                            await publish(db,a["tenant"],a["page"],day)
                        except Exception as exc:print("VAYRAI_SOCIAL publish_error="+type(exc).__name__,flush=True)
                for a in observations:
                    with store() as c:c.execute("UPDATE jobs SET metrics_attempt=? WHERE tenant=? AND page=? AND day=?",(stamp(),a["tenant"],a["page"],a["day"]))
                    await metrics(db,a["tenant"],a["page"],a["receipt"],a["day"])
        except Exception as exc:print("VAYRAI_SOCIAL error="+type(exc).__name__,flush=True)
        await asyncio.sleep(300)
