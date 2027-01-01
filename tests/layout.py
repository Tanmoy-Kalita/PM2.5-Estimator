"""Check desktop, tablet and phone layouts without depending on live data providers."""

from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright

VIEWPORTS = [
    (1920, 940), (1536, 752), (1280, 800), (1024, 768),
    (841, 820), (820, 780), (390, 844), (320, 740),
]


def check(browser, url, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.goto(url, wait_until="networkidle", timeout=60000)
    page.evaluate("document.fonts.ready")

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    def snapshot(name):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
            width, name
        )
        if len(sys.argv) > 2:
            dest = Path(sys.argv[2]) / f"{name}-{width}.png"
            dest.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(dest), full_page=True)

    assert page.locator("nav a").all_inner_texts() == ["Estimator", "Model study"]
    expect(page.locator("footer").get_by_role("link", name="GitHub")).to_be_visible()
    main = page.locator("main.wrap").bounding_box()
    assert main["width"] >= 0.92 * width
    for selector in ("header .wrap", "footer.wrap"):
        box = page.locator(selector).bounding_box()
        assert abs(box["x"] - main["x"]) <= 1
        assert abs(box["width"] - main["width"]) <= 1

    controls = page.locator(".control").bounding_box()
    result = page.locator(".result").bounding_box()
    if width > 840:
        assert controls["x"] + controls["width"] < result["x"]
        assert abs(controls["height"] - result["height"]) <= 1
    else:
        assert controls["y"] + controls["height"] < result["y"]
    snapshot("live")
    click("Pune")
    expect(page.get_by_role("searchbox")).to_have_value("Pune")
    click("Try a daily example from Pune")
    click("Manual entry")
    click("Predict PM2.5")
    expect(page.locator(".value strong")).to_be_visible()
    snapshot("daily")
    click("Anywhere in India")
    expect(page.get_by_role("searchbox")).to_be_visible()
    expect(page.locator(".value")).to_have_count(0)
    click("Upload CSV")
    snapshot("csv")
    click("Live Data")
    expect(page.get_by_role("searchbox")).to_be_visible()
    page.get_by_role("link", name="Model study").click()
    expect(page.get_by_label("Evaluation model")).to_be_visible()
    snapshot("study")
    assert not errors, errors
    print(f'{width}px  margin {main["x"]:.1f}px  content {main["width"]:.1f}px  PASS')
    page.close()


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8501/"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for w, h in VIEWPORTS:
            check(browser, url, w, h)
        browser.close()
