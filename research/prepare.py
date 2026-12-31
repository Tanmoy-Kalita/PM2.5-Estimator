"""Build station days with matching units, local dates and equal weight per hour."""

import csv, gzip, json, math, hashlib
from collections import defaultdict
import numpy as np
import pandas as pd
from download import STATIONS, CACHE, ROOT, FIRST, LAST, fetch

LIMITS = {
    "pm25": ("µg/m³", 0, 1000),
    "pm10": ("µg/m³", 0, 1500),
    "o3": ("µg/m³", 0, 600),
    "relativehumidity": ("%", 0, 100),
    "temperature": ("c", -5, 55),
}
CAMS = "https://air-quality-api.open-meteo.com/v1/air-quality?latitude=18.52&longitude=73.85&timezone=Asia%2FKolkata&start_date=2025-03-01&end_date=2026-12-20&domains=cams_global&hourly=pm10%2Cnitrogen_dioxide%2Cozone%2Ccarbon_monoxide%2Cpm2_5"


def day(path, site, date):
    slots = defaultdict(dict)
    with gzip.open(path, "rt", encoding="utf8") as f:
        for row in csv.DictReader(f):
            k, t = row["parameter"], row["datetime"]
            if k not in LIMITS:
                continue
            assert int(row["location_id"]) == site
            unit, lo, hi = LIMITS[k]
            if (
                not t.endswith("+05:30")
                or not t.startswith(date)
                or row["units"] != unit
            ):
                continue
            v = float(row["value"])
            if lo <= v <= hi:
                slots[k][t] = v
    out = {}
    for k, values in slots.items():
        hours = defaultdict(list)
        for t, v in values.items():
            hours[t[11:13]].append(v)
        if len(hours) >= 18 and len(set(values.values())) >= 3:
            out[k] = round(
                float(np.mean([sum(vs) / len(vs) for vs in hours.values()])), 3
            )
    return out


def prepare():
    path = CACHE / "cams2025-03-01.json"
    if not path.exists():
        path.write_bytes(fetch(CAMS))
    r = json.loads(path.read_bytes())
    assert r["utc_offset_seconds"] == 19800 and all(
        u == "μg/m³" for k, u in r["hourly_units"].items() if k != "time"
    )
    c = pd.DataFrame(r["hourly"])
    assert c.time.is_unique and c.dropna().shape == c.shape
    cams = (
        c.drop(columns="time")
        .groupby(c.time.str[:10])
        .mean()
        .round(3)
        .add_prefix("grid_")
    )
    assert (c.groupby(c.time.str[:10]).size() == 24).all()
    rows = []
    for site in STATIONS:
        for d in pd.date_range(FIRST, LAST):
            p = CACHE / f"location-{site}-{d:%Y%m%d}.csv.gz"
            date = d.strftime("%Y-%m-%d")
            rows.append(
                dict(
                    site=site,
                    date=date,
                    file=int(p.exists()),
                    **(day(p, site, date) if p.exists() else {}),
                )
            )
    df = pd.DataFrame(rows).join(cams, on="date")
    assert not df.duplicated(["site", "date"]).any() and df.grid_pm10.notna().all()
    print(df.groupby("site").count().to_string())
    print(df.groupby("site").pm25.describe())
    print(df[df.pm25.isna()].groupby("site").count().to_string())
    print("files", df.file.sum(), "inversions", (df.pm25 > df.pm10).sum())
    out = ROOT / "research" / "daily.csv"
    df.sort_values(["date", "site"]).sort_index(axis=1).to_csv(
        out, index=False, lineterminator="\n"
    )
    print(hashlib.sha256(out.read_bytes()).hexdigest())


if __name__ == "__main__":
    prepare()
