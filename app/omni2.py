"""OMNI 2.0 public-site diagnostic. Fixed Google endpoint, no direct target fetching."""
import os,re,json,math
from datetime import datetime,timezone
import httpx
from . import nexus_intelligence,workforce,growth_scorecard,business_ops,omni
from urllib.parse import urlsplit
API="https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
CATEGORIES=("performance","accessibility","best-practices","seo")
def enabled():return os.getenv("OMNI2_ENABLED")=="true"
def audit_ready():return enabled() and os.getenv("OMNI2_PUBLIC_AUDIT_ENABLED")=="true"
def canonical(value):
    value=value.strip().lower()
    if len(value)>253 or not value:raise ValueError("Enter a public website hostname.")
    if "://" not in value:value="https://"+value
    u=urlsplit(value)
    host=u.hostname or ""
    if u.scheme!="https" or u.netloc!=host or u.path not in ("","/") or u.query or u.fragment or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}",host):
        raise ValueError("Use a public HTTPS hostname only, without credentials, ports, paths or query strings.")
    if host.endswith((".local",".localhost",".internal",".test",".invalid",".example",".onion",".lan",".home",".arpa")) or host.startswith(("localhost.","metadata.")):
        raise ValueError("Only public websites are supported.")
    return "https://"+host+"/"
def clean_report(payload,url):
    root=payload.get("lighthouseResult",{})
    if not isinstance(root,dict) or root.get("runtimeError"):raise ValueError("Website analysis did not complete.")
    categories=root.get("categories",{})
    scores={}
    for key in CATEGORIES:
        value=categories.get(key,{}).get("score")
        if isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value) and 0<=value<=1:scores[key]=round(100*value)
    if not scores:raise ValueError("No verified scores returned.")
    audits=root.get("audits",{})
    # Fixed audit keys and local interpretation; do not render remote HTML or instructions.
    checks={"document-title":"Add or improve the page title","meta-description":"Check search snippet description","image-alt":"Provide useful alternative text","link-text":"Use descriptive link text","viewport":"Check the mobile viewport","is-on-https":"Serve content securely","largest-contentful-paint":"Review main content load time","cumulative-layout-shift":"Reduce layout movement","total-blocking-time":"Reduce main-thread blocking"}
    problems=[]
    for key,label in checks.items():
        item=audits.get(key,{})
        score=item.get("score")
        if isinstance(score,(int,float)) and score<0.9:problems.append(label)
    return {"url":url,"scores":scores,"recommendations":problems,"fetched_at":datetime.now(timezone.utc).isoformat(),"source":"Google PageSpeed Insights / Lighthouse","note":"Single mobile lab run. Not search rankings, traffic, sales, market share or competitor pricing."}
async def inspect(url,client=None):
    url=canonical(url)
    async def run(c):
        params=[("url",url),("strategy","mobile"),*[("category",x) for x in CATEGORIES]]
        # Optional restricted project key; do not use the OAuth client secret.
        # Header transport keeps the key out of URLs and request logs.
        headers={"Accept":"application/json"}
        key=os.getenv("PAGESPEED_API_KEY","").strip()
        if key:
            if not re.fullmatch(r"[A-Za-z0-9_-]{20,200}",key):raise ValueError("Invalid API key configuration")
            headers["X-Goog-Api-Key"]=key
        async with c.stream("GET",API,params=params,headers=headers) as r:
            r.raise_for_status()
            raw=bytearray()
            async for chunk in r.aiter_bytes():
                raw.extend(chunk)
                if len(raw)>5_000_000:raise ValueError("Provider response too large.")
        return clean_report(json.loads(raw),url)
    try:
        if client is not None:return await run(client)
        async with httpx.AsyncClient(timeout=httpx.Timeout(55,connect=8),follow_redirects=False,trust_env=False) as c:return await run(c)
    except (httpx.HTTPError,ValueError,KeyError,TypeError,AttributeError):
        return {"url":url,"scores":{},"recommendations":[],"source":"Google PageSpeed Insights","note":"Live data unavailable; use the manual PageSpeed link. No results estimated."}
def quota(c,units):
    if not 1<=units<=2:raise ValueError("Maximum one competitor per audit.")
    key="omni2:audit:"+datetime.now(timezone.utc).date().isoformat()
    c.execute("BEGIN IMMEDIATE")
    try:
        row=c.execute("SELECT count FROM counters WHERE key=?",(key,)).fetchone()
        if (int(row[0]) if row else 0)+units>10:
            c.execute("ROLLBACK");return False
        c.execute("INSERT INTO counters(key,count) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET count=counters.count+?",(key,units,units))
        c.execute("COMMIT");return True
    except Exception:
        c.execute("ROLLBACK");raise
def paid_context(c,tenant):
    from . import pilot_access
    if not (pilot_access.eligible(c,tenant["id"]) or c.execute("SELECT 1 FROM payment_receipts WHERE tenant_id=?",(tenant["id"],)).fetchone()):raise ValueError("Verified payment or approved pilot required.")
    scope=workforce.scope_for(tenant["id"])
    return {"memory":nexus_intelligence.knowledge_ready(),"projects":omni.ready(),"scorecard":growth_scorecard.ready(),"operations":business_ops.eligible(c,tenant["id"]),"workforce":workforce.eligible(c,scope)}


def intake_key(tenant):
    import hashlib
    return 'omni2:intake:'+hashlib.sha256(tenant.encode()).hexdigest()
def intake_enabled(c,tenant):
    row=c.execute('SELECT count FROM counters WHERE key=?',(intake_key(tenant),)).fetchone()
    return enabled() and os.getenv('OMNI2_CRM_INTAKE_ENABLED')=='true' and bool(row and row[0]==1) and workforce.eligible(c,workforce.scope_for(tenant)) and bool(c.execute('SELECT 1 FROM payment_receipts WHERE tenant_id=?',(tenant,)).fetchone())
def set_intake(c,tenant,on):
    from . import pilot_access
    if tenant==pilot_access.ID and on:raise ValueError("Public intake disabled for healthcare pilot")
    if not enabled() or os.getenv('OMNI2_CRM_INTAKE_ENABLED')!='true':raise ValueError('Intake unavailable.')
    c.execute('INSERT INTO counters(key,count) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET count=excluded.count',(intake_key(tenant),int(on)))
