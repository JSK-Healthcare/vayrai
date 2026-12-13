"""Single owner-authorised complimentary customer account, separate from paid billing."""
import os,json,hmac,hashlib,secrets
from datetime import datetime,timezone,timedelta
import re

def client_email():
    return os.getenv('JSK_COMPLIMENTARY_CLIENT_EMAIL','').strip().lower()
def mailbox_configured():
    return bool(re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',client_email())) and len(client_email())<=180
ID="1a91f0ca6bb843a785613834efa71c05"
STATUS="complimentary"
PURPOSE="jsk-enterprise-pilot-v1"
def now():return datetime.now(timezone.utc)
def enabled():
    return (os.getenv("JSK_COMPLIMENTARY_CLIENT_ENABLED")=="true" and os.getenv("JSK_ENTERPRISE_PILOT_ENABLED")=="true"
            and os.getenv("APP_ENV")=="production" and os.getenv("VAYRAI_DATABASE_BACKEND")=="postgres_commercial"
            and mailbox_configured() and os.getenv("NEXUS_PUBLIC_DEMO_ONLY","false")!="true")
SIGNUP_ORIGINS={"https://www.vayrai.com","https://vayrai.com"}
CSRF_COOKIE="__Host-vayrai-jsk-signup"
def signup_request_valid(origin,fetch_site,cookie,submitted):
    # Privacy-preserving browsers can omit Origin or send "null" on a form
    # navigation. Require a fresh same-host double-submit token in every case.
    if origin not in SIGNUP_ORIGINS and origin not in (None,"null",""):return False
    if fetch_site not in (None,"","same-origin","none"):return False
    if not isinstance(cookie,str) or not isinstance(submitted,str):return False
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}",cookie) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",submitted):return False
    return hmac.compare_digest(cookie,submitted)

def matches(email):
    return enabled() and isinstance(email,str) and hmac.compare_digest(email.strip().lower().encode(),client_email().encode())
def is_pilot(t):
    try:return t["id"]==ID and t["status"]==STATUS
    except (KeyError,IndexError,TypeError):return False
def entitled(t,legacy_upgrade=False):
    if not is_pilot(t) or not enabled():return False
    try:
        a=json.loads(t["checkout_consent"])
        return (matches(t["email"]) and t["business"]=="JSK Healthcare" and t["plan"]=="professional"
                and not t["paused"] and t["subscription_id"] is None and t["paid_until"] is None
                and a["entitlement"]==PURPOSE and a["charge_usd"]=="0.00" and a["automatic_renewal"] is False
                and a["recurring_consent"] is False and ((a.get("permanent_access") is True and a["access_expires_at"] is None) or (legacy_upgrade and isinstance(a["access_expires_at"],str) and isinstance(datetime.fromisoformat(a["access_expires_at"]),datetime))))
    except (KeyError,IndexError,ValueError,TypeError):return False
