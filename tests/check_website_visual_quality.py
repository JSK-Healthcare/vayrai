"""Read-only production browser checks. No login, form submission or external actions."""
import os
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
out=Path("visual-qa")
out.mkdir(exist_ok=True)
failures=[]
with sync_playwright() as p:
    browser=p.chromium.launch()
    for width in WIDTHS:
        page=browser.new_page(viewport={"width":width,"height":900},reduced_motion="reduce")
        for route in ROUTES:
            try:
                response=page.goto(BASE+route,wait_until="domcontentloaded",timeout=25000)
                assert response and response.status==200, f"HTTP {response.status if response else 'none'}"
                header=page.locator("nav.site-nav .brand-lockup img")
                footer=page.locator("footer .brand-lockup img")
                for logo in (header,footer):
                    logo.wait_for(state="visible",timeout=4000)
                    assert logo.evaluate("(img) => img.complete && img.naturalWidth > 0"),"logo unavailable"
                assert page.locator("link[href*='brand-system.css']").count()==1,"missing design system"
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"),"horizontal overflow"
                if route=="/":
                    boxes=[page.locator(s).bounding_box() for s in (".neon-dashboard",".neon-face",".aurora-orbit")]
                    for i,a in enumerate(boxes):
                        assert a and a["width"]>0 and a["height"]>0
                        assert a["x"]>=-1 and a["x"]+a["width"]<=width+2
                        for b in boxes[i+1:]:
                            assert b and (a["x"]+a["width"]<=b["x"] or b["x"]+b["width"]<=a["x"] or a["y"]+a["height"]<=b["y"] or b["y"]+b["height"]<=a["y"]),"hero overlap"
                if route in ("/","/assessment","/subscription","/portal/access","/omni4"):
                    page.screenshot(path=str(out/f'{route.strip("/").replace("/","-") or "home"}-{width}.png'),full_page=True,timeout=15000)
                print(f"PASS {route} {width}",flush=True)
            except Exception as exc:
                failures.append((route,width,type(exc).__name__,str(exc)[:180]))
                print(f"FAIL {route} {width}: {type(exc).__name__}: {str(exc)[:180]}",flush=True)
        page.close()
    browser.close()
print(f"Visual checks: {len(ROUTES)*len(WIDTHS)-len(failures)} passed, {len(failures)} failed",flush=True)
assert not failures,failures
