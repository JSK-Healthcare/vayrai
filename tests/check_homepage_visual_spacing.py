"""Run with Playwright Chromium and a local VAYRAI preview."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (1440, 1200, 1100, 1024, 768, 640, 390, 320):
        page = browser.new_page(viewport={"width": width, "height": 900})
        response = page.goto("http://127.0.0.1:8765/", wait_until="networkidle")
        assert response.status == 200
        page.locator(".neon-face").wait_for(state="visible")
        page.locator(".neon-dashboard").wait_for(state="visible")
        page.locator(".aurora-orbit").wait_for(state="visible")
        assert page.locator(".neon-face").evaluate("(img) => img.complete && img.naturalWidth > 0")
        for _ in range(3):
            boxes = [page.locator(s).bounding_box() for s in (".neon-dashboard", ".neon-face", ".aurora-orbit")]
            for i, a in enumerate(boxes):
                assert a and a["width"] > 0 and a["height"] > 0, (width, a)
                assert a["x"] >= 0 and a["x"] + a["width"] <= width + 1, (width, a)
                for b in boxes[i+1:]:
                    assert a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"] or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"], (width, a, b)
            page.wait_for_timeout(250)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
        print(f"VAYRAI_VISUAL_SPACING width={width} passed", flush=True)
        page.close()
    browser.close()
