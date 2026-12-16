"""Generate a real PDF on the live release using synthetic business answers.
No customer records, payments or publishing. One consented public example.com lookup."""
import os, time
from pathlib import Path
import httpx, fitz
from playwright.sync_api import sync_playwright
base="https://www.vayrai.com"
expected=os.environ["EXPECTED_RELEASE"]
def health():
    try:
        r=httpx.get(base+"/health",timeout=12,headers={"Cache-Control":"no-cache"},follow_redirects=False)
        return r.status_code==200 and r.json().get("release")==expected
    except (httpx.HTTPError,ValueError):return False
deadline=time.monotonic()+480
while not health():
    if time.monotonic()>deadline:raise RuntimeError("Expected live release did not appear")
    time.sleep(6)
out=Path("assessment-live-evidence");out.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    response=page.goto(base+"/assessment",wait_until="load",timeout=45000)
    assert response and response.status==200
    form=page.locator("#assessment-pro-form")
    assert form.locator("[name=website]").count()==1
    assert form.locator("[name=industry] option").count()>=18
    page.screenshot(path=str(out/"assessment-form.png"),full_page=True)
    for key,val in {"website":"example.com","business":"Example Medical Systems (synthetic QA)","offer":"medical software and devices","location":"South Africa"}.items():form.locator("[name="+key+"]").fill(val)
    for key,val in {"industry":"clinic","model":"b2b","stage":"established","goal":"customers","channel":"none","bottleneck":"demand"}.items():form.locator("[name="+key+"]").select_option(val)
    form.locator("[name=researchConsent]").check()
    with page.expect_response(lambda r:"/assessment/research" in r.url and r.request.method=="POST",timeout=100000) as pending:
        form.locator("button[type=submit]").click()
    research=pending.value
    print("PUBLIC_RESEARCH_HTTP",research.status,flush=True)
    assert research.ok, "Website research failed: HTTP "+str(research.status)
    if research.ok:
        data=research.json()
        assert data.get("sites") and data["sites"][0]["homepage"]["status"]=="observed","Public homepage not observed"
        for site in data.get("sites",[]):
            print("PUBLIC_RESEARCH_RESULT",site.get("homepage",{}).get("status"),"TECHNICAL_SCORES",len(site.get("technical",{}).get("scores",{})),flush=True)
    page.locator("#assessment-report").wait_for(state="visible",timeout=100000)
    page.screenshot(path=str(out/"report-ready.png"),full_page=True)
    with page.expect_download(timeout=30000) as download_info:
        page.locator("#download-report").click()
    download=download_info.value
    assert download.suggested_filename.endswith(".pdf")
    pdf=out/"synthetic-live-growth-report.pdf"
    download.save_as(str(pdf))
    assert not errors,errors
    assert health(),"Production release changed during test"
    browser.close()
with fitz.open(pdf) as doc:
    assert 1<len(doc)<=8,len(doc)
    fulltext="\n".join(page.get_text() for page in doc)
    for label in ("VAYRAI","Example Medical Systems","Healthcare technology","Website and market visibility","90-day action plan","qualified buyer enquiries","How VAYRAI can support you"):
        assert label.lower() in fulltext.lower(),label
    assert "reception response times" not in fulltext.lower()
    assert "practice hours" not in fulltext.lower()
    for i,page in enumerate(doc,1):
        assert page.get_images(),"Official brand image missing"
        assert len(page.get_text().strip())>650,"Nearly empty page"
        for block in page.get_text("blocks"):
            if len(block)>6 and block[6]!=0:continue
            assert block[0]>=20 and block[1]>=10 and block[2]<=page.rect.width-15 and block[3]<=page.rect.height-10,(i,block[:4])
        page.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).save(out/f"pdf-page-{i}.png")
        print("PDF_PAGE",i,"text_chars",len(page.get_text()),"image_count",len(page.get_images()),"bounds_pass",flush=True)
    print("PDF_LIVE_PASS",expected,"pages",len(doc),flush=True)
