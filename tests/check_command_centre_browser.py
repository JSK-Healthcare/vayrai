from playwright.sync_api import sync_playwright,expect

with sync_playwright() as p:
    browser=p.chromium.launch()
    for width in (1440,1280,1024,768,390,320):
        page=browser.new_page(viewport={"width":width,"height":900})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        assert page.goto("http://127.0.0.1:8765/",wait_until="domcontentloaded").status==200
        expect(page.locator(".vc-hero h1")).to_contain_text("business growth")
        expect(page.locator(".vc-cap-card")).to_have_count(8)
        expect(page.get_by_role("heading",name="Social media management")).to_be_visible()
        page.locator("#vc-goal").select_option("operations")
        expect(page.locator("#vc-stage-title")).to_have_text("Map your workflow")
        page.locator("#vc-next").click()
        expect(page.locator("#vc-stage-title")).to_have_text("Plan a controlled pilot")
        page.locator('[data-stage="4"]').click()
        expect(page.locator("#vc-next")).to_contain_text("Restart")
        page.locator('[data-department="9"]').click()
        expect(page.locator("#vc-dept-name")).to_have_text("Governance Intelligence")
        page.locator("#vc-period").select_option("90")
        expect(page.locator("#vc-leads")).to_have_text("144")
        expect(page.locator("#vc-bars > div")).to_have_count(12)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"),(width,page.evaluate("""() => [...document.querySelectorAll(\'body *\')].filter(e=>e.getBoundingClientRect().right>innerWidth+2&&getComputedStyle(e).position!==\'absolute\').slice(0,15).map(e=>[e.tagName,e.className.toString(),Math.round(e.getBoundingClientRect().right)])"""))
        for selector in (".vc-hero",".vc-strip",".vc-grid",".vc-bottom",".vc-panel",".vc-cap-grid",".vc-cap-card"):
            for loc in page.locator(selector).all():
                box=loc.bounding_box()
                assert box and box["x"]>=-1 and box["x"]+box["width"]<=width+2,(width,selector,box)
        assert not errors,errors
        page.screenshot(path=f"preview/home-{width}.png",full_page=True)
        print(f"Command centre {width}px: passed",flush=True)
        page.close()
    browser.close()
