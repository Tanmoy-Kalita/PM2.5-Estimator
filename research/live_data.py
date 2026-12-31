"""Join India station-hour targets to the same CAMS fields used by the browser."""

import csv, gzip, hashlib, json, time
from datetime import timedelta
from urllib.parse import urlencode
from download import CACHE, ROOT, fetch
from india_data import DEVELOPMENT, HOLDOUT, FIRST, CUTOFF, LAST
from india_test import EXTERNAL

VARS = [
    "pm10",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "carbon_monoxide",
    "ozone",
    "aerosol_optical_depth",
    "dust",
]
INPUTS = VARS + ["hourSin", "hourCos", "monthSin", "monthCos"]
OUT = CACHE / "hourly.csv"
CITIES = {**DEVELOPMENT, **HOLDOUT, **EXTERNAL}
API = "https://air-quality-api.open-meteo.com/v1/air-quality?"
STATIONS = json.loads((ROOT / "frontend/public/india.json").read_bytes())["stations"]


def dates(s):
    start, end, step = (
        (FIRST, CUTOFF, 4)
        if s in DEVELOPMENT
        else (CUTOFF, LAST + timedelta(days=1), 4 if s in HOLDOUT else 1)
    )
    return [start + timedelta(days=i) for i in range(0, (end - start).days, step)]


def grid(s, days):
    loc = STATIONS[str(s)]
    # The last field is kept solely for the external benchmark.
    url = API + urlencode(
        dict(
            latitude=loc["lat"],
            longitude=loc["lon"],
            domains="cams_global",
            timezone="Asia/Kolkata",
            hourly=",".join(VARS + ["pm2_5"]),
            start_date=days[0],
            end_date=days[-1],
        )
    )
    path = CACHE / ("grid-" + hashlib.sha256(url.encode()).hexdigest()[:16] + ".json")
    if not path.exists():
        body = fetch(url)
        assert "hourly" in json.loads(body)
        path.write_bytes(body)
        time.sleep(5 if s in DEVELOPMENT else 1.2)
    r = json.loads(path.read_bytes())
    assert r["utc_offset_seconds"] == 19800
    assert all(
        r["hourly_units"][k]
        in ([""] if k == "aerosol_optical_depth" else ["µg/m³", "μg/m³"])
        for k in VARS + ["pm2_5"]
    )
    h = r["hourly"]
    return {t: [h[k][i] for k in VARS + ["pm2_5"]] for i, t in enumerate(h["time"])}


def target(path, site, date):
    # OpenAQ uses exclusive end timestamps. Retain full quarter-hour slots.
    slots = {}
    loc = STATIONS[str(site)]
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (
                r["parameter"] != "pm25"
                or r["units"] != "µg/m³"
                or not r["value"].strip()
            ):
                continue
            assert int(r["location_id"]) == site
            if (
                not r["lat"]
                or not r["lon"]
                or abs(float(r["lat"]) - loc["lat"]) > 0.03
                or abs(float(r["lon"]) - loc["lon"]) > 0.03
            ):
                continue
            t = r["datetime"]
            if not t.startswith(str(date) + "T") or not t.endswith(":00+05:30"):
                continue
            minutes = int(t[11:13]) * 60 + int(t[14:16])
            val = float(r["value"])
            if minutes % 15 == 0 and 0 < minutes < 1440 and 0 <= val <= 1000:
                slots[minutes] = val
    if len(set(slots.values())) < 3:
        return
    for hour in range(24):
        a = [slots[x] for x in range(hour * 60 + 15, hour * 60 + 61, 15) if x in slots]
        if len(a) >= 3:
            yield f"{date}T{hour:02d}:00", sum(a) / len(a), len(a)


def main():
    rows = []
    for site, city in CITIES.items():
        if str(site) not in STATIONS:
            continue
        days = dates(site)
        h = grid(site, days)
        n = len(rows)
        for d in days:
            p = CACHE / f"location-{site}-{d:%Y%m%d}.csv.gz"
            if not p.exists():
                continue
            for stamp, pm, slots in target(p, site, d):
                x = h[stamp]
                if all(v is not None and v >= 0 for v in x):
                    rows.append(
                        [site, city, stamp, *x, pm, slots, int(site not in DEVELOPMENT)]
                    )
        print(site, city, len(rows) - n, flush=True)
    with OUT.open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["site", "city", "stamp", *VARS, "cams", "pm25", "slots", "held"])
        w.writerows(rows)
    print(len(rows), hashlib.sha256(OUT.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
