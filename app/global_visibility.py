"""Bounded first-party global visibility checks. No customer data or paid APIs."""
import asyncio
import hashlib
import json
import os
import socket
import ssl
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from xml.etree import ElementTree
import httpx

KEY = "9c47c638af224a92a4fbc69e3d7b5e81"  # public IndexNow ownership token
HOSTS = {"vayrai.com", "www.vayrai.com"}
LANGUAGES = ("en","es","fr","pt","de")
PUBLIC_PATHS = ("/","/assessment","/subscription","/workforce","/growth-director","/growth-director/insights","/guides/business-automation","/partners","/newsletter","/omni3","/omni4","/blog")
CHECKS = ("/","/robots.txt","/sitemap.xml","/llms.txt","/blog","/blog/rss.xml","/subscription","/privacy","/terms","/health")
STATE = {"checked_at":None,"checks":[],"indexnow":"awaiting first check","sitemap_urls":0,"source":"Single deployment region; not a global availability guarantee"}

def origin(candidate):
    try:
        p=urlsplit(candidate.strip())
        if p.scheme=="https" and p.netloc in HOSTS and p.path in ("","/") and not p.query and not p.fragment:
            return "https://"+p.netloc
    except (ValueError,AttributeError):
        pass
    return "https://vayrai.com"

def eligible(path):
    from . import editorial_library
    if path.startswith("/blog/"):
        return path[6:] in editorial_library.BY_SLUG
    return path in PUBLIC_PATHS or path in ("/markets","/omni2") or path.startswith("/growth-director/insights/") or path in tuple("/campaign/"+l for l in LANGUAGES)

def snapshot():
    return dict(STATE)

async def get_owned(client,url):
    for _ in range(5):
        p=urlsplit(url)
        if p.scheme!="https" or p.netloc not in HOSTS or p.query or p.fragment:
            raise ValueError("Unexpected redirect")
        r=await client.get(url)
        if r.status_code not in (301,302,303,307,308):
            return r
        url=urljoin(url,r.headers.get("location",""))
    raise ValueError("Redirect limit")

def sitemap_urls(body,base):
    root=ElementTree.fromstring(body)
    if root.tag!="{http://www.sitemaps.org/schemas/sitemap/0.9}urlset":
        raise ValueError("Invalid sitemap")
    out=[]
    for node in root.findall("{*}url/{*}loc"):
        value=(node.text or "").strip()
        p=urlsplit(value)
        if p.scheme=="https" and p.netloc==urlsplit(base).netloc and not p.query and not p.fragment and eligible(p.path):
            out.append(value)
    return sorted(set(out))[:500]

def read_state(path):
    try:
        return json.loads(path.read_text())
    except (OSError,ValueError):
        return {}

def save_state(path,value):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(value))
    temp.replace(path)

def failure_kind(exc):
    seen=set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc,socket.gaierror):return "DNS resolution"
        if isinstance(exc,ssl.SSLError):return "TLS certificate or handshake"
        if isinstance(exc,httpx.TimeoutException):return "HTTP timeout"
        exc=exc.__cause__ or exc.__context__
    return "Connection or response validation failure"

