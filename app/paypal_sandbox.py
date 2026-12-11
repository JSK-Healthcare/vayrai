"""Standalone sandbox test service. Never imports production VAYRAI or uses live PayPal."""
import os, secrets, json, re, time, asyncio
from collections import deque
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
import httpx
from . import sandbox_ledger
from fastapi import FastAPI, Form, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from html import escape
from urllib.error import HTTPError
from scripts.paypal_sandbox_setup import provision_plans, request as sandbox_request, rid

BASE="https://api-m.sandbox.paypal.com"
PLANS={"professional":300}
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
WEBHOOK_URL="https://vayrai-paypal-sandbox.onrender.com/paypal/webhook"
REQUIRED_EVENTS={"PAYMENT.SALE.COMPLETED","PAYMENT.SALE.REFUNDED","PAYMENT.SALE.REVERSED","BILLING.SUBSCRIPTION.CREATED","BILLING.SUBSCRIPTION.ACTIVATED","BILLING.SUBSCRIPTION.CANCELLED","BILLING.SUBSCRIPTION.SUSPENDED","BILLING.SUBSCRIPTION.EXPIRED","BILLING.SUBSCRIPTION.PAYMENT.FAILED"}

def sandbox_credentials():
    # Render values pasted from a dashboard can include trailing newlines.
    raw=(os.getenv("PAYPAL_CLIENT_ID",""),os.getenv("PAYPAL_CLIENT_SECRET",""))
    creds=tuple(value.strip() for value in raw)
    if not all(creds) or any(any(ch.isspace() for ch in value) for value in creds):
        raise ValueError("Missing or malformed sandbox credentials")
    return creds

def provision_sandbox():
    # Only the separate, disabled sandbox service may run this one-time setup.
    if os.getenv("PAYPAL_MODE")!="sandbox" or os.getenv("PAYPAL_SANDBOX_PROVISION")!="true" or os.getenv("PAYPAL_SANDBOX_TEST_ENABLED")!="false":
        return
    if os.getenv("SANDBOX_BASE_URL","").rstrip("/")!=WEBHOOK_URL.removesuffix("/paypal/webhook"):
        print("VAYRAI sandbox provisioning blocked: unexpected service URL",flush=True)
        return
    try:
        creds=sandbox_credentials()
        print("VAYRAI sandbox OAuth credential formatting verified; surrounding whitespace normalized",flush=True)
        bearer,plans=provision_plans(creds)
        if set(plans)!={"PRO"} or any(not re.fullmatch(r"P-[A-Za-z0-9]+",p) for p in plans.values()):
            raise ValueError("Unexpected plan identifiers")
        data=sandbox_request("/v1/notifications/webhooks",bearer)
        hooks=data.get("webhooks")
        if not isinstance(hooks,list):raise ValueError("Unexpected webhook list")
        matches=[h for h in hooks if h.get("url")==WEBHOOK_URL]
        if len(matches)>1:raise ValueError("Duplicate webhooks")
        if matches:
            hook=matches[0]
        else:
            hook=sandbox_request("/v1/notifications/webhooks",bearer,{"url":WEBHOOK_URL,"event_types":[{"name":name} for name in sorted(REQUIRED_EVENTS)]},rid("webhook:"+WEBHOOK_URL))
        ident=hook.get("id","")
        if not re.fullmatch(r"[A-Za-z0-9-]{1,100}",ident):raise ValueError("Invalid webhook ID")
        verified=sandbox_request("/v1/notifications/webhooks/"+ident,bearer)
        subscribed={x.get("name") for x in verified.get("event_types",[])}
        if verified.get("url")!=WEBHOOK_URL or not (REQUIRED_EVENTS<=subscribed or "*" in subscribed):
            raise ValueError("Webhook configuration mismatch")
        # Plan and webhook identifiers are non-secret; never print token, response or credentials.
        print("VAYRAI sandbox provisioning verified: PAYPAL_PLAN_PRO="+plans["PRO"]+" PAYPAL_WEBHOOK_ID="+ident,flush=True)
    except HTTPError as e:
        print("VAYRAI sandbox provisioning failed: PayPal HTTP "+str(e.code),flush=True)
    except Exception:
        print("VAYRAI sandbox provisioning failed: configuration or verification error",flush=True)

@app.on_event("startup")
async def initial_setup():
    if os.getenv("PAYPAL_SANDBOX_PROVISION")=="true":
        await asyncio.to_thread(provision_sandbox)
    if sandbox_ledger.enabled():
        try:
            await asyncio.to_thread(sandbox_ledger.snapshot)
            print("VAYRAI durable sandbox ledger connected",flush=True)
        except sandbox_ledger.LedgerConnectionError as exc:
            print("VAYRAI durable sandbox ledger unavailable; reason="+str(exc)+"; no in-memory fallback",flush=True)
        except Exception:
            print("VAYRAI durable sandbox ledger unavailable; reason=snapshot_failed; no in-memory fallback",flush=True)

