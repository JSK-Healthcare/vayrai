"""Internal production read-only portal rendering check, in a separate process.
The temporary authentication fixture is never issued to an actual browser or
stored in production. Real tenant eligibility, middleware, templates and data
reads run against the production configuration. No external requests or writes.
"""
import asyncio,json,os,re,secrets,sys
from contextlib import contextmanager
from datetime import timedelta
from unittest.mock import patch
import httpx

ROUTES=("/portal","/portal/onboarding","/portal/evidence","/portal/autopilot",
        "/portal/social","/portal/studio","/portal/nexus","/portal/nexus/intelligence",
        "/portal/omni","/portal/workforce","/portal/omni4","/portal/omni3",
        "/portal/omni2","/portal/growth","/portal/operations","/portal/growth-workbench","/portal/commerce")

def log(**d):
    print("VAYRAI_PRIVATE_READINESS "+json.dumps(d,sort_keys=True),flush=True)

async def run_child():
    await asyncio.sleep(20)
    if os.getenv("APP_ENV")!="production" or os.getenv("VAYRAI_DATABASE_BACKEND")!="postgres_commercial":return
    p=None
    try:
        p=await asyncio.create_subprocess_exec(sys.executable,"-m","app.private_readiness")
        await asyncio.wait_for(p.wait(),timeout=150)
        if p.returncode:log(status="not_verified",reason="child_failed")
    except (asyncio.TimeoutError,asyncio.CancelledError):
        if p and p.returncode is None:p.kill();await p.wait()
        if isinstance(sys.exc_info()[1],asyncio.CancelledError):raise
        log(status="not_verified",reason="timeout")
    except Exception as exc:log(status="not_verified",reason=type(exc).__name__)

async def check():
    from . import main,pilot_access,branded_mail
    if not (os.getenv("APP_ENV")=="production" and os.getenv("VAYRAI_DATABASE_BACKEND")=="postgres_commercial" and pilot_access.enabled()):
        raise RuntimeError("Production probe unavailable")
    release=os.getenv("RENDER_GIT_COMMIT","")
    release=release if re.fullmatch(r"[0-9a-f]{40}",release) else ""
    real_db=main.db
    token=secrets.token_urlsafe(32)
    token_hash=main.digest_token(token)
    with real_db() as c:
        if not pilot_access.eligible(c,pilot_access.ID):raise RuntimeError("Membership unavailable")
        tenant=dict(c.execute("SELECT * FROM tenants WHERE id=?",(pilot_access.ID,)).fetchone())
    # Overlay only a temporary, never-issued token for this subprocess.
    tenant["portal_token_hash"]=token_hash
    tenant["portal_token_expires_at"]=(main.now()+timedelta(minutes=5)).isoformat()
    class FixtureResult:
        def fetchone(self):return tenant.copy()
    class ReadOnly:
        def __init__(self,conn):self.conn=conn
        def execute(self,sql,params=()):
            if sql=="SELECT * FROM tenants WHERE portal_token_hash=?" and tuple(params)==(token_hash,):
                return FixtureResult()
            if not re.match(r"(?is)^\s*SELECT\b",sql):raise RuntimeError("Probe refused mutation")
            return self.conn.execute(sql,params)
    @contextmanager
    def guarded_db():
        with real_db() as c:
            c.execute("BEGIN")
            try:
                c.execute("SET TRANSACTION READ ONLY")
                yield ReadOnly(c)
            finally:c.execute("ROLLBACK")
    # Only these internal GETs are allowed. Outbound networking from HTTPX
    # is blocked in the child, including requests from any unexpected handler.
    transport=httpx.ASGITransport(app=main.app,raise_app_exceptions=False)
    class NoNetwork(httpx.AsyncBaseTransport):
        async def handle_async_request(self,request):raise RuntimeError("Outbound network refused")
    real_client=httpx.AsyncClient
    def blocked_client(*args,**kwargs):
        kwargs["transport"]=NoNetwork()
        return real_client(*args,**kwargs)
    results=[]
    with patch.object(main,"db",guarded_db),patch.object(httpx,"AsyncClient",blocked_client):
        async with real_client(transport=transport,base_url="https://www.vayrai.com",follow_redirects=False) as h:
            for path in ROUTES:
                try:
                    denied=await h.get(path)
                    allowed=await h.get(path,params={"token":token})
                    ok=denied.status_code==403 and allowed.status_code==200 and "brand-lockup" in allowed.text and "brand-system.css" in allowed.text
                    if path=="/portal/commerce":
                        ok=ok and "Shopify catalogue connection" in allowed.text and 'action="/portal/commerce/verify"' in allowed.text and 'name="consent" value="yes"' in allowed.text
                    results.append(ok)
                    log(release=release,route=path,status="passed" if ok else "not_verified",authenticated_fixture=allowed.status_code,anonymous=denied.status_code)
                except Exception as exc:
                    results.append(False);log(release=release,route=path,status="not_verified",reason=type(exc).__name__)
    mime=branded_mail.build("support@example.com","test@example.com","Test recovery","Synthetic archive")
    mime.add_attachment(b"synthetic",maintype="application",subtype="octet-stream",filename="test.fernet")
    mail=branded_mail.self_check() and any(p.get_filename()=="test.fernet" for p in mime.iter_attachments()) and any(p.get_content_type()=="image/png" for p in mime.walk())
    log(release=release,status="passed" if all(results) and mail else "not_verified",passed=sum(results),total=len(ROUTES),branded_mime=mail,scope="production read-only internal ASGI; temporary token lookup fixture, not real public login",external_actions=0)

if __name__=="__main__":
    try:asyncio.run(check())
    except Exception as exc:
        log(status="not_verified",reason=type(exc).__name__)
        raise SystemExit(1) from None