async def cycle(base,state_path):
    global STATE
    base=origin(base)
    checks=[]
    urls=[]
    async with httpx.AsyncClient(timeout=12,follow_redirects=False,trust_env=False,headers={"User-Agent":"VAYRAI-Visibility/1.0"}) as c:
        for path in CHECKS:
            started=time.monotonic()
            try:
                r=await get_owned(c,base+path)
                ok=r.status_code==200
                if path=="/robots.txt":ok=ok and "Sitemap: "+base+"/sitemap.xml" in r.text
                if path=="/sitemap.xml" and ok:
                    urls=sitemap_urls(r.content,base)
                    ok=bool(urls) and base+"/" in urls
                if path=="/llms.txt":ok=ok and r.text.startswith("# VAYRAI")
                if path=="/blog/rss.xml":ok=ok and "<rss" in r.text
                if path=="/health" and ok:ok=r.json().get("status")=="ok"
                checks.append({"path":path,"host":urlsplit(base).netloc,"final_host":r.url.host,"http":r.status_code,"ok":ok,"ms":round((time.monotonic()-started)*1000),"error":None})
            except Exception as exc:
                checks.append({"path":path,"host":urlsplit(base).netloc,"http":None,"ok":False,"ms":round((time.monotonic()-started)*1000),"error":failure_kind(exc)})
        canonical_checks=list(checks)
        alternate="https://"+next(host for host in HOSTS if host!=urlsplit(base).netloc)
        for path in ("/","/robots.txt","/sitemap.xml"):
            started=time.monotonic()
            try:
                r=await get_owned(c,alternate+path)
                checks.append({"path":path,"host":urlsplit(alternate).netloc,"final_host":r.url.host,"http":r.status_code,"ok":r.status_code==200,"ms":round((time.monotonic()-started)*1000),"error":None})
            except Exception as exc:
                checks.append({"path":path,"host":urlsplit(alternate).netloc,"http":None,"ok":False,"ms":round((time.monotonic()-started)*1000),"error":failure_kind(exc)})
        prior=read_state(state_path)
        notified=prior.get("notified",{})
        outcome="blocked until canonical homepage, robots and sitemap are reachable"
        # Notify on new URLs or changed stable HTML metadata/content; ignore consented variants
        # by using no cookies and strip scripts, form tokens, and transient UI from the fingerprint.
        changed={}
        if urls and all(x["ok"] for x in canonical_checks if x["path"] in ("/","/robots.txt","/sitemap.xml")):
            import re
            for url in urls[:40]:
                try:
                    r=await get_owned(c,url)
                    if r.status_code!=200 or "noindex" in r.headers.get("x-robots-tag","").lower():continue
                    html=r.text
                    main=re.search(r"<main\b[^>]*>(.*?)</main>",html,re.I|re.S)
                    part=main.group(1) if main else html
                    part=re.sub(r"<(?:script|style|form)\b[^>]*>.*?</(?:script|style|form)>","",part,flags=re.I|re.S)
                    part=re.sub(r"<[^>]+>"," ",part)
                    digest=hashlib.sha256(" ".join(part.split()).encode()).hexdigest()
                    if notified.get(url)!=digest:changed[url]=digest
                except Exception:continue
            if not changed:outcome="no new or changed eligible pages detected"
            elif os.getenv("VISIBILITY_INDEXNOW_ENABLED","true").lower()!="true":outcome="disabled"
            else:
                try:
                    key_url=base+"/"+KEY+".txt"
                    proof=await get_owned(c,key_url)
                    if proof.status_code!=200 or proof.url.host!=urlsplit(base).netloc or proof.text.strip()!=KEY:
                        outcome="ownership key not reachable"
                    elif time.time()-float(prior.get("attempt_at",0))<86400:
                        outcome="daily notification limit"
                    else:
                        # Persist before submitting; if storage is unavailable do not send repeatedly.
                        prior["attempt_at"]=time.time()
                        save_state(state_path,prior)
                        r=await c.post("https://api.indexnow.org/indexnow",json={"host":urlsplit(base).netloc,"key":KEY,"keyLocation":key_url,"urlList":list(changed)})
                        outcome="HTTP "+str(r.status_code)
                        if r.status_code in (200,202):
                            prior["notified"]={**notified,**changed}
                            save_state(state_path,prior)
                except Exception:outcome="notification unavailable or storage not writable"
        STATE={"checked_at":datetime.now(timezone.utc).isoformat(),"checks":checks,"indexnow":outcome,"sitemap_urls":len(urls),"source":"Single deployment region; not a global availability guarantee"}
        print("VAYRAI_VISIBILITY "+json.dumps(STATE,sort_keys=True),flush=True)

async def loop(base,state_path):
    await asyncio.sleep(20)
    while True:
        try:
            await cycle(base,Path(state_path))
        except Exception as exc:
            print("VAYRAI_VISIBILITY failed="+type(exc).__name__,flush=True)
        await asyncio.sleep(3600)
