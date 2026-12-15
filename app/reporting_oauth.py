"""Private one-shot Google reporting OAuth. No refresh/access tokens retained.
Only the entitled enterprise pilot may use this test; no public rollout.
"""
import os,re,time,secrets,hashlib,base64,hmac,json
from urllib.parse import urlencode
import httpx
from . import tenant_social as base,pilot_access,google_reporting as gr
CALLBACK=base.ORIGIN+"/portal/reporting/google/callback"
COOKIE="__Host-vayrai-reporting"
TTL=86400
def ready(t,kind):
    return (t==pilot_access.ID and pilot_access.enabled() and base.enabled()
            and os.getenv("GOOGLE_REPORTING_PRIVATE_TEST_ENABLED")=="true" and gr.ready(kind,t)
            and bool(re.fullmatch(r"[A-Za-z0-9._-]{10,200}\.apps\.googleusercontent\.com",os.getenv("GOOGLE_REPORTING_CLIENT_ID","")))
            and len(os.getenv("GOOGLE_REPORTING_CLIENT_SECRET",""))>=12)
def schema(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS reporting_oauth(state TEXT PRIMARY KEY,browser TEXT NOT NULL,tenant TEXT NOT NULL,expires INTEGER NOT NULL,payload BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS reporting_evidence(tenant TEXT NOT NULL,kind TEXT NOT NULL,expires INTEGER NOT NULL,payload BLOB NOT NULL,PRIMARY KEY(tenant,kind));""")
def clean(c):
    n=int(time.time())
    c.execute("DELETE FROM reporting_oauth WHERE expires<=?",(n,))
    c.execute("DELETE FROM reporting_evidence WHERE expires<=?",(n,))
def start(t,kind,prop,week):
    if not ready(t,kind):raise ValueError("Private reporting unavailable")
    prop=gr.property_id(kind,prop);gr.period(week)
    state,browser,verifier=(secrets.token_urlsafe(32) for _ in range(3))
    ident=base.hashval(state)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    with base.store() as c:
        schema(c);clean(c)
        c.execute("BEGIN IMMEDIATE")
        try:
            c.execute("DELETE FROM reporting_oauth WHERE tenant=?",(t,))
            c.execute("INSERT INTO reporting_oauth VALUES(?,?,?,?,?)",(ident,base.hashval(browser),t,int(time.time())+900,base.encode(t,"reporting-oauth:"+ident,{"kind":kind,"property":prop,"week":week,"verifier":verifier})))
            c.execute("COMMIT")
        except Exception:c.execute("ROLLBACK");raise
    return "https://accounts.google.com/o/oauth2/v2/auth?"+urlencode({"client_id":os.environ["GOOGLE_REPORTING_CLIENT_ID"],"redirect_uri":CALLBACK,"response_type":"code","scope":gr.SCOPES[kind],"state":state,"code_challenge":challenge,"code_challenge_method":"S256","access_type":"online","prompt":"select_account","include_granted_scopes":"false"}),browser
def take(state,browser):
    if not base.enabled() or not base.valid_nonce(state) or not base.valid_nonce(browser):raise ValueError("Invalid session")
    with base.store() as c:
        schema(c);clean(c);c.execute("BEGIN IMMEDIATE")
        try:
            r=c.execute("SELECT * FROM reporting_oauth WHERE state=?",(base.hashval(state),)).fetchone()
            if not r or not hmac.compare_digest(r["browser"],base.hashval(browser)):raise ValueError("Invalid session")
            t=r["tenant"];d=base.decode(t,"reporting-oauth:"+r["state"],r["payload"])
            if not ready(t,d["kind"]):raise ValueError("Private reporting unavailable")
            c.execute("DELETE FROM reporting_oauth WHERE state=?",(r["state"],));c.execute("COMMIT")
            return t,d
        except Exception:c.execute("ROLLBACK");raise
async def exchange(t,d,code,client=None):
    if not ready(t,d["kind"]) or not isinstance(code,str) or not 1<=len(code)<=4096 or not base.valid_nonce(d["verifier"]):raise ValueError("Invalid authorisation")
    async def run(h):
        r=await h.post("https://oauth2.googleapis.com/token",data={"code":code,"client_id":os.environ["GOOGLE_REPORTING_CLIENT_ID"],"client_secret":os.environ["GOOGLE_REPORTING_CLIENT_SECRET"],"redirect_uri":CALLBACK,"grant_type":"authorization_code","code_verifier":d["verifier"]})
        if not r.is_success:
            try:err=r.json().get("error")
            except (ValueError,AttributeError):err=None
            raise gr.ReportingFailure({"invalid_client":"oauth_client_rejected","invalid_grant":"oauth_code_rejected","unauthorized_client":"oauth_client_not_authorised"}.get(err,"oauth_token_exchange_failed") if isinstance(err,str) else "oauth_token_exchange_failed")
        try:data=base.result(r)
        except ValueError:raise gr.ReportingFailure("oauth_token_exchange_failed") from None
        token=data.get("access_token");scopes=str(data.get("scope","")).split()
        if not gr.valid_token(token) or gr.SCOPES[d["kind"]] not in scopes:raise gr.ReportingFailure("oauth_scope_missing")
        permission=await gr.discover_gsc(d["property"],token,scopes,h,tenant=t) if d["kind"]=="gsc" else None
        report=await gr.collect(d["kind"],d["property"],d["week"],token,scopes,client=h,tenant=t)
        return {**report,"property":d["property"],"observed":base.stamp(),**({"property_permission":permission} if permission else {})}
    if client is not None:return await run(client)
    async with httpx.AsyncClient(timeout=25,follow_redirects=False,trust_env=False) as h:return await run(h)
def save(t,report):
    kind=report["source"]
    if not ready(t,kind) or report.get("provenance")!="provider_response":raise ValueError("Invalid evidence")
    with base.store() as c:
        schema(c);clean(c)
        c.execute("INSERT INTO reporting_evidence VALUES(?,?,?,?) ON CONFLICT(tenant,kind) DO UPDATE SET expires=excluded.expires,payload=excluded.payload",(t,kind,int(time.time())+TTL,base.encode(t,"reporting:"+kind,report)))
def listing(t):
    if not any(ready(t,k) for k in gr.SCOPES):return []
    with base.store() as c:
        schema(c);clean(c)
        return [base.decode(t,"reporting:"+r["kind"],r["payload"]) for r in c.execute("SELECT * FROM reporting_evidence WHERE tenant=? ORDER BY kind",(t,)) if ready(t,r["kind"])]
def remove(t):
    if t!=pilot_access.ID or not base.enabled():raise ValueError("Unavailable")
    with base.store() as c:
        schema(c);c.execute("DELETE FROM reporting_oauth WHERE tenant=?",(t,));c.execute("DELETE FROM reporting_evidence WHERE tenant=?",(t,))
