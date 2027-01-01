"""Exercise the production UI against real feeds and isolated failure simulations."""

import csv, io, json, sys
from datetime import date, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.estimate import estimate

D = json.loads((ROOT / "frontend/public/study.json").read_bytes())
url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8512/"


def check(p, width):
    page = p.new_page(viewport={"width": width, "height": 882}, accept_downloads=True)
    errors = []
    calls = []
    page.on(
        "response",
        lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None,
    )
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("request", lambda r: calls.append(r.url))
    page.set_default_timeout(12000)
    page.goto(url, wait_until="networkidle")

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
            width,
            page.url,
        )

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    def see(text):
        expect(page.locator("body")).to_contain_text(text)

    def snap(view):
        dest = ROOT / ".chat-context" / f"{view}{width}.png"
        dest.parent.mkdir(exist_ok=True)
        page.screenshot(path=str(dest), full_page=True)
        fits()

    def value():
        return float(page.locator(".value strong").inner_text())

    def valid(r):
        y = estimate(D, r["site"], r["date"], {k: r[k] for k in D["keys"]})
        assert abs(value() - y["estimate"]) <= 0.050001

    snap("estimate")
    click("Try a daily example from Pune")
    click("Manual entry")

    def predict():
        assert not page.locator(".value").count()
        click("Predict PM2.5")

    for i, label in enumerate(["Typical", "Low", "Elevated", "Peak"]):
        click(label)
        predict()
        valid(D["samples"][i])
        click("Reveal measured value")
        see("Measured ")
        page.locator(".reveal").click()
        for b in page.locator(".scale span").all():
            assert b.get_attribute("title")
    click("Reset inputs")
    for k in D["keys"]:
        f = page.locator("#" + k)
        for bound in D["limits"][k]:
            f.fill(str(bound))
            predict()
            assert value() >= 0
        f.fill(str(D["limits"][k][1] + 1))
        predict()
        expect(page.locator(".alert")).to_be_visible()
        click("Reset inputs")
        slider = page.locator("label:has(#" + k + ") + input")
        old = slider.input_value()
        slider.press("ArrowLeft")
        assert old != slider.input_value()
    click("Reset inputs")
    predict()
    for v in ["10", "20", "-10", "-20"]:
        page.get_by_label("Sensitivity change").select_option(v)
        for bar in page.locator(".bars").all():
            bar.hover()
            assert bar.get_attribute("title")
    page.locator("#pm10").fill("")
    predict()
    assert value() > 0
    page.locator("#o3").fill("")
    predict()
    see("Provide PM")
    page.locator("#pm10").fill("0")
    predict()
    assert value() >= 0
    page.locator("#pm10").fill("-1")
    predict()
    expect(page.locator(".alert")).to_be_visible()
    click("Reset inputs")
    page.locator("input[type=date]").fill("2099-01-01")
    predict()
    see("completed day")
    page.locator("input[type=date]").fill("2025-07-01")
    for site in D["stations"]:
        page.locator("select").first.select_option(site)
        predict()
        assert value() > 0
    click("Reset inputs")
    predict()
    page.get_by_text("Explore the five-fold study").click()
    expect(page.locator(".report")).to_be_visible()
    for model, r in D["results"].items():
        page.get_by_label("Evaluation model").select_option(model)
        stats = r["stats"][r["chosen"]]
        for k in ["mae", "rmse"]:
            expect(page.locator(".best")).to_contain_text(
                " ± ".join(f"{v:.2f}" for v in stats[k])
            )
            expect(page.locator(".best")).to_contain_text(f"{stats['test'][k]:.2f}")
    for details in page.locator(".report summary").all():
        details.click()
    snap("study")
    page.get_by_role("link", name="Estimator", exact=True).click()
    click("Upload CSV")
    with page.expect_download() as e:
        click("Download example CSV")
    example = e.value.path().read_bytes()

    def upload(data):
        page.locator("input[type=file]").set_input_files(
            dict(name="test.csv", mimeType="text/csv", buffer=data)
        )

    before = len(calls)
    upload(b"bad")
    expect(page.locator(".alert")).to_be_visible()
    upload(example)
    click("Estimate rows")
    see("4 estimated")
    valid(D["samples"][0])
    page.get_by_text("Check against 3").click()
    see("File MAE")
    click("Hide accuracy")
    page.locator("table .text").last.click()
    valid(D["samples"][3])
    with page.expect_download() as e:
        click("Export results")
    rows = list(csv.reader(io.StringIO(e.value.path().read_text())))
    assert len(rows) == 5 and rows[2][6] == "" and len(rows[2][7]) > 0
    upload(b"date,pm10\n2026-06-01,43")
    click("Estimate rows")
    see("1 estimated")
    assert value() >= 0
    upload(
        b"date,pm10\n2026-06-01,43\n2026-06-01,12\n2026-06-02,-1\n2026-06-03,Inf\n2026-06-04,0\n2026-06-05,\n2026-06-06,510"
    )
    click("Estimate rows")
    see("2 estimated")
    see("Duplicate")
    click("Next")
    click("Previous")
    upload(b"date,coarse\n2026-01-12,30")
    click("Estimate rows")
    see("Map Date")
    page.locator(".mappings select").nth(2).select_option("1")
    click("Estimate rows")
    see("1 estimated")
    snap("upload")
    if width == 390:
        # Synthetic input for the published size limits. These rows have no
        # station observations and must never be included in accuracy metrics.
        for data, message in [
            (b"x" * (10 * 1024 * 1024 + 1), "File exceeds"),
            (b"date,pm10\n" + b"2026-05-01,2\n" * 10001, "Use at most"),
        ]:
            upload(data)
            see(message)
        rows = "date,pm10,o3,relativehumidity,temperature\n" + "".join(
            f"{date(2026, 10, 1) - timedelta(days=i)},43,26,72,22\n"
            for i in range(10000)
        )
        upload(rows.encode())
        click("Estimate rows")
        see("10000 estimated")
        with page.expect_download() as e:
            click("Export results")
        assert len(e.value.path().read_text().splitlines()) == 10001
    assert not [x for x in calls[before:] if x.startswith("http")], calls[before:]
    click("Live Data")
    click("Try a daily example from Pune")
    page.locator(".feed select").first.select_option("3409439")
    for feed in ["grid", "archive"]:
        page.locator(".feed select").last.select_option(feed)
        click("Fetch Live Data")
        page.locator(".feed .summarygrid,.alert").first.wait_for(timeout=32000)
        print(width, feed, page.locator(".feed").inner_text()[-270:], flush=True)
        assert (
            not page.locator(".alert").count() or page.locator(".summarygrid").count()
        ), page.locator(".alert").first.inner_text()
        predict()
        see("80 trees")
        assert value() >= 0
        if page.locator(".reveal").count():
            page.locator(".reveal").click()
        if feed == "grid":
            click("Fetch Live Data")
            page.locator(".feed .summarygrid").wait_for(timeout=30000)
            predict()
        snap(feed)
        click("Edit manually")
        page.locator(".editFields input,.reading input[type=number]").first.fill("110")
        predict()
        assert value() >= 0 and not page.locator(".reveal").count()
        click("Restore fetched values")
        predict()
        assert value() >= 0
    if width == 390:
        for site in D["stations"]:
            if site == "3409439":
                continue
            page.locator(".feed select").first.select_option(site)
            for feed in ["archive", "grid"]:
                page.locator(".feed select").last.select_option(feed)
                click("Fetch Live Data")
                page.locator(".feed .summarygrid,.alert").first.wait_for(timeout=32000)
                assert page.locator(".feed .summarygrid").count(), page.locator(
                    ".feed"
                ).inner_text()
                predict()
                print(D["stations"][site], feed, value(), flush=True)
                fits()
    assert not errors, errors
    print(width, len(calls), "requests, zero normal console/HTTP errors", flush=True)
    # Deliberately incomplete responses must leave the interface usable.
    page.route("**/v1/air-quality?*", lambda route: route.fulfill(json={"hourly": {}}))
    page.locator(".feed select").last.select_option("grid")
    click("Fetch Live Data")
    see("No complete local day")
    page.unroute("**/v1/air-quality?*")
    page.route("**/v1/air-quality?*", lambda route: route.fulfill(status=429, body=""))
    click("Fetch Live Data")
    see("Source unavailable")
    click("Manual entry")
    predict()
    valid(D["samples"][0])
    page.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for w in [int(x) for x in sys.argv[2:]] or [1360, 390]:
        check(browser, w)
    browser.close()
