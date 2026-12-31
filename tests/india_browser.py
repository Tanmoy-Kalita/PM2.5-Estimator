"""India lookup and private file checks on the deployed version."""

from playwright.sync_api import sync_playwright, expect
from datetime import date, timedelta
from pathlib import Path
import csv, io, sys, json

root = Path(__file__).resolve().parents[1]
url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8514/"
data = json.loads((root / "frontend/public/india.json").read_bytes())


def check(browser, width):
    (root / ".chat-context").mkdir(exist_ok=True)
    page = browser.new_page(
        viewport=dict(width=width, height=885),
        accept_downloads=True,
        has_touch=width <= 500,
    )
    errors = []
    weather = []
    page.on(
        "request",
        lambda r: weather.append(r.url) if "/v1/air-quality?" in r.url else None,
    )
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("response", lambda r: errors.append(r.status) if r.status >= 400 else None)
    page.set_default_timeout(24000)
    page.goto(url, wait_until="networkidle", timeout=60000)

    def click(s):
        page.get_by_role("button", name=s, exact=True).click()

    def snap(s):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(
            path=str(root / ".chat-context" / f"{s}{width}.png"), full_page=True
        )

    def see(s):
        expect(page.locator("body")).to_contain_text(s)

    click("Live data")
    q = page.get_by_role("searchbox")
    q.fill("0,0")
    click("Find location")
    see("Enter latitude")
    for name in (
        ["Guwahati", "Delhi", "Bengaluru", "34.16504, 77.58402"]
        if width >= 1000
        else ["Guwahati", "Thiruvananthapuram"]
    ):
        q.fill("")
        if name in ["Guwahati", "Delhi", "Bengaluru"]:
            click(name)
        else:
            q.fill(name)
            click("Find location")
        page.locator(".matches button,.region,.alert").first.wait_for()
        if page.locator(".matches button").count():
            page.locator(".matches button").first.click()
        page.locator(".region").wait_for()
        page.get_by_role("slider", name="Inspect timeline").wait_for()
        print(width, name, page.locator(".region .value").inner_text(), flush=True)
        assert float(page.locator(".region .value strong").inner_text()) >= 0
        see("AirRecover ML")
        assert page.locator(".features span").count() == 7
        if not name.startswith("34"):
            page.locator(".matchedValues").wait_for(timeout=35000)
            print(
                name,
                page.locator(".stationName").inner_text(),
                page.locator(".matchedTime").inner_text(),
                page.locator(".matchedValues").inner_text().replace("\n", " "),
                flush=True,
            )
        if name == "Guwahati":
            see("Prediction vs station report")
            page.locator(".stationNow strong").wait_for()
            page.locator(".sourceDates summary").click()
            see("History used")
            page.locator(".sourceDates summary").click()
            if (
                "28 Dec 2026" in page.locator(".matchedTime").inner_text()
                and "Pan Bazaar" in page.locator(".stationName").inner_text()
            ):
                see("83 of 83")
                see("112.9")
                see("124.4")
                see("53.2")
            snap("india")
            click("Absolute error")
            expect(page.locator(".legend .error")).to_be_visible()
            chart = page.get_by_role("slider", name="Inspect timeline")
            chart.press("Home")
            expect(chart).to_have_attribute("aria-valuenow", "1")
            click("Next reading")
            expect(chart).to_have_attribute("aria-valuenow", "2")
            click("Previous reading")
            chart.hover(position={"x": 110, "y": 50})
            chart.press("End")
            snap("errors")
            page.get_by_label("Hourly profile").select_option("point")
            see("Yesterday’s predictions")
            expect(chart).to_have_attribute("aria-valuemax", "24")
            if width <= 500:
                chart.tap(position={"x": 1, "y": 35})
                expect(chart).to_have_attribute("aria-valuenow", "1")
                chart.press("ArrowRight")
                expect(chart).to_have_attribute("aria-valuenow", "2")
                chart.press("ArrowLeft")
                expect(chart).to_have_attribute("aria-valuenow", "1")
            page.get_by_label("Hourly profile").select_option("station")
            page.locator(".pairs summary").click()
            matched = page.locator(".pairs tbody tr").all()
            assert len(matched) > 0
            for tr in matched:
                _, a, b, d = tr.locator("td").all_inner_texts()
                assert abs(abs(float(a) - float(b)) - float(d)) < 0.151
            page.locator(".pairs summary").click()
            page.get_by_label("Comparison station").select_option(index=2)
            page.locator(".matchedValues").wait_for(timeout=35000)
            page.get_by_role("link", name="Model study").click()
            expect(page.get_by_label("Evaluation model")).to_have_value("hourly")
            see("16.72")
            see("18.51")
            see("34.33")
            see("44.71")
            see("18.04")
            snap("hourly")
            page.get_by_role("link", name="Estimator", exact=True).click()
            click("Refresh location")
            page.locator(".region").wait_for()
        elif name.startswith("34"):
            see("34.1650")
            see("No listed monitor")
            assert page.locator(".matchedValues").count() == 0
    assert weather and all("pm2_5" not in link and "pm10" in link for link in weather)
    page.route("**/v1/air-quality?*", lambda r: r.fulfill(json={"current": {}}))
    click("Refresh location")
    see("Missing or invalid")
    page.unroute("**/v1/air-quality?*")
    click("Upload CSV")
    calls = []
    page.on(
        "request", lambda r: calls.append(r.url) if r.url.startswith("http") else None
    )

    def upload(s):
        page.locator("input[type=file]").set_input_files(
            dict(name="history.csv", mimeType="text/csv", buffer=s.encode())
        )

    upload("station,date,pm10,pm25\nGuwahati,2026-11-02,95,\nPatna,2026-10-01,140,60")
    click("Estimate rows")
    see("2 estimated")
    see("India PM₁₀ model")
    click("Check against 1 known reading")
    see("File MAE")
    page.get_by_label("Chart station").select_option("Patna")
    expect(page.locator(".timeline")).to_contain_text("Patna")
    snap("national")
    page.locator(".route select").select_option("local")
    click("Estimate rows")
    see("No estimates yet")
    template = "station,date,pm10,pm25\n"
    for i in range(85):
        v = 20 + (37 * i) % 150
        template += f"Station B,{date(2026,6,1)+timedelta(days=i)},{v},{round(v*0.4,3) if i!=80 else ''}\n"
    upload(template)
    click("Estimate rows")
    see("25 estimated")
    see("Local ridge regression")
    click("Check against 24 known readings")
    see("File MAE")
    expect(page.locator(".timeline")).to_contain_text("24 matched")
    click("Absolute error")
    page.get_by_role("slider", name="Inspect timeline").press("Home")
    snap("private")
    with page.expect_download() as ev:
        click("Export results")
    rows = list(csv.DictReader(io.StringIO(ev.value.path().read_text())))
    assert (
        rows[80]["pm25"] == ""
        and rows[80]["model"] == "local"
        and float(rows[80]["estimate_ug_m3"]) > 0
    )
    assert rows[0]["status"] == "skipped" and not rows[0]["estimate_ug_m3"]
    assert not calls, calls
    page.get_by_role("link", name="Model study").click()
    page.get_by_label("Evaluation model").select_option("india")
    see("Additional cities")
    r = data["results"]
    see(f"{r['external']['mae']:.2f}")
    see(f"{r['stats'][r['chosen']]['test']['mae']:.2f}")
    snap("transfer")
    assert not errors, errors
    print("PASS", width)
    page.close()


with sync_playwright() as p:
    b = p.chromium.launch()
    for w in [int(i) for i in sys.argv[2:]] or [1360, 390]:
        check(b, w)
    b.close()
