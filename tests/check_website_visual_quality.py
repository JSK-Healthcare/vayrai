"""Read-only production browser checks. No login, form submission or external actions."""
import os,time,json
from urllib.parse import urlsplit
import httpx
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE=os.getenv("VAYRAI_QA_ORIGIN","https://www.vayrai.com").rstrip("/")
ROUTES=("/", "/assessment", "/subscription", "/portal/access", "/workforce", "/nexus",
        "/nexus/command", "/nexus/studio", "/nexus/omni", "/nexus/lab", "/agent-os",
        "/omni2", "/omni3", "/omni4", "/solutions", "/operations", "/content-studio",
        "/social", "/research", "/growth-scorecard", "/growth-director", "/value",
        "/markets", "/website-audit", "/intelligence", "/intelligence/try",
        "/test-centre", "/guides/business-automation", "/terms", "/privacy", "/data-processing")
WIDTHS=(1440,768,390,320)
EXPECTED=os.getenv("VAYRAI_QA_RELEASE","").strip()
def health():
    try:
        with httpx.Client(timeout=10,follow_redirects=False,trust_env=False) as h:
            r=h.get(BASE+"/health",headers={"Cache-Control":"no-cache"})
            j=r.json() if r.status_code==200 else {}
            return r.status_code==200 and j.get("status")=="ok" and (not EXPECTED or j.get("release")==EXPECTED)
    except (httpx.HTTPError,ValueError):return False
def stable_release():
    # The earlier QA started while Render was switching instances. Require
    # consecutive successful health probes on the intended release.
    deadline=time.monotonic()+480
    consecutive=0
    while time.monotonic()<deadline:
        consecutive=consecutive+1 if health() else 0
        if consecutive>=3:return
        time.sleep(5)
    raise RuntimeError("Public origin or expected release unavailable; no visual certification")
stable_release()
print("VAYRAI_QA origin="+BASE+" expected_release="+EXPECTED,flush=True)
out=Path("visual-qa")
out.mkdir(exist_ok=True)
failures=[]
with sync_playwright() as p:
    browser=p.chromium.launch()
    for width in WIDTHS:
        page=browser.new_page(viewport={"width":width,"height":900},reduced_motion="reduce")
        for route in ROUTES:
            try:
                response=None
                for attempt in range(3):
                    response=page.goto(BASE+route,wait_until="load",timeout=25000)
                    if response and response.status==200:break
                    if not response or response.status not in (502,503,504):break
                    time.sleep(3*(attempt+1))
                assert response and response.status==200, f"HTTP {response.status if response else 'none'}"
                assert health(),"origin or release changed during test"
                page.evaluate("document.fonts.ready")
                header=page.locator("nav.site-nav .brand-lockup img")
                assert header.count()==2,"Expected header orbital mark and wordmark"
                for logo in header.all():
                    logo.wait_for(state="visible",timeout=4000)
                    logo.evaluate("(img) => img.decode()")
                    assert logo.evaluate("(img) => img.complete && img.naturalWidth > 0"),"logo unavailable"
                assert header.nth(0).get_attribute("src").endswith("vayrai-orbital-v.svg")
                assert header.nth(1).get_attribute("src").endswith("vayrai-wordmark.svg")
                footer=page.locator("footer .vc-footer")
                assert footer.count()==1 and footer.is_visible(),"Missing visible footer"
                assert "VAYRAI" in footer.inner_text() and "AI-powered business growth" in footer.inner_text(),"Missing footer brand"
                for href in ("/privacy","/terms","/data-processing","/blog"):
                    assert footer.locator(f'a[href="{href}"]').is_visible(),f"Missing footer link {href}"
                assert page.locator("link[href*='brand-system.css']").count()==1,"missing design system"
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"),"horizontal overflow"
                if route=="/":
                    assert "AI-powered business growth" in " ".join(page.locator(".vc-hero h1").inner_text().split())
                    assert page.locator("#vc-capability-heading").is_visible(),"Missing capabilities overview"
                    artwork=page.locator(".vc-hero-media > :is(video,img)")
                    artwork.wait_for(state="visible",timeout=4000)
                    if artwork.evaluate("(el) => el.tagName")== "VIDEO":
                        assert urlsplit(artwork.locator("source").get_attribute("src")).path=="/static/vayrai-homepage-intro.mp4","Unexpected ambassador video source"
                        assert artwork.locator("track[kind=captions]").count()==1
                        assert artwork.evaluate("(v) => v.controls && v.muted && v.playsInline"),"Video accessibility controls missing"
                        with httpx.Client(timeout=15,follow_redirects=False,trust_env=False) as h:
                            with h.stream("GET",BASE+artwork.locator("source").get_attribute("src"),headers={"Range":"bytes=0-1023"}) as media:
                                assert media.status_code in (200,206) and "video/mp4" in media.headers.get("content-type",""),"Video delivery unavailable"
                    else:
                        artwork.evaluate("(img) => img.decode()")
                        assert artwork.evaluate("(img) => img.naturalWidth > 0 && img.currentSrc.endsWith('vayrai-orbital-v.svg')"),"Reduced-motion or fallback artwork unavailable"
                    boxes=[page.locator(sel).bounding_box() for sel in (".vc-hero-copy",".vc-hero-art")]
                    for a in boxes:
                        assert a and a["width"]>0 and a["height"]>0
                        assert a["x"]>=-1 and a["x"]+a["width"]<=width+2
                    a,b=boxes
                    assert a["x"]+a["width"]<=b["x"]+2 or b["x"]+b["width"]<=a["x"]+2 or a["y"]+a["height"]<=b["y"]+2 or b["y"]+b["height"]<=a["y"]+2,"hero overlap"
                    page.locator("#vc-goal").select_option("operations")
                    assert page.locator("#vc-stage-title").inner_text()=="Map your workflow"
                    page.locator("#vc-next").click()
                    assert page.locator("#vc-stage-title").inner_text()=="Plan a controlled pilot"
                    page.locator('[data-department="9"]').click()
                    assert page.locator("#vc-dept-name").inner_text()=="Governance Intelligence"
                    page.locator("#vc-period").select_option("90")
                    assert page.locator("#vc-leads").inner_text()=="144"
                    assert page.locator("#vc-bars > div").count()==12
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"),"interactive horizontal overflow"
                if route in ("/","/assessment","/subscription","/portal/access","/omni4"):
                    page.screenshot(path=str(out/f'{route.strip("/").replace("/","-") or "home"}-{width}.png'),full_page=True,timeout=15000)
                print(f"PASS {route} {width}",flush=True)
            except Exception as exc:
                try:page.screenshot(path=str(out/f'FAIL-{route.strip("/").replace("/","-") or "home"}-{width}.png'),full_page=True,timeout=5000)
                except Exception:pass
                failures.append((route,width,type(exc).__name__,str(exc)[:180]))
                print(f"FAIL {route} {width}: {type(exc).__name__}: {str(exc)[:180]}",flush=True)
        page.close()
    browser.close()
print(f"Visual checks: {len(ROUTES)*len(WIDTHS)-len(failures)} passed, {len(failures)} failed",flush=True)
(out/"results.json").write_text(json.dumps({"origin":BASE,"release":EXPECTED,"passed":len(ROUTES)*len(WIDTHS)-len(failures),"total":len(ROUTES)*len(WIDTHS),"failures":failures},indent=2))
assert health(),"Release changed at end of visual QA"
assert not failures,failures