# Intentionally ephemeral, no real subscriber data or access activation.
records={}
events=set()
attempts=deque()
lock=asyncio.Lock()
def settings_ready():
    return os.getenv("PAYPAL_MODE")=="sandbox" and os.getenv("PAYPAL_SANDBOX_TEST_ENABLED")=="true" and len(os.getenv("SANDBOX_TEST_KEY",""))>=32 and all(os.getenv(k) for k in ("PAYPAL_CLIENT_ID","PAYPAL_CLIENT_SECRET","PAYPAL_WEBHOOK_ID","PAYPAL_PLAN_PRO")) and os.getenv("SANDBOX_BASE_URL","").startswith("https://")
def authorize(key):
    if not settings_ready():raise HTTPException(503,"Sandbox configuration incomplete")
    if not secrets.compare_digest(key,os.environ["SANDBOX_TEST_KEY"]):raise HTTPException(403,"Invalid test authorization")
async def token(c):
    r=await c.post(BASE+"/v1/oauth2/token",data={"grant_type":"client_credentials"},auth=sandbox_credentials())
    r.raise_for_status();return r.json()["access_token"]
def plan_ok(p,price):
    try:
        cycles=p["billing_cycles"];c=cycles[0];f=c["frequency"];v=c["pricing_scheme"]["fixed_price"]
        return len(cycles)==1 and p["status"]=="ACTIVE" and c["tenure_type"]=="REGULAR" and c["total_cycles"]==0 and f.get("interval_unit")=="MONTH" and f.get("interval_count")==1 and v["currency_code"]=="USD" and Decimal(v["value"])==Decimal(price) and Decimal(p.get("payment_preferences",{}).get("setup_fee",{}).get("value","0"))==0 and Decimal(p.get("taxes",{}).get("percentage","0"))==0
    except (KeyError,IndexError,TypeError,ValueError,InvalidOperation):return False
@app.middleware("http")
async def security(request,call_next):
    r=await call_next(request)
    r.headers.update({"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer","Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self' https://www.sandbox.paypal.com; frame-ancestors 'none'; base-uri 'none'","X-Robots-Tag":"noindex, nofollow"})
    return r
@app.get("/health")
async def health():return {"service":"vayrai-paypal-sandbox","mode":"sandbox","configured":settings_ready(),"live_payments":False}
@app.get("/",response_class=HTMLResponse)
async def home():
    return """<!doctype html><meta name=viewport content="width=device-width, initial-scale=1"><title>VAYRAI sandbox</title><style>body{font:17px system-ui;max-width:680px;margin:50px auto;padding:20px;color:#123;background:#eef8f6}input,select,button{padding:10px;margin:7px 0;max-width:95%}label{display:block}</style><h1>VAYRAI PayPal sandbox</h1><p>Operator-only test checkout. No real money, no live customer account, no production entitlement. When the durable ledger is enabled, signed events survive restarts; otherwise test records are temporary.</p><form method=post action=/checkout><label>Test authorization key <input type=password name=key required autocomplete=off></label><label>Plan <select name=plan><option value=professional>Professional — USD 300/month</option></select></label><label><input type=checkbox name=consent value=yes required> I will use a PayPal sandbox Personal account only.</label><button>Start sandbox checkout</button></form><form method=post action=/status><label>Test authorization key <input type=password name=key required autocomplete=off></label><button>Show test records</button></form>"""
@app.post("/checkout")
async def checkout(key:str=Form(...),plan:str=Form(...),consent:str=Form("")):
    authorize(key)
    if consent!="yes" or plan not in PLANS:raise HTTPException(422,"Invalid test request")
    if sandbox_ledger.enabled():
        try:
            if len(await asyncio.to_thread(sandbox_ledger.snapshot))>=50:
                raise HTTPException(429,"Sandbox test limit reached")
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503,"Durable sandbox ledger unavailable") from None
    async with lock:
        now=time.monotonic()
        while attempts and attempts[0]<now-3600:attempts.popleft()
        if len(attempts)>=5 or len(records)>=50:raise HTTPException(429,"Sandbox test limit reached")
        attempts.append(now)
    try:
        plan_id=os.environ["PAYPAL_PLAN_PRO"]
        if not re.fullmatch(r"P-[A-Za-z0-9]+",plan_id):raise ValueError()
        base=os.environ["SANDBOX_BASE_URL"].rstrip("/")
        async with httpx.AsyncClient(timeout=20,follow_redirects=False) as c:
            bearer=await token(c);headers={"Authorization":"Bearer "+bearer}
            r=await c.get(BASE+"/v1/billing/plans/"+plan_id,headers=headers);r.raise_for_status()
            if not plan_ok(r.json(),PLANS[plan]):raise ValueError()
            r=await c.post(BASE+"/v1/billing/subscriptions",headers={**headers,"PayPal-Request-Id":secrets.token_hex(16)},json={"plan_id":plan_id,"application_context":{"brand_name":"VAYRAI SANDBOX","user_action":"SUBSCRIBE_NOW","return_url":base+"/return","cancel_url":base+"/cancel"}})
            r.raise_for_status();d=r.json();ident=d["id"]
            approve=next(x["href"] for x in d["links"] if x["rel"]=="approve")
            u=urlsplit(approve)
            if u.scheme!="https" or u.netloc!="www.sandbox.paypal.com":raise ValueError()
        if sandbox_ledger.enabled():
            try:
                await asyncio.to_thread(sandbox_ledger.add_subscription,ident,plan)
            except Exception:
                raise HTTPException(503,"Durable sandbox ledger unavailable; do not retry checkout until reconciled") from None
        else:
            async with lock:records[ident]={"plan":plan,"state":"pending","verified_events":[]}
        return RedirectResponse(approve,status_code=303)
    except (httpx.HTTPError,ValueError,KeyError,StopIteration,TypeError):raise HTTPException(503,"Sandbox checkout unavailable; inspect plan settings") from None
