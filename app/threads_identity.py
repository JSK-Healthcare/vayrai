"""Read-only Threads identity check. No token persistence or external publishing."""
import os,re,hmac,secrets,time
from urllib.parse import urlencode
import httpx
from . import tenant_social as base

CALLBACK=base.ORIGIN+"/portal/social/threads/callback"
COOKIE="__Host-vayrai-threads"
TTL=86400
def ready():
    return base.enabled() and os.getenv("THREADS_IDENTITY_APPROVED")=="true" and base.valid_id(os.getenv("THREADS_APP_ID","")) and len(os.getenv("THREADS_APP_SECRET",""))>=20
def schema(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS threads_oauth(state TEXT PRIMARY KEY,browser TEXT NOT NULL,tenant TEXT NOT NULL,expires INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS threads_identity(tenant TEXT PRIMARY KEY,identity BLOB NOT NULL,observed TEXT NOT NULL,expires INTEGER NOT NULL);""")
def clean(c):
    now=int(time.time());c.execute("DELETE FROM threads_oauth WHERE expires<=?",(now,));c.execute("DELETE FROM threads_identity WHERE expires<=?",(now,))
def cleanup():
    if base.enabled():
        with base.store() as c:schema(c);clean(c)
def start(t):
    if not ready():raise ValueError("Threads approval unavailable")
    state,browser=secrets.token_urlsafe(32),secrets.token_urlsafe(32)
    with base.store() as c:
        schema(c);clean(c)
        c.execute("BEGIN IMMEDIATE")
        try:
            c.execute("DELETE FROM threads_oauth WHERE tenant=?",(t,))
            c.execute("INSERT INTO threads_oauth VALUES(?,?,?,?)",(base.hashval(state),base.hashval(browser),t,int(time.time())+900))
            c.execute("COMMIT")
        except Exception:c.execute("ROLLBACK");raise
    return "https://threads.com/oauth/authorize?"+urlencode({"client_id":os.environ["THREADS_APP_ID"],"redirect_uri":CALLBACK,"scope":"threads_basic","response_type":"code","state":state}),browser
def take(state,browser):
    if not ready() or not base.valid_nonce(state) or not base.valid_nonce(browser):raise ValueError("Invalid authorisation")
    with base.store() as c:
        schema(c);clean(c);c.execute("BEGIN IMMEDIATE")
        try:
            row=c.execute("SELECT * FROM threads_oauth WHERE state=?",(base.hashval(state),)).fetchone()
            if not row or not hmac.compare_digest(row["browser"],base.hashval(browser)):raise ValueError("Authorisation expired")
            c.execute("DELETE FROM threads_oauth WHERE state=?",(row["state"],));c.execute("COMMIT");return row["tenant"]
        except Exception:c.execute("ROLLBACK");raise
def valid_identity(x):
    return isinstance(x,dict) and base.valid_id(x.get("id")) and isinstance(x.get("username"),str) and bool(re.fullmatch(r"[A-Za-z0-9._]{1,100}",x["username"]))
async def exchange(code):
    if not ready() or not isinstance(code,str) or not 1<=len(code)<=4096:raise ValueError("Invalid code")
    async with httpx.AsyncClient(timeout=15,follow_redirects=False,trust_env=False) as h:
        d=base.result(await h.post("https://graph.threads.net/oauth/access_token",data={"client_id":os.environ["THREADS_APP_ID"],"client_secret":os.environ["THREADS_APP_SECRET"],"grant_type":"authorization_code","redirect_uri":CALLBACK,"code":code}))
        token=d.get("access_token")
        if not isinstance(token,str) or not 20<=len(token)<=8192:raise ValueError("No access token")
        x=base.result(await h.get("https://graph.threads.net/v1.0/me",headers=base.headers(token),params={"fields":"id,username"}))
        identity={"id":str(x.get("id","")),"username":x.get("username")}
        if not valid_identity(identity) or str(d.get("user_id",""))!=identity["id"]:raise ValueError("Identity mismatch")
        return identity
def save(t,x):
    if not ready() or not valid_identity(x):raise ValueError("Invalid identity")
    with base.store() as c:
        schema(c);clean(c)
        c.execute("INSERT INTO threads_identity VALUES(?,?,?,?) ON CONFLICT(tenant) DO UPDATE SET identity=excluded.identity,observed=excluded.observed,expires=excluded.expires",(t,base.encode(t,"threads-identity",x),base.stamp(),int(time.time())+TTL))
def listing(t):
    if not ready():return []
    with base.store() as c:
        schema(c);clean(c)
        r=c.execute("SELECT identity,observed FROM threads_identity WHERE tenant=?",(t,)).fetchone()
        return [{**base.decode(t,"threads-identity",r["identity"]),"observed":r["observed"]}] if r else []
def remove(t):
    with base.store() as c:
        schema(c);c.execute("DELETE FROM threads_identity WHERE tenant=?",(t,));c.execute("DELETE FROM threads_oauth WHERE tenant=?",(t,))
