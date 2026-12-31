"""Prepare delayed local history and an untouched, spatially separate audit set."""

from datetime import date, datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
import json, time
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree
from download import CACHE, ROOT, BASE, fetch, save
from live_data import VARS, API, CITIES, DEVELOPMENT, STATIONS, target

# Fixed before computing any new model scores. Pan Bazaar is diagnostic only.
FRESH = {
    3409391: "Silchar",
    10901: "Kohima",
    5615: "Durgapur",
    5559: "Gaya",
    5551: "Amritsar",
    5569: "Ludhiana",
    860: "Agra",
    10907: "Gwalior",
    10911: "Jabalpur",
    7289: "Mysuru",
    3409492: "Vijayawada",
    5592: "Nashik",
    5585: "Udaipur",
    5642: "Aurangabad",
    5542: "Jalandhar",
    5636: "Kota",
}
EXAMPLE = 42240
LAGS = [4, 8, 12, 16]
FIRST = date(2026, 9, 10)
LAST = date(2026, 12, 28)
DAYS = [FIRST + timedelta(days=i) for i in range(-16, (LAST - FIRST).days + 1, 4)]
MONITORS = json.loads((ROOT / "frontend/public/monitors.json").read_bytes())["stations"]
IST = timezone(timedelta(hours=5, minutes=30))
DIR = CACHE / "peak"
DIR.mkdir(exist_ok=True, parents=True)


def index(site, year=2026):
    file = DIR / f"{site}-{year}.xml"
    if not file.exists():
        prefix = f"records/csv.gz/locationid={site}/year={year}/"
        file.write_bytes(fetch(BASE + "?list-type=2&prefix=" + prefix))
    root = ElementTree.fromstring(file.read_bytes())
    assert root.findtext("{*}IsTruncated") == "false"
    out = {}
    for r in root.findall(".//{*}Contents"):
        key = r.findtext("{*}Key")
        d = datetime.strptime(key[-15:-7], "%Y%m%d").date()
        published = datetime.fromisoformat(r.findtext("{*}LastModified")).astimezone(
            IST
        )
        out[d] = (key, published.replace(tzinfo=None))
    return out


def collect():
    assert set(FRESH.values()).isdisjoint(CITIES.values())
    assert set(FRESH).isdisjoint(CITIES)
    assert not set(FRESH).difference(map(int, MONITORS))
    tasks = [(s, y) for s in DEVELOPMENT if str(s) in STATIONS for y in [2025, 2026]]
    tasks += [(s, 2026) for s in [*FRESH, EXAMPLE]]
    with ThreadPoolExecutor(6) as pool:
        files = dict(zip(tasks, pool.map(lambda t: index(*t), tasks)))
        keys = []
        for site in [*FRESH, EXAMPLE]:
            dates = (
                DAYS
                if site != EXAMPLE
                else [LAST - timedelta(days=i) for i in [0, *LAGS]]
            )
            listing = files[site, 2026]
            keys += [listing[d][0] for d in dates if d in listing]
        print("Station files:", len(keys), flush=True)
        assert not sum(pool.map(save, keys))
    for site in [*FRESH, EXAMPLE]:
        path = DIR / f"grid-{site}.json"
        if path.exists():
            continue
        point = MONITORS[str(site)]
        url = API + urlencode(
            dict(
                latitude=point["lat"],
                longitude=point["lon"],
                domains="cams_global",
                timezone="Asia/Kolkata",
                hourly=",".join(VARS),
                start_date=DAYS[0],
                end_date=LAST,
            )
        )
        body = fetch(url)
        assert "hourly" in json.loads(body)
        path.write_bytes(body)
        print("Grid", site, flush=True)
        time.sleep(1.5)


def audit_rows(sites):
    for s, city in sites.items():
        r = json.loads((DIR / f"grid-{s}.json").read_bytes())
        assert r["utc_offset_seconds"] == 19800
        assert all(
            r["hourly_units"][k]
            in ([""] if k == "aerosol_optical_depth" else ["µg/m³", "μg/m³"])
            for k in VARS
        )
        h = r["hourly"]
        grid = {t: [h[k][i] for k in VARS] for i, t in enumerate(h["time"])}
        STATIONS[str(s)] = MONITORS[str(s)]
        listing = index(s)
        for d in (
            DAYS if s != EXAMPLE else [LAST - timedelta(days=i) for i in [0, *LAGS]]
        ):
            if d not in listing:
                continue
            path = CACHE / Path(listing[d][0]).name
            for stamp, pm, n in target(path, s, d):
                x = grid[stamp]
                if all(v is not None and v >= 0 for v in x):
                    yield dict(
                        site=s,
                        city=city,
                        stamp=stamp,
                        pm25=pm,
                        slots=n,
                        **dict(zip(VARS, x)),
                    )


if __name__ == "__main__":
    collect()
