"""Read-only YouTube channel identity verification. No uploads or token retention.
Provider approval and customer OAuth are required; verified identity is not publishing access.
"""
import base64,hashlib,hmac,os,re,secrets,time
from urllib.parse import urlencode
import httpx
from . import tenant_social as base,pilot_access

CALLBACK=base.ORIGIN+"/portal/social/youtube/callback"
COOKIE="__Host-vayrai-youtube"
SCOPE="https://www.googleapis.com/auth/youtube.readonly"
TTL=86400

class IdentityCheckError(ValueError):
    """Fixed diagnostic reason. Never accepts provider response text."""

    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def provider_result(response, stage):
    try:
        return base.result(response)
    except (ValueError, httpx.HTTPError):
        raise IdentityCheckError(stage) from None

def ready(t=None):
    permitted=os.getenv("YOUTUBE_IDENTITY_APPROVED")=="true" or (os.getenv("YOUTUBE_PRIVATE_TEST_ENABLED")=="true" and t==pilot_access.ID and pilot_access.enabled())
    return base.enabled() and permitted and bool(re.fullmatch(r"[A-Za-z0-9._-]{10,200}\.apps\.googleusercontent\.com",os.getenv("YOUTUBE_CLIENT_ID",""))) and len(os.getenv("YOUTUBE_CLIENT_SECRET",""))>=12

def schema(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS youtube_oauth(state TEXT PRIMARY KEY,browser TEXT NOT NULL,tenant TEXT NOT NULL,expires INTEGER NOT NULL,verifier BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS youtube_identity(tenant TEXT NOT NULL,channel TEXT NOT NULL,evidence BLOB NOT NULL,observed TEXT NOT NULL,expires INTEGER NOT NULL,PRIMARY KEY(tenant,channel));""")
def clean(c):
    now=int(time.time())
    c.execute("DELETE FROM youtube_oauth WHERE expires<=?",(now,))
    c.execute("DELETE FROM youtube_identity WHERE expires<=?",(now,))
def cleanup():
    if not base.enabled():return
    with base.store() as c:schema(c);clean(c)
def start(t):
    if not ready(t):raise ValueError("YouTube authorisation unavailable")
    state,browser,verifier=(secrets.token_urlsafe(32) for _ in range(3))
    hashed=base.hashval(state)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    with base.store() as c:
        schema(c);clean(c)
        c.execute("BEGIN IMMEDIATE")
        try:
            c.execute("DELETE FROM youtube_oauth WHERE tenant=?",(t,))
            c.execute("INSERT INTO youtube_oauth VALUES(?,?,?,?,?)",(hashed,base.hashval(browser),t,int(time.time())+900,base.encode(t,"youtube-oauth:"+hashed,verifier)))
            c.execute("COMMIT")
        except Exception:c.execute("ROLLBACK");raise
    return "https://accounts.google.com/o/oauth2/v2/auth?"+urlencode({"client_id":os.environ["YOUTUBE_CLIENT_ID"],"redirect_uri":CALLBACK,"response_type":"code","scope":SCOPE,"state":state,"code_challenge":challenge,"code_challenge_method":"S256","access_type":"online","prompt":"select_account"}),browser
def take(state,browser):
    if not base.enabled() or not base.valid_nonce(state) or not base.valid_nonce(browser):raise IdentityCheckError("session_invalid")
    with base.store() as c:
        schema(c);clean(c);c.execute("BEGIN IMMEDIATE")
        try:
            r=c.execute("SELECT * FROM youtube_oauth WHERE state=?",(base.hashval(state),)).fetchone()
            if not r or not hmac.compare_digest(r["browser"],base.hashval(browser)):raise IdentityCheckError("session_expired")
            t=r["tenant"]
            if not ready(t):raise IdentityCheckError("pilot_unavailable")
            verifier=base.decode(t,"youtube-oauth:"+r["state"],r["verifier"])
            c.execute("DELETE FROM youtube_oauth WHERE state=?",(r["state"],));c.execute("COMMIT")
            return t,verifier
        except Exception:c.execute("ROLLBACK");raise

async def exchange(code,verifier,t=None):
    if not ready(t) or not isinstance(code,str) or not 1<=len(code)<=4096 or not base.valid_nonce(verifier):raise ValueError("Invalid authorisation")
    async with httpx.AsyncClient(timeout=15,follow_redirects=False,trust_env=False) as h:
        d=provider_result(await h.post("https://oauth2.googleapis.com/token",data={"code":code,"client_id":os.environ["YOUTUBE_CLIENT_ID"],"client_secret":os.environ["YOUTUBE_CLIENT_SECRET"],"redirect_uri":CALLBACK,"grant_type":"authorization_code","code_verifier":verifier}), "token_exchange_rejected")
        token=d.get("access_token")
        if not isinstance(token,str) or not 20<=len(token)<=8192 or SCOPE not in str(d.get("scope","")).split():raise IdentityCheckError("scope_missing")
        data=provider_result(await h.get("https://www.googleapis.com/youtube/v3/channels",headers=base.headers(token),params={"part":"snippet","mine":"true","maxResults":"10","fields":"items(id,snippet(title))"}), "channel_lookup_rejected")
        channels={}
        for x in data.get("items",[]):
            ident=x.get("id");label=(x.get("snippet") or {}).get("title")
            if isinstance(ident,str) and re.fullmatch(r"UC[A-Za-z0-9_-]{22}",ident) and isinstance(label,str) and label.strip():channels[ident]=label[:160]
        if not channels:raise IdentityCheckError("no_channel")
        # Do not persist the access token, request a refresh token or call upload endpoints.
        return channels
def save(t,channels):
    if not ready(t) or not isinstance(channels,dict) or not 1<=len(channels)<=10:raise ValueError("Invalid identity evidence")
    with base.store() as c:
        schema(c);clean(c);c.execute("BEGIN IMMEDIATE")
        try:
            c.execute("DELETE FROM youtube_identity WHERE tenant=?",(t,))
            for ident,label in channels.items():
                if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",ident) or not isinstance(label,str) or not 1<=len(label)<=160:raise ValueError("Invalid channel")
                c.execute("INSERT INTO youtube_identity VALUES(?,?,?,?,?)",(t,ident,base.encode(t,"youtube:"+ident,{"title":label}),base.stamp(),int(time.time())+TTL))
            c.execute("COMMIT")
        except Exception:c.execute("ROLLBACK");raise
def listing(t):
    if not ready(t):return []
    with base.store() as c:
        schema(c);clean(c)
        return [{"id":r["channel"],"title":base.decode(t,"youtube:"+r["channel"],r["evidence"])["title"],"observed":r["observed"]} for r in c.execute("SELECT * FROM youtube_identity WHERE tenant=? ORDER BY channel",(t,))]
def remove(t):
    if not base.enabled():raise ValueError("Social storage unavailable")
    with base.store() as c:
        schema(c);c.execute("DELETE FROM youtube_identity WHERE tenant=?",(t,));c.execute("DELETE FROM youtube_oauth WHERE tenant=?",(t,))
