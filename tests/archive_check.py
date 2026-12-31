"""Replay a later week through the public CSV interface and compare local scores."""

import csv
import io
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "research")]
import download
from prepare import day
from src.estimate import bundle, estimate

URL = "https://tanmoy-kalita.github.io/PM2.5-Estimator/"


def observations(study):
    first, last = date(2026, 12, 21), date(2026, 12, 28)
    assert first.isoformat() > study["end"]
    download.FIRST, download.LAST = first.strftime("%Y%m%d"), last.strftime("%Y%m%d")
    download.CACHE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        pairs = [(s, first.year) for s in study["stations"]]
        files = [k for keys in pool.map(download.keys, pairs) for k in keys]
        assert not sum(pool.map(download.save, files))
    print(len(files), "source files")
    for site in study["stations"]:
        for offset in range((last - first).days + 1):
            d = first + timedelta(days=offset)
            path = download.CACHE / f"location-{site}-{d:%Y%m%d}.csv.gz"
            if not path.exists():
                continue
            values = day(path, int(site), str(d))
            reference = values.pop("pm25", None)
            if reference is None:
                continue
            try:
                y = estimate(study, site, str(d), values)
            except ValueError:
                continue
            yield [site, str(d), *(values.get(k) for k in study["keys"]), reference], y


def verify():
    study = bundle()
    data = list(observations(study))
    assert data
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["station", "date", *study["keys"], "pm25"])
    for fields, _ in data:
        writer.writerow(fields)
    for route in ["full", "particle", "gas", "all"]:
        errors = [
            abs(x[-1] - y["estimate"]) for x, y in data
            if route == "all" or route == y["model"]
        ]
        if errors:
            mae = sum(errors) / len(errors)
            print(route, len(errors), f"MAE {mae:.2f}")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(accept_downloads=True)
        page.goto(sys.argv[1] if len(sys.argv) > 1 else URL, wait_until="networkidle")
        page.get_by_role("button", name="Upload CSV").click()
        calls = []
        page.on("request", lambda r: calls.append(r.url) if r.url.startswith("http") else None)
        page.locator("input[type=file]").set_input_files(
            dict(name="recent.csv", mimeType="text/csv", buffer=buf.getvalue().encode())
        )
        page.get_by_role("button", name="Estimate rows").click()
        page.get_by_text(f"Check against {len(data)} known readings").click()
        expect(page.locator(".upload")).to_contain_text(f"File MAE {mae:.2f}")
        with page.expect_download() as event:
            page.get_by_role("button", name="Export results").click()
        rows = list(csv.DictReader(io.StringIO(event.value.path().read_text())))
        assert len(rows) == len(data) and not calls
        for row, (x, y) in zip(rows, data, strict=True):
            assert float(row["pm25"]) == x[-1] and row["model"] == y["model"]
            for k in ("estimate", "lower", "upper"):
                assert abs(float(row[k + "_ug_m3"]) - y[k]) <= 0.000501
        print("CSV estimates, bounds, measurements and MAE match. No upload traffic.")
        browser.close()


if __name__ == "__main__":
    verify()
