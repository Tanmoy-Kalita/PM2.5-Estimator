"""Post-hoc sensitivity check. Never used for prediction or training."""

import csv, gzip, json
from statistics import median
import numpy as np
import pandas as pd
from peak_data import CACHE, ROOT, DIR, EXAMPLE, LAST
from peak_audit import gain
from peak_train import OUT


def fixed_ratio(rows, site, day):
    pairs = {}
    for r in rows:
        if (
            r["parameter"] not in ("pm25", "pm10")
            or r["location_id"] != str(site)
            or not r["datetime"].startswith(day + "T")
            or not r["datetime"].endswith("+05:30")
            or r["units"] != "µg/m³"
            or not r["value"].strip()
        ):
            continue
        val = float(r["value"])
        if 0 < val <= 1000:
            pairs.setdefault(r["datetime"], {})[r["parameter"]] = val
    ratios = [v["pm25"] / v["pm10"] for v in pairs.values() if len(v) == 2]
    if len(ratios) < 12:
        return None
    center = median(ratios)
    tight = sum(abs(x - center) <= 0.001 for x in ratios)
    return dict(
        n=len(ratios), near=tight, ratio=center, flag=tight >= 0.95 * len(ratios)
    )


def inspect(site, day):
    path = CACHE / f"location-{site}-{day.replace('-','')}.csv.gz"
    with gzip.open(path, "rt", encoding="utf8") as f:
        return fixed_ratio(csv.DictReader(f), site, day)


def flags(df):
    sites = {}
    flag = []
    missing = 0
    for (site, day), g in df.groupby(["site", df.stamp.str[:10]]):
        check = inspect(site, day)
        if not check:
            missing += 1
        elif check["flag"]:
            sites[g.city.iloc[0]] = sites.get(g.city.iloc[0], 0) + 1
            flag.extend(g.index.tolist())
    return (
        dict(
            flaggedDays=sum(sites.values()),
            flaggedHours=len(flag),
            insufficientDays=missing,
            byCity=sites,
        ),
        flag,
    )


def date_intervals(df, other):
    # Resample adjacent groups of three sampled dates, keeping all cities together.
    days = sorted(df.date.unique())
    count = len(days)
    starts = np.random.default_rng(312).integers(count, size=(10000, (count + 2) // 3))
    blocks = (starts[:, :, None] + np.arange(3)) % count
    ix = blocks.reshape(len(starts), -1)[:, :count]
    out = {}
    for k, g in [
        ("all", df),
        ("high", df[df.pm25 > 60]),
        ("severe", df[df.pm25 > 100]),
    ]:
        change = (g[other] - g.pm25).abs() - (g.Station - g.pm25).abs()
        cluster = (
            change.groupby(g.date)
            .agg(["sum", "size"])
            .reindex(days, fill_value=0)
            .to_numpy()
        )
        draws = cluster[ix].sum(axis=1)
        draws = draws[draws[:, 1] > 0]
        out[k] = np.quantile(draws[:, 0] / draws[:, 1], [0.025, 0.975]).tolist()
    return out


if __name__ == "__main__":
    dev = pd.read_csv(OUT)
    a, _ = flags(dev[dev.held == 0])
    df = pd.read_csv(DIR / "audit.csv")
    b, ids = flags(df)
    retained = df.drop(ids)
    # Stricter check excludes whole cities with any flagged day.
    retainedCities = df[~df.city.isin(b["byCity"])]

    def outcome(d):
        return dict(
            all=gain(d), high=gain(d[d.pm25 > 60]), severe=gain(d[d.pm25 > 100])
        )

    result = dict(
        example=inspect(EXAMPLE, str(LAST)),
        development=a,
        test=b,
        byDate={k: date_intervals(df, k) for k in ("Regional", "History")},
        excludingDays=outcome(retained),
        excludingCities=outcome(retainedCities),
    )
    (ROOT / "research/peak_quality.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    print(result)
