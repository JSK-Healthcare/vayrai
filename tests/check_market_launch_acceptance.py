"""Public production funnel acceptance, no real accounts or payments."""
import os, json, time, ssl, socket
from pathlib import Path
import httpx
import pymupdf
from playwright.sync_api import sync_playwright, expect
BASE="https://www.vayrai.com"
RELEASE=os.environ["EXPECTED_RELEASE"]
out=Path("market-evidence");out.mkdir(exist_ok=True)
with httpx.Client(timeout=20,follow_redirects=False,trust_env=False) as h:
    r=h.get(BASE+"/health",headers={"Cache-Control":"no-cache"})
    assert r.status_code==200
    health=r.json()
    assert health["status"]=="ok" and health["release"]==RELEASE, "Unexpected production revision"
    print("LIVE_HEALTH",json.dumps({k:health.get(k) for k in ("release","database_backend","paypal_mode","subscription_plan","subscription_usd","live_payment_enabled")}),flush=True)
    for domain in ("vayrai.com","www.vayrai.com"):
        with socket.create_connection((domain,443),timeout=12) as raw:
            with ssl.create_default_context().wrap_socket(raw,server_hostname=domain) as conn:
                print("TLS_VERIFIED",domain,conn.version(),"expiry",conn.getpeercert()["notAfter"],flush=True)
        for scheme in ("http","https"):
            rr=h.get(scheme+"://"+domain+"/",follow_redirects=True)
            assert rr.status_code==200 and rr.url.scheme=="https" and rr.url.host=="www.vayrai.com"
            print("REDIRECT_VERIFIED",scheme,domain,[x.status_code for x in rr.history]+[rr.status_code],flush=True)
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":390,"height":844},accept_downloads=True)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/assessment/completed",lambda route:route.fulfill(status=204,body=""))
    page.route("**/subscribe",lambda route:route.abort() if route.request.method=="POST" else route.continue_())
    response=page.goto(BASE+"/assessment",wait_until="load",timeout=45000)
    assert response and response.status==200
    form=page.locator("#assessment-pro-form")
    expect(form.locator("[name=industry] option[value=clinic]")).to_be_attached(timeout=20000)
    for key,val in {"website":"no website yet","business":"Synthetic Launch QA","offer":"medical software and devices","location":"South Africa"}.items():form.locator("[name="+key+"]").fill(val)
    for key,val in {"industry":"clinic","model":"b2b","stage":"established","goal":"customers","channel":"none","bottleneck":"demand"}.items():form.locator("[name="+key+"]").select_option(val)
    assert not form.locator("[name=researchConsent]").is_checked()
    form.locator("button[type=submit]").click()
    expect(page.locator("#assessment-report")).to_be_visible(timeout=30000)
    with page.expect_download(timeout=30000) as d:page.locator("#download-report").click()
    d.value.save_as(str(out/"synthetic-growth-report.pdf"))
    with pymupdf.open(out/"synthetic-growth-report.pdf") as pdf:
        text=" ".join(pg.get_text() for pg in pdf)
        assert "Healthcare technology" in text and "qualified buyer enquiries" in text
        assert all(pg.get_images() for pg in pdf)
        print("MOBILE_PDF_PASS",len(pdf),"pages",flush=True)
    page.screenshot(path=str(out/"mobile-assessment.png"),full_page=True)
    page.locator("#assessment-subscribe").click()
    expect(page).to_have_url(BASE+"/subscription?ref=assessment&goal=customers")
    expect(page.get_by_text("$300",exact=True).first).to_be_visible()
    checkout=page.locator("#professional-checkout")
    present=checkout.count()==1
    print("CHECKOUT_FORM_PRESENT",present,flush=True)
    assert present==bool(health.get("live_payment_enabled")), "Inconsistent checkout gate"
    if present:
        for field in ("country_code","consent","recurring_consent"):
            expect(checkout.locator("[name="+field+"]")).to_be_attached()
        print("BILLING_CONSENT_FIELDS_PRESENT",flush=True)
    page.screenshot(path=str(out/"mobile-subscription.png"),full_page=True)
    assert not errors,errors
    browser.close()
with httpx.Client(timeout=20,follow_redirects=False,trust_env=False) as h:
    for path in ("/portal/access","/privacy","/terms","/data-processing"):
        rr=h.get(BASE+path);assert rr.status_code==200,(path,rr.status_code)
    assert h.get(BASE+"/health").json()["release"]==RELEASE
print("MARKET_FUNNEL_PASS",RELEASE,"no checkout submitted; no emails, customer account or payment created",flush=True)
