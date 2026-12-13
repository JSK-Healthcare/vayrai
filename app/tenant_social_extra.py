"""Additional subscriber networks: scoped Bluesky app-password and LinkedIn company OAuth.
Uses existing private mounted storage, separate tables and encrypted per-destination credentials.
"""
import asyncio, hashlib, hmac, json, os, re, secrets, time
from datetime import timedelta
from urllib.parse import urlencode, quote
import httpx
from . import tenant_social as base, tenant_autopilot

CALLBACK=base.ORIGIN+"/portal/social/linkedin/callback"
COOKIE="__Host-vayrai-linkedin"
B="https://bsky.social/xrpc/"
L="https://api.linkedin.com/rest/"
SCOPES="rw_organization_admin w_organization_social r_organization_social"
def li_ready():
    return base.enabled() and os.getenv("LINKEDIN_SUBSCRIBER_APPROVED")=="true" and bool(os.getenv("LINKEDIN_CLIENT_ID")) and bool(os.getenv("LINKEDIN_CLIENT_SECRET")) and bool(re.fullmatch(r"20[0-9]{2}(0[1-9]|1[0-2])",os.getenv("LINKEDIN_API_VERSION","")))
def bsky_ready():return base.enabled() and os.getenv("BLUESKY_SUBSCRIBER_ENABLED")=="true"
def db_schema(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS extra_accounts(
    tenant TEXT NOT NULL, provider TEXT NOT NULL, dest TEXT NOT NULL, label TEXT NOT NULL, secret BLOB NOT NULL,
    status TEXT NOT NULL, auto INTEGER NOT NULL, scanned TEXT, PRIMARY KEY(provider,dest));
    CREATE TABLE IF NOT EXISTS extra_jobs(tenant TEXT NOT NULL,provider TEXT NOT NULL,dest TEXT NOT NULL,day TEXT NOT NULL,
    state TEXT NOT NULL,receipt TEXT,metrics TEXT,observed TEXT,attempt TEXT,updated TEXT NOT NULL,
    PRIMARY KEY(tenant,provider,dest,day));
    CREATE TABLE IF NOT EXISTS li_oauth(state TEXT PRIMARY KEY,browser TEXT NOT NULL,tenant TEXT NOT NULL,expires INTEGER NOT NULL,stage TEXT NOT NULL,payload BLOB);
    """)
def valid_dest(p,d):
    return isinstance(d,str) and bool(re.fullmatch(r"did:plc:[a-z2-7]{24}" if p=="bluesky" else r"urn:li:organization:[0-9]{1,20}",d))
def secret_kind(p,d):return "extra:"+p+":"+d
def put(c,t,p,d,label,secret,auto):
    if not valid_dest(p,d):raise ValueError("Invalid destination")
    old=c.execute("SELECT tenant FROM extra_accounts WHERE provider=? AND dest=?",(p,d)).fetchone()
    if old and old["tenant"]!=t:raise ValueError("Destination belongs to another workspace")
    if not old and c.execute("SELECT COUNT(*) FROM extra_accounts WHERE tenant=? AND provider=?",(t,p)).fetchone()[0]>=3:raise ValueError("Three destinations per provider")
    c.execute("INSERT INTO extra_accounts(tenant,provider,dest,label,secret,status,auto) VALUES(?,?,?,?,?,'connected',?) ON CONFLICT(provider,dest) DO UPDATE SET label=excluded.label,secret=excluded.secret,status='connected',auto=excluded.auto",
        (t,p,d,label[:160],base.encode(t,secret_kind(p,d),secret),int(auto)))
def session_result(r):
    d=base.result(r)
    if not valid_dest("bluesky",d.get("did")) or not all(isinstance(d.get(k),str) and 20<=len(d[k])<=8192 for k in ("accessJwt","refreshJwt")) or d.get("active") is False:raise ValueError("Invalid session")
    return d
async def connect_bsky(t,handle,password,auto):
    # Only hosted Bluesky accounts, fixed service origin. Accept app passwords, never account passwords.
    if not bsky_ready() or not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,62}\.bsky\.social",handle.lower()) or not re.fullmatch(r"[a-z0-9]{4}(?:-[a-z0-9]{4}){3}",password):raise ValueError("Use a hosted .bsky.social handle and dedicated app password")
    async with httpx.AsyncClient(timeout=20,follow_redirects=False,trust_env=False) as h:
        d=session_result(await h.post(B+"com.atproto.server.createSession",json={"identifier":handle.lower(),"password":password}))
    if d.get("handle")!=handle.lower():raise ValueError("Handle mismatch")
    # Persist only app session credentials. The original app password is never retained.
    with base.store() as c:
        db_schema(c)
        c.execute("BEGIN IMMEDIATE")
        try:
            put(c,t,"bluesky",d["did"],d["handle"],{"access":d["accessJwt"],"refresh":d["refreshJwt"]},auto)
            c.execute("COMMIT")
        except Exception:c.execute("ROLLBACK");raise
def li_start(t):
    if not li_ready():raise ValueError("LinkedIn not configured")
    state=secrets.token_urlsafe(32);browser=secrets.token_urlsafe(32)
    with base.store() as c:
        db_schema(c);c.execute("DELETE FROM li_oauth WHERE expires<? OR tenant=?",(int(time.time()),t))
        c.execute("INSERT INTO li_oauth VALUES(?,?,?,?,?,NULL)",(base.hashval(state),base.hashval(browser),t,int(time.time())+900,"start"))
    return "https://www.linkedin.com/oauth/v2/authorization?"+urlencode({"response_type":"code","client_id":os.environ["LINKEDIN_CLIENT_ID"],"redirect_uri":CALLBACK,"state":state,"scope":SCOPES}),browser
def li_session(c,state,browser,stage):
    if not base.valid_nonce(state) or not base.valid_nonce(browser):raise ValueError("Invalid session")
    r=c.execute("SELECT * FROM li_oauth WHERE state=? AND expires>=? AND stage=?",(base.hashval(state),int(time.time()),stage)).fetchone()
    if not r or not hmac.compare_digest(r["browser"],base.hashval(browser)):raise ValueError("Session expired")
    return r
def li_take(state,browser):
    with base.store() as c:
        db_schema(c);c.execute("BEGIN IMMEDIATE")
        try:
            r=li_session(c,state,browser,"start");c.execute("UPDATE li_oauth SET stage='exchange' WHERE state=?",(r["state"],));c.execute("COMMIT");return r["tenant"]
        except Exception:c.execute("ROLLBACK");raise
def lh(token):return {"Authorization":"Bearer "+token,"LinkedIn-Version":os.environ["LINKEDIN_API_VERSION"],"X-Restli-Protocol-Version":"2.0.0"}
async def li_orgs(h,token):
    d=base.result(await h.get(L+"organizationAcls",headers=lh(token),params={"q":"roleAssignee","role":"ADMINISTRATOR","state":"APPROVED","count":50}))
    return {r.get("organization") for r in d.get("elements",[]) if r.get("state")=="APPROVED" and r.get("role")=="ADMINISTRATOR" and valid_dest("linkedin",r.get("organization"))}
async def li_exchange(t,state,browser,code):
    if not 1<=len(code)<=4096:raise ValueError("Invalid code")
    async with httpx.AsyncClient(timeout=20,follow_redirects=False,trust_env=False) as h:
        d=base.result(await h.post("https://www.linkedin.com/oauth/v2/accessToken",data={"grant_type":"authorization_code","code":code,"redirect_uri":CALLBACK,"client_id":os.environ["LINKEDIN_CLIENT_ID"],"client_secret":os.environ["LINKEDIN_CLIENT_SECRET"]}))
        token=d["access_token"]
        if not isinstance(token,str) or not 20<=len(token)<=8192 or int(d["expires_in"])<=0:raise ValueError("Invalid token")
        if d.get("scope") and not set(SCOPES.split()).issubset(set(d["scope"].replace(","," ").split())):raise ValueError("Permissions missing")
        secret={"access":token,"expires":int(time.time())+int(d["expires_in"])}
        # LinkedIn issues refresh tokens only to approved products.
        if isinstance(d.get("refresh_token"),str) and 20<=len(d["refresh_token"])<=8192:secret["refresh"]=d["refresh_token"]
        pages=[]
        for org in sorted(await li_orgs(h,token))[:20]:
            name=base.result(await h.get(L+"organizations/"+org.split(":")[-1],headers=lh(token))).get("localizedName")
            if isinstance(name,str) and name:pages.append({"id":org,"name":name[:160]})
    if not pages:raise ValueError("No administered company pages")
    with base.store() as c:
        db_schema(c);r=li_session(c,state,browser,"exchange")
        if r["tenant"]!=t:raise ValueError("Session mismatch")
        c.execute("UPDATE li_oauth SET stage='choose',payload=? WHERE state=?",(base.encode(t,"li:"+r["state"],{"pages":pages,"secret":secret}),r["state"]))
    return pages
def li_selection_tenant(state,browser):
    with base.store() as c:db_schema(c);return li_session(c,state,browser,"choose")["tenant"]
def li_choose(t,state,browser,org,auto):
    if not li_ready():raise ValueError("LinkedIn unavailable")
    with base.store() as c:
        db_schema(c);c.execute("BEGIN IMMEDIATE")
        try:
            r=li_session(c,state,browser,"choose")
            if r["tenant"]!=t:raise ValueError("Session mismatch")
            data=base.decode(t,"li:"+r["state"],r["payload"])
            page=next((x for x in data["pages"] if x["id"]==org),None)
            if not page:raise ValueError("Not authorised")
            put(c,t,"linkedin",org,page["name"],data["secret"],auto)
            c.execute("DELETE FROM li_oauth WHERE state=?",(r["state"],));c.execute("COMMIT")
        except Exception:c.execute("ROLLBACK");raise
def manage(t,p,d,action):
    if p not in ("bluesky","linkedin") or not valid_dest(p,d):raise ValueError("Invalid destination")
    with base.store() as c:
        db_schema(c)
        if action=="disconnect":c.execute("DELETE FROM extra_accounts WHERE tenant=? AND provider=? AND dest=?",(t,p,d))
        elif action in ("pause","resume"):
            if c.execute("UPDATE extra_accounts SET auto=? WHERE tenant=? AND provider=? AND dest=? AND status='connected'",(int(action=="resume"),t,p,d)).rowcount!=1:raise ValueError("Reconnect required")
        else:raise ValueError("Unknown action")
def listing(t):
    with base.store() as c:
        db_schema(c)
        accounts=[dict(x) for x in c.execute("SELECT provider,dest,label,status,auto FROM extra_accounts WHERE tenant=? ORDER BY provider,label",(t,))]
        jobs=[dict(x) for x in c.execute("SELECT provider,day,state,receipt,metrics,observed FROM extra_jobs WHERE tenant=? ORDER BY day DESC LIMIT 30",(t,))]
    for j in jobs:j["metrics"]=json.loads(j["metrics"]) if j["metrics"] else None
    return {"accounts":accounts,"jobs":jobs}
def claim(t,p,d,day):
    with base.store() as c:
        db_schema(c);c.execute("BEGIN IMMEDIATE")
        try:
            r=c.execute("SELECT * FROM extra_accounts WHERE tenant=? AND provider=? AND dest=? AND auto=1 AND status='connected'",(t,p,d)).fetchone()
            if not r or c.execute("SELECT 1 FROM extra_jobs WHERE tenant=? AND provider=? AND dest=? AND day=?",(t,p,d,day)).fetchone():c.execute("COMMIT");return None
            v=base.decode(t,secret_kind(p,d),r["secret"])
            c.execute("INSERT INTO extra_jobs(tenant,provider,dest,day,state,updated) VALUES(?,?,?,?,'claimed',?)",(t,p,d,day,base.stamp()));c.execute("COMMIT");return v,r["secret"]
        except Exception:c.execute("ROLLBACK");raise
def finish(t,p,d,day,state,receipt=None,reconnect=False,expected=None):
    with base.store() as c:
        db_schema(c);c.execute("UPDATE extra_jobs SET state=?,receipt=?,updated=? WHERE tenant=? AND provider=? AND dest=? AND day=? AND state='claimed'",(state,receipt,base.stamp(),t,p,d,day))
        if reconnect:c.execute("UPDATE extra_accounts SET status='reconnect',auto=0 WHERE tenant=? AND provider=? AND dest=? AND secret=?",(t,p,d,expected))
def save_refresh(t,p,d,previous,secret):
    blob=base.encode(t,secret_kind(p,d),secret)
    with base.store() as c:
        if c.execute("UPDATE extra_accounts SET secret=? WHERE tenant=? AND provider=? AND dest=? AND secret=? AND auto=1 AND status='connected'",(blob,t,p,d,previous)).rowcount!=1:raise ValueError("Connection changed")
    return blob
def still(t,p,d,blob):
    with base.store() as c:return bool(c.execute("SELECT 1 FROM extra_accounts WHERE tenant=? AND provider=? AND dest=? AND secret=? AND auto=1 AND status='connected'",(t,p,d,blob)).fetchone())
async def publish(db,t,p,d,day):
    if not (bsky_ready() if p=="bluesky" else li_ready()):return
    with db() as c:source=base.social_caption(c,t,day)
    if not source:return
    _,caption=source
    claimed=claim(t,p,d,day)
    if not claimed:return
    v,blob=claimed
    try:
        async with httpx.AsyncClient(timeout=20,follow_redirects=False,trust_env=False) as h:
            if p=="bluesky":
                r=await h.post(B+"com.atproto.server.refreshSession",headers=base.headers(v["refresh"]))
                if r.status_code in (400,401,403):finish(t,p,d,day,"review",reconnect=True,expected=blob);return
                data=session_result(r)
                if data["did"]!=d:raise ValueError("Session identity mismatch")
                v={"access":data["accessJwt"],"refresh":data["refreshJwt"]}
                blob=save_refresh(t,p,d,blob,v)
                # Limit to ASCII or Unicode code points well below the 300 grapheme cap; preserve CTA.
                short=caption.split("\n\nEnquire here:")[0][:190].rsplit(" ",1)[0].rstrip(".,;:")+"…"
                if "\n\nEnquire here:" in caption:short+="\n"+caption.split("\n\nEnquire here: ",1)[1]
                else:short+="\nContact our business to learn more."
                short=short[:300]
                record={"$type":"app.bsky.feed.post","text":short,"createdAt":base.stamp()}
                # Use a link facet for the fixed VAYRAI enquiry URL.
                if "\nhttps://www.vayrai.com/lead/" in short:
                    url=short.rsplit("\n",1)[1];start=len(short[:short.rfind("\n")+1].encode())
                    record["facets"]=[{"index":{"byteStart":start,"byteEnd":len(short.encode())},"features":[{"$type":"app.bsky.richtext.facet#link","uri":url}]}]
                with db() as c:allowed=tenant_autopilot.gate(c,t)
                if not allowed or not still(t,p,d,blob):raise ValueError("Paused")
                r=await h.post(B+"com.atproto.repo.createRecord",headers=base.headers(v["access"]),json={"repo":d,"collection":"app.bsky.feed.post","record":record})
                if r.status_code in (401,403):finish(t,p,d,day,"review",reconnect=True,expected=blob);return
                receipt=base.result(r).get("uri")
                if not isinstance(receipt,str) or not re.fullmatch(re.escape("at://"+d+"/app.bsky.feed.post/")+r"[a-zA-Z0-9._~:-]{1,100}",receipt):raise ValueError("Unverified receipt")
            else:
                if v["expires"]<=int(time.time())+60:
                    if not v.get("refresh"):finish(t,p,d,day,"review",reconnect=True,expected=blob);return
                    r=await h.post("https://www.linkedin.com/oauth/v2/accessToken",data={"grant_type":"refresh_token","refresh_token":v["refresh"],"client_id":os.environ["LINKEDIN_CLIENT_ID"],"client_secret":os.environ["LINKEDIN_CLIENT_SECRET"]})
                    if r.status_code in (400,401,403):finish(t,p,d,day,"review",reconnect=True,expected=blob);return
                    x=base.result(r);v={"access":x["access_token"],"expires":int(time.time())+int(x["expires_in"]),"refresh":x.get("refresh_token",v["refresh"])}
                    blob=save_refresh(t,p,d,blob,v)
                if d not in await li_orgs(h,v["access"]):finish(t,p,d,day,"review",reconnect=True,expected=blob);return
                with db() as c:allowed=tenant_autopilot.gate(c,t)
                if not allowed or not still(t,p,d,blob):raise ValueError("Paused")
                r=await h.post(L+"posts",headers=lh(v["access"]),json={"author":d,"commentary":caption,"visibility":"PUBLIC","distribution":{"feedDistribution":"MAIN_FEED","targetEntities":[],"thirdPartyDistributionChannels":[]},"lifecycleState":"PUBLISHED","isReshareDisabledByAuthor":False})
                if r.status_code in (401,403):finish(t,p,d,day,"review",reconnect=True,expected=blob);return
                receipt=r.headers.get("x-restli-id","")
                if r.status_code!=201 or not re.fullmatch(r"urn:li:(share|ugcPost):[0-9]{1,30}",receipt):raise ValueError("Unverified receipt")
        finish(t,p,d,day,"published",receipt)
    except Exception:finish(t,p,d,day,"review")
async def observe(db,t,p,d,day,receipt):
    with db() as c:
        if not tenant_autopilot.gate(c,t):return
    with base.store() as c:
        row=c.execute("SELECT secret FROM extra_accounts WHERE tenant=? AND provider=? AND dest=? AND status='connected'",(t,p,d)).fetchone()
        if not row:return
        v=base.decode(t,secret_kind(p,d),row["secret"])
    async with httpx.AsyncClient(timeout=15,follow_redirects=False,trust_env=False) as h:
        if p=="bluesky":
            if not bsky_ready():return
            x=base.result(await h.get("https://public.api.bsky.app/xrpc/app.bsky.feed.getPosts",params={"uris":receipt}))
            post=next((a for a in x.get("posts",[]) if a.get("uri")==receipt and a.get("author",{}).get("did")==d),{})
            vals={"reactions":post.get("likeCount"),"comments":post.get("replyCount"),"shares":post.get("repostCount")}
        else:
            if not li_ready() or v["expires"]<=int(time.time()):return
            x=base.result(await h.get(L+"socialActions/"+quote(receipt,safe=""),headers=lh(v["access"])))
            vals={"reactions":x.get("likesSummary",{}).get("totalLikes"),"comments":x.get("commentsSummary",{}).get("totalFirstLevelComments")}
        out={k:n for k,n in vals.items() if type(n) is int and n>=0}
    if out:
        with base.store() as c:c.execute("UPDATE extra_jobs SET metrics=?,observed=? WHERE tenant=? AND provider=? AND dest=? AND day=? AND receipt=?",(json.dumps(out),base.stamp(),t,p,d,day,receipt))
async def loop(db):
    while base.enabled():
        try:
            clock=base.now();day=clock.date().isoformat()
            with base.store() as c:
                db_schema(c)
                c.execute("DELETE FROM li_oauth WHERE expires<?",(int(time.time()),))
                c.execute("UPDATE extra_jobs SET state='review' WHERE state='claimed' AND updated<?",((clock-timedelta(minutes=10)).isoformat(),))
                accounts=[dict(x) for x in c.execute("SELECT a.tenant,a.provider,a.dest FROM extra_accounts a WHERE a.status='connected' AND a.auto=1 AND NOT EXISTS(SELECT 1 FROM extra_jobs j WHERE j.tenant=a.tenant AND j.provider=a.provider AND j.dest=a.dest AND j.day=?) ORDER BY COALESCE(a.scanned,'') LIMIT 20",(day,))]
                jobs=[dict(x) for x in c.execute("SELECT j.* FROM extra_jobs j JOIN extra_accounts a ON a.tenant=j.tenant AND a.provider=j.provider AND a.dest=j.dest WHERE j.state='published' AND a.status='connected' AND j.day>=? AND (j.attempt IS NULL OR j.attempt<?) ORDER BY COALESCE(j.attempt,'') LIMIT 15",((clock.date()-timedelta(days=7)).isoformat(),(clock-timedelta(hours=12)).isoformat()))]
            if clock.astimezone(tenant_autopilot.SAST).hour>=10:
                for a in accounts:
                    with base.store() as c:c.execute("UPDATE extra_accounts SET scanned=? WHERE tenant=? AND provider=? AND dest=?",(base.stamp(),a["tenant"],a["provider"],a["dest"]))
                    try:await publish(db,a["tenant"],a["provider"],a["dest"],day)
                    except Exception as exc:print("VAYRAI_EXTRA_SOCIAL publish_error="+type(exc).__name__,flush=True)
            for j in jobs:
                with base.store() as c:c.execute("UPDATE extra_jobs SET attempt=? WHERE tenant=? AND provider=? AND dest=? AND day=?",(base.stamp(),j["tenant"],j["provider"],j["dest"],j["day"]))
                try:await observe(db,j["tenant"],j["provider"],j["dest"],j["day"],j["receipt"])
                except Exception:pass
        except Exception as exc:print("VAYRAI_EXTRA_SOCIAL error="+type(exc).__name__,flush=True)
        await asyncio.sleep(300)
def self_check():
    assert valid_dest("bluesky","did:plc:"+"a"*24)
    assert valid_dest("linkedin","urn:li:organization:123")
    assert not valid_dest("linkedin","urn:li:person:123")
    with base.store() as c:
        db_schema(c)
        assert c.execute("SELECT COUNT(*) FROM extra_accounts").fetchone() is not None
    print("VAYRAI_EXTRA_SOCIAL self_check=passed bluesky="+str(bsky_ready()).lower()+" linkedin="+str(li_ready()).lower(),flush=True)
async def run(db):
    self_check()
    await loop(db)
