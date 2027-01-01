"""Predeclared out-of-city evaluation. Collect raw files before looking at scores."""

from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from pathlib import Path
import json, time
import pandas as pd
from weather_data import W, WEATHER, POINTS
from weather_holdout import SITES, CITIES, FINAL, FRESH, TEST, EXTRA
from peak_data import index
from live_data import API, VARS, target, STATIONS
from download import save, CACHE, fetch
from weather_features import climate, FULL
from phase2 import prepare
import numpy as np

D = CACHE / "extreme"
D.mkdir(exist_ok=True)
CUT = date(2026, 12, 19)
NEW = {
    5603: "Pithampur",
    5619: "Singrauli",
    5638: "Pali",
    6930: "Yamuna Nagar",
    6940: "Khanna",
    6944: "Bhiwani",
    6951: "Sonipat",
    6952: "Sirsa",
    6963: "Jind",
    6964: "Ambala",
    6971: "Kaithal",
    6985: "Bulandshahr",
    7280: "Palwal",
    8319: "Hapur",
    8245: "Katni",
    229728: "Bettiah",
    270723: "Bhagalpur",
    3409339: "Buxar",
    3409368: "Bhilai",
    3409377: "Baripada",
    3409441: "Kolhapur",
    3409456: "Akola",
    11577: "Shivamogga",
    220353: "Udupi",
    3409375: "Nalbari",
    363601: "Sivasagar",
    3409506: "Cuttack",
    358456: "Anantapur",
    3409427: "Sikar",
    3409424: "Sri Ganganagar",
}
ADD = {
    **SITES,
    **FINAL,
    **TEST,
    **FRESH,
    6949: "Dharuhera",
    6936: "Bahadurgarh",
    6953: "Manesar",
    6969: "Fatehabad",
    6970: "Narnaul",
    6972: "Ballabgarh",
    7282: "Kurukshetra",
    10725: "Charkhi Dadri",
    10645: "Hajipur",
    229731: "Motihari",
    270704: "Munger",
    301388: "Baghpat",
    301391: "Samastipur",
    3409481: "Boisar",
    3409504: "Angul",
    5608: "Brajrajnagar",
}
assert set(NEW.values()).isdisjoint([*ADD.values(), *CITIES.values(), *EXTRA.values()])
assert not set(NEW) & set(ADD)


def periods(audit):
    return (
        [(CUT, date(2026, 12, 28), 1)]
        if audit
        else [
            (date(2026, 10, 1), date(2026, 12, 14), 4),
            (date(2025, 11, 1), date(2026, 1, 31), 6),
        ]
    )


def retrieve(s, start, end):
    p = POINTS[str(s)]
    for key, api, fields, opts in [
        ("air", API, VARS, dict(domains="cams_global")),
        (
            "met",
            "https://historical-forecast-api.open-meteo.com/v1/forecast?",
            WEATHER,
            dict(models="gfs_global"),
        ),
    ]:
        path = D / f"{s}-{start}-{key}.json"
        if path.exists():
            continue
        url = api + urlencode(
            dict(
                latitude=p["lat"],
                longitude=p["lon"],
                hourly=",".join(fields),
                timezone="Asia/Kolkata",
                start_date=start - timedelta(days=1),
                end_date=end,
                **opts,
            )
        )
        data = fetch(url)
        r = json.loads(data)
        assert r["utc_offset_seconds"] == 19800 and r["hourly"]["time"][0][:10] == str(
            start - timedelta(days=1)
        )
        path.write_bytes(data)
        time.sleep(0.9)


def collect(audit):
    with ThreadPoolExecutor(6) as pool, ThreadPoolExecutor(2) as grids:
        for start, end, step in periods(audit):

            def run(s):
                listing = {
                    d: v
                    for y in range(start.year, end.year + 1)
                    for d, v in index(s, y).items()
                    if start <= d <= end and (d - start).days % step == 0
                }
                if listing:
                    retrieve(s, start, end)
                    assert not sum(pool.map(save, [v[0] for v in listing.values()]))
                print(s, start, len(listing), flush=True)

            list(grids.map(run, NEW if audit else ADD))


def assemble(audit, output=None):
    frames = []
    for start, end, step in periods(audit):
        for s, city in (NEW if audit else ADD).items():
            path = D / f"{s}-{start}-air.json"
            if not path.exists():
                continue
            STATIONS[str(s)] = POINTS[str(s)]
            h = json.loads(path.read_bytes())
            assert all(
                h["hourly_units"][k]
                in ([""] if k == "aerosol_optical_depth" else ["µg/m³", "μg/m³"])
                for k in VARS
            )
            air = pd.DataFrame(h["hourly"]).set_index("time")[VARS]
            met = climate(
                s, D / f"{s}-{start}-met.json", air.to_numpy().tolist(), air.index
            )
            rows = []
            listings = {y: index(s, y) for y in range(start.year, end.year + 1)}
            for i in range(0, (end - start).days + 1, step):
                d = start + timedelta(days=i)
                loc = listings[d.year].get(d)
                if not loc or (not audit and loc[1].date() >= CUT):
                    continue
                for t, y, n in target(CACHE / Path(loc[0]).name, s, d):
                    rows.append(
                        dict(stamp=t, pm25=y, city=city, site=s, available=loc[1])
                    )
            if rows:
                f = pd.DataFrame(rows).join(air, on="stamp").join(met, on="stamp")
                assert np.allclose(f.pm10, f["check"], equal_nan=True)
                frames.append(f[(f[VARS] >= 0).all(axis=1)])
    x = prepare(pd.concat(frames, ignore_index=True))
    x["complete"] = np.isfinite(x[FULL]).all(axis=1)
    x.to_csv(D / (output or ("audit.csv" if audit else "more.csv")), index=False)
    print(len(x), x.city.nunique(), x.complete.sum())


if __name__ == "__main__":
    import sys

    audit = "--audit" in sys.argv
    if "--assemble" in sys.argv:
        assemble(audit)
    else:
        collect(audit)
