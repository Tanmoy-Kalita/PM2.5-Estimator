"""India transfer study. Fixed sites and dates, four-day sampling to limit downloads."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import csv
from download import ROOT, CACHE, keys, save
from prepare import day

# OpenAQ location IDs from the India bounding box catalogue linked in INDIA.md.
DEVELOPMENT = {
    235: "Delhi",
    3409514: "Mumbai",
    10918: "Kolkata",
    12046: "Chennai",
    6974: "Bengaluru",
    346258: "Hyderabad",
    3409433: "Jaipur",
    227386: "Lucknow",
    8916: "Kochi",
    301387: "Ahmedabad",
    10913: "Bhopal",
    3409508: "Bhubaneswar",
    3409363: "Raipur",
    228403: "Varanasi",
    3409465: "Nagpur",
    220265: "Srinagar",
    11583: "Agartala",
    10895: "Shillong",
}
HOLDOUT = {
    3409390: "Guwahati",
    10697: "Patna",
    3409445: "Jodhpur",
    358457: "Coimbatore",
    233415: "Chandigarh",
    3409499: "Indore",
}
CITIES = {**DEVELOPMENT, **HOLDOUT}
FIRST, CUTOFF, LAST = date(2025, 3, 1), date(2026, 9, 1), date(2026, 12, 20)
DATA = CACHE / "india.csv"


def collect():
    CACHE.mkdir(parents=True, exist_ok=True)
    dates = {}
    for site in CITIES:
        start, end = (
            (FIRST, CUTOFF)
            if site in DEVELOPMENT
            else (CUTOFF, LAST + timedelta(days=1))
        )
        dates[site] = [
            start + timedelta(days=i) for i in range(0, (end - start).days, 4)
        ]
    wanted = {f"location-{s}-{d:%Y%m%d}.csv.gz" for s in CITIES for d in dates[s]}
    pairs = [(s, y) for s in CITIES for y in sorted({d.year for d in dates[s]})]
    with ThreadPoolExecutor(10) as pool:
        files = [
            k
            for group in pool.map(keys, pairs)
            for k in group
            if k.split("/")[-1] in wanted
        ]
        print(len(files), "matched archive days", flush=True)
        errors = 0
        for i, result in enumerate(pool.map(save, files)):
            errors += result
            if i % 500 == 0:
                print(i, "files processed", errors, "failed", flush=True)
        assert not errors
    available = {k.split("/")[-1] for k in files}
    with DATA.open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["site", "city", "date", "pm10", "pm25", "held"])
        for site, city in CITIES.items():
            n = 0
            for d in dates[site]:
                p = CACHE / f"location-{site}-{d:%Y%m%d}.csv.gz"
                if p.name not in available:
                    continue
                values = day(p, site, d.isoformat())
                if "pm25" in values and 0 <= values.get("pm10", -1) <= 500:
                    w.writerow(
                        [
                            site,
                            city,
                            d,
                            values["pm10"],
                            values["pm25"],
                            int(site in HOLDOUT),
                        ]
                    )
                    n += 1
            print(city, n, flush=True)


if __name__ == "__main__":
    collect()
