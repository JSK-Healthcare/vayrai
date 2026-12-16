"""Check production tag boundaries with intercepted third-party requests.
Never sends synthetic analytics hits or submits a real user's consent form.
"""
import os,time
import httpx
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
BASE=os.getenv("VAYRAI_QA_ORIGIN","https://www.vayrai.com").rstrip("/")
ID="G-1RMQWX459T"
EXPECTED=os.getenv("VAYRAI_QA_RELEASE","")
if EXPECTED:
    for _ in range(96):
        try:
            r=httpx.get(BASE+"/health",timeout=5,headers={"Cache-Control":"no-cache"})
            if r.status_code==200 and r.json().get("release")==EXPECTED:break
        except (httpx.HTTPError,ValueError):pass
        time.sleep(5)
    else:raise RuntimeError("Expected GA4 release unavailable")
with sync_playwright() as p:
    browser=p.chromium.launch()
    context=browser.new_context()
    google=[]
    def intercept(route):
        u=urlsplit(route.request.url)
        if u.netloc==urlsplit(BASE).netloc:
            route.continue_();return
        if u.netloc=="www.googletagmanager.com" and u.path=="/gtag/js":
            google.append(u.query)
            route.fulfill(status=200,content_type="application/javascript",body="/* intercepted test; no collection */")
        else:route.abort()
    context.route("**/*",intercept)
    page=context.new_page()
    def load(path):
        for attempt in range(3):
            google.clear();r=page.goto(BASE+path,wait_until="load",timeout=30000)
            if r and r.status==200:break
            if not r or r.status not in (502,503,504):break
            time.sleep(3*(attempt+1))
        assert r and r.status==200, f"{path}: HTTP {r.status if r else 'none'}"
        page.wait_for_timeout(400)
    load("/")
    assert not google and page.locator("script[data-measurement-id]").count()==0
    context.add_cookies([{"name":"va_ga4_preference","value":"yes","url":BASE,"secure":True,"httpOnly":True,"sameSite":"Lax"}])
    for path in ("/","/workforce"):
        load(path)
        assert google==["id="+ID], "Expected one consented tag load"
        assert page.evaluate("window.dataLayer.some(x=>x[0]==='event' && x[1]==='page_view' && !x[2].page_location.includes('?'))")
    for path in ("/portal/access","/assessment","/subscription","/?qa=synthetic"):
        load(path)
        assert not google and page.locator("script[data-measurement-id]").count()==0
    context.add_cookies([{"name":"va_ga4_preference","value":"no","url":BASE,"secure":True,"httpOnly":True,"sameSite":"Lax"}])
    load("/")
    assert not google
    browser.close()
print("VAYRAI_GA4_BROWSER consent boundaries passed; Google requests intercepted; no live traffic sent")