@app.get("/return",response_class=HTMLResponse)
async def returned():return "<h1>Sandbox approval returned</h1><p>Return is not payment proof. Check the verified webhook test records.</p><a href='/'>Back</a>"
@app.get("/cancel",response_class=HTMLResponse)
async def cancelled():return "<h1>Sandbox checkout cancelled</h1><a href='/'>Back</a>"
@app.post("/status")
async def status(key:str=Form(...)):
    authorize(key)
    if sandbox_ledger.enabled():
        try:
            return {"sandbox_only":True,"ephemeral":False,"records":await asyncio.to_thread(sandbox_ledger.snapshot)}
        except Exception:
            raise HTTPException(503,"Durable sandbox ledger unavailable") from None
    async with lock:return {"sandbox_only":True,"ephemeral":True,"records":dict(records)}
@app.post("/paypal/webhook")
async def webhook(request:Request):
    if not settings_ready():raise HTTPException(503,"Sandbox listener not configured")
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>100000:raise HTTPException(413,"Event too large")
    try:event=json.loads(raw)
    except (ValueError,UnicodeError):raise HTTPException(400,"Invalid event")
    if not isinstance(event,dict) or not isinstance(event.get("resource"),dict) or not isinstance(event.get("id"),str) or len(event["id"])>120:raise HTTPException(400,"Invalid event")
    required={"transmission_id":"paypal-transmission-id","transmission_time":"paypal-transmission-time","transmission_sig":"paypal-transmission-sig","cert_url":"paypal-cert-url","auth_algo":"paypal-auth-algo"}
    if any(not request.headers.get(h) for h in required.values()):raise HTTPException(403,"Missing signature")
    data={k:request.headers[h] for k,h in required.items()}
    data.update({"webhook_id":os.environ["PAYPAL_WEBHOOK_ID"],"webhook_event":event})
    try:
        async with httpx.AsyncClient(timeout=15,follow_redirects=False) as c:
            bearer=await token(c);r=await c.post(BASE+"/v1/notifications/verify-webhook-signature",headers={"Authorization":"Bearer "+bearer},json=data);r.raise_for_status()
            if r.json().get("verification_status")!="SUCCESS":raise HTTPException(403,"Invalid signature")
    except (httpx.HTTPError,ValueError,KeyError):raise HTTPException(503,"Verification unavailable") from None
    if sandbox_ledger.enabled():
        try:
            inserted=await asyncio.to_thread(sandbox_ledger.record,event)
            return {"received":True,"sandbox_only":True,"durable":True,"recorded":inserted}
        except Exception:
            raise HTTPException(503,"Durable sandbox ledger unavailable") from None
    eid=event["id"];kind=event.get("event_type");resource=event["resource"]
    ident=resource.get("billing_agreement_id") or (resource.get("id") if str(kind).startswith("BILLING.SUBSCRIPTION.") else None)
    async with lock:
        if eid in events:return {"received":True,"duplicate":True}
        if len(events)>=500:raise HTTPException(503,"Test event capacity reached")
        if isinstance(ident,str) and ident in records:
            rec=records[ident]
            rec["verified_events"].append(str(kind)[:100])
            if kind=="PAYMENT.SALE.COMPLETED":
                amount=resource.get("amount",{})
                try:good=amount.get("currency")=="USD" and Decimal(str(amount.get("total")))==Decimal(PLANS[rec["plan"]])
                except (InvalidOperation,TypeError,ValueError):good=False
                if good and rec["state"] not in ("cancelled","expired","suspended"):rec["state"]="sandbox_payment_verified"
            elif kind in ("BILLING.SUBSCRIPTION.CANCELLED","BILLING.SUBSCRIPTION.SUSPENDED","BILLING.SUBSCRIPTION.EXPIRED"):rec["state"]=kind.rsplit(".",1)[-1].lower()
            elif kind in ("BILLING.SUBSCRIPTION.PAYMENT.FAILED","PAYMENT.SALE.REFUNDED","PAYMENT.SALE.REVERSED"):rec["state"]="review_required"
        events.add(eid)
    return {"received":True,"sandbox_only":True}