def signup(c,email):
    # The email is taken from the dedicated authorised client mailbox configuration, not from a
    # caller-supplied address. Only a signed-in mailbox holder receives access.
    if not matches(email):return False
    from . import workforce,nexus_intelligence,jsk_pilot
    if not workforce.ready():raise ValueError("Pilot workspace not ready")
    c.execute("BEGIN IMMEDIATE")
    try:
        t=c.execute("SELECT * FROM tenants WHERE id=?",(ID,)).fetchone()
        if t:
            ok=entitled(t);c.execute("COMMIT");return ok
        # Never modify or replace an existing real subscriber.
        created=now()
        agreement={"entitlement":PURPOSE,"accepted_at":created.isoformat(),"access_expires_at":None,"permanent_access":True,
           "terms":True,"privacy_notice_acknowledged":True,"data_processing_terms":True,"business_authority":True,"charge_usd":"0.00",
           "automatic_renewal":False,"recurring_consent":False}
        c.execute("INSERT INTO tenants(id,email,business,plan,status,created_at,public_id,country_code,checkout_consent) VALUES(?,?,?,?,?,?,?,?,?)",
                  (ID,client_email(),"JSK Healthcare","professional",STATUS,created.isoformat(),secrets.token_urlsafe(12),"ZA",json.dumps(agreement)))
        profile=jsk_pilot.PROFILE
        facts=[("brand","JSK Healthcare software",profile["website"]+" — "+profile["division"]),
               ("product","Public software offerings",", ".join(profile["products"])),
               ("objective","Enterprise growth",profile["objective"]+"; "+", ".join(profile["audiences"])),
               ("policy","Pilot safeguards","; ".join(profile["rules"]))]
        for kind,title,body in facts:
            ident=hashlib.sha256((ID+kind).encode()).hexdigest()[:32]
            blob=nexus_intelligence.cipher().encrypt(json.dumps({"tenant":ID,"id":ident,"kind":kind,"title":title,"body":body}).encode())
            c.execute("INSERT INTO nexus_knowledge(id,tenant_id,ciphertext,created_at) VALUES(?,?,?,?)",(ident,ID,blob,created.isoformat()))
        # Import the four initial non-confidential mission templates into the
        # regular customer workforce. No model calls, clinical records or external writes.
        scope=workforce.scope_for(ID)
        for key in jsk_pilot.MISSIONS:
            mission=jsk_pilot.build_mission(key)["mission"]
            ident=hashlib.sha256((ID+":mission:"+key).encode()).hexdigest()[:32]
            blob=workforce._encode(mission,scope,ident,1)
            c.execute("INSERT INTO workforce_missions VALUES(?,?,?,?,?,?,?,?,?)",(ident,scope,1,mission["state"],blob,created.isoformat(),created.isoformat(),None,None))
        row=c.execute("SELECT * FROM tenants WHERE id=?",(ID,)).fetchone()
        if not entitled(row):raise ValueError("Pilot entitlement verification failed")
        if c.execute("SELECT 1 FROM payment_receipts WHERE tenant_id=?",(ID,)).fetchone():raise ValueError("Unexpected billing record")
        c.execute("COMMIT");return True
    except Exception:c.execute("ROLLBACK");raise
def upgrade_permanent(c):
    """Convert only the existing authorised zero-charge Professional account."""
    c.execute("BEGIN IMMEDIATE")
    try:
        t=c.execute("SELECT * FROM tenants WHERE id=?",(ID,)).fetchone()
        if not t or not entitled(t,legacy_upgrade=True) or c.execute("SELECT 1 FROM payment_receipts WHERE tenant_id=?",(ID,)).fetchone():
            c.execute("ROLLBACK");return False
        a=json.loads(t["checkout_consent"])
        if a.get("permanent_access") is not True or a.get("access_expires_at") is not None:
            a["permanent_access"]=True
            a["access_expires_at"]=None
            a["permanent_access_granted_at"]=now().isoformat()
            c.execute("UPDATE tenants SET checkout_consent=? WHERE id=?",(json.dumps(a),ID))
        row=c.execute("SELECT * FROM tenants WHERE id=?",(ID,)).fetchone()
        if not entitled(row):raise ValueError("Permanent entitlement verification failed")
        c.execute("COMMIT");return True
    except Exception:
        c.execute("ROLLBACK");raise

def eligible(c,tenant):
    if tenant!=ID:return False
    t=c.execute("SELECT * FROM tenants WHERE id=?",(ID,)).fetchone()
    return bool(t and entitled(t) and not c.execute("SELECT 1 FROM payment_receipts WHERE tenant_id=?",(ID,)).fetchone())
def self_check():
    # No account is provisioned or email sent by this test.
    assert not is_pilot({"id":"another","status":STATUS})
    assert not entitled({"id":ID,"status":STATUS})
    token=secrets.token_urlsafe(32)
    assert signup_request_valid("null","same-origin",token,token)
    assert signup_request_valid(None,None,token,token)
    assert signup_request_valid("https://www.vayrai.com","same-origin",token,token)
    assert not signup_request_valid("https://example.com","cross-site",token,token)
    assert not signup_request_valid(None,"cross-site",token,token)
    assert not signup_request_valid(None,None,None,token)
    assert not signup_request_valid(None,None,token,secrets.token_urlsafe(32))
    return {"status":"passed","single_account":True,"billing_writes":0,"signup_csrf_cases":7}
