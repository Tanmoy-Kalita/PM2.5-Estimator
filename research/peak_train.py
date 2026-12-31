"""Train only on development cities. Offline audit is a separate step."""

import json, hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta, datetime
from statistics import median
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from peak_data import DIR, index, LAGS, FRESH
from live_train import INPUTS, VARS, DEVELOPMENT, CUTOFF, OUT, errors, pack, score

HISTORY = ["typical", "profile", "pmChange", "coChange"]
FEATURES = INPUTS + HISTORY
GROUPS = ("all", "ordinary", "high", "severe")


def context(days, h, pm, co):
    # Day medians resist isolated glitches. Smooth local diurnal pattern over +/- 2 hours.
    if len(days) < 2:
        return None
    nearby = [[r for r in day if (r[0] - h + 2) % 24 <= 4] for day in days]
    local = [block if len(block) >= 2 else day for block, day in zip(nearby, days)]

    def mid(groups, k):
        return median([median([row[k] for row in group]) for group in groups])

    return [
        mid(days, 1),
        mid(local, 1),
        (pm + 15) / (mid(local, 2) + 15),
        (co + 100) / (mid(local, 3) + 100),
    ]


def engineer(df):
    d = df.copy().sort_values(["site", "stamp"]).reset_index(drop=True)
    stamps = pd.to_datetime(d.stamp)
    assert not d.duplicated(["site", "stamp"]).any()
    d["date"] = stamps.dt.date
    for name, v in [
        ("hour", stamps.dt.hour * np.pi / 12),
        ("month", (stamps.dt.month - 1) * np.pi / 6),
    ]:
        d[name + "Sin"] = np.sin(v).round(8)
        d[name + "Cos"] = np.cos(v).round(8)
    listings = {(s, y): index(s, y) for s, y in set(zip(d.site, stamps.dt.year))}
    days, published = {}, {}
    for row in d.itertuples():
        key = (row.site, row.date)
        if key not in published:
            published[key] = listings[row.site, row.date.year][row.date][1]
        days.setdefault(key, []).append(
            (int(row.stamp[11:13]), row.pm25, row.pm10, row.carbon_monoxide)
        )
    extra = []
    for row in d.itertuples():
        cutoff = datetime.fromisoformat(row.stamp)
        history = [(row.site, row.date - timedelta(days=lag)) for lag in LAGS]
        use = [
            k for k in history if len(days.get(k, [])) >= 12 and published[k] <= cutoff
        ]
        assert all(k[1] < row.date and k[0] == row.site for k in use)
        features = context(
            [days[k] for k in use], cutoff.hour, row.pm10, row.carbon_monoxide
        )
        extra.append(
            [published[row.site, row.date], len(use), *(features or [np.nan] * 4)]
        )
    d[["available", "days", *HISTORY]] = pd.DataFrame(extra)
    assert d[INPUTS].notna().all().all()
    assert d.loc[d.days >= 2, FEATURES].notna().all().all()
    return d


def develop():
    raw = pd.read_csv(OUT)
    d = engineer(raw[raw.held == 0])
    assert set(d.city).isdisjoint(FRESH.values()) and d.date.max() < CUTOFF
    return d


def regressor():
    return GradientBoostingRegressor(
        n_estimators=96,
        max_depth=3,
        min_samples_leaf=60,
        learning_rate=0.065,
        random_state=42,
        loss="huber",
        alpha=0.85,
    )


def describe(d, p):
    return {
        g: errors(d.pm25[mask], np.array(p)[mask])
        for g, mask in zip(
            GROUPS, [d.pm25 >= 0, d.pm25 <= 60, d.pm25 > 60, d.pm25 > 100]
        )
    }


def split(d, i):
    start = CUTOFF - timedelta(days=75 * (5 - i))
    sites = list(DEVELOPMENT)[i::5]
    a = d[(d.available < pd.Timestamp(start)) & (d.date < start) & ~d.site.isin(sites)]
    b = d[
        (d.date >= start) & (d.date < start + timedelta(days=75)) & d.site.isin(sites)
    ]
    assert a.date.max() < b.date.min() and set(a.city).isdisjoint(b.city)
    assert a.available.max() < pd.Timestamp(b.date.min())
    return a, b


def fit_station(train, test, name):
    weights = np.where(train.pm25 > 60, 1.75, 1.0) if name == "Weighted" else None
    if name == "History":
        return None, test.profile.to_numpy()
    residual = name == "Residual"
    y = train.pm25 - train.profile if residual else train.pm25
    m = regressor().fit(train[FEATURES], y, sample_weight=weights)
    pred = m.predict(test[FEATURES])
    if residual:
        pred += test.profile.to_numpy()
    if name == "Blend":
        pred = (pred + test.profile.to_numpy()) / 2
    return m, np.maximum(0, pred)


def station_score(m, row):
    profile = row[FEATURES.index("profile")]
    if m["name"] == "History":
        return profile
    if m["name"] == "Residual":
        return score(dict(m, bias=m["bias"] + profile), row)
    if m["name"] == "Blend":
        return score(dict(m, bias=m["bias"] + profile), row) / 2
    return score(m, row)


def fold(d, i):
    a, b = split(d, i)
    prior = regressor().fit(a[INPUTS], a.pm25)
    base = np.maximum(0, prior.predict(b[INPUTS]))
    train = a[a.days >= 2]
    ok = b.days >= 2
    out = {"Regional": base, "History": np.where(ok, b.profile, base)}
    for name in ["Local", "Weighted", "Residual"]:
        p = base.copy()
        _, p[ok] = fit_station(train, b.loc[ok], name)
        out[name] = p
    out["Blend"] = (out["Local"] + out["History"]) / 2
    print("Fold", i + 1, len(a), len(train), len(b), sum(ok), flush=True)
    return (
        dict(
            cities=sorted(b.city.unique()),
            trainEnd=str(a.date.max()),
            lastRelease=str(a.available.max()),
            start=str(b.date.min()),
            end=str(b.date.max()),
            n=len(b),
            eligible=int(ok.sum()),
        ),
        b,
        out,
    )


def validate(d):
    with ThreadPoolExecutor(2) as pool:
        folds = list(pool.map(lambda i: fold(d, i), range(5)))
    stats = {}
    for name in folds[0][2]:
        f = [describe(b, p[name]) for _, b, p in folds]
        avg = {
            g: {
                k: [float(np.mean(v)), float(np.std(v, ddof=1))]
                for k in ["mae", "rmse", "bias"]
                for v in [[x[g][k] for x in f if x[g]["n"]]]
            }
            for g in GROUPS
        }
        stats[name] = dict(folds=f, summary=avg)
        print(
            name,
            "MAE",
            *[round(avg[g]["mae"][0], 2) for g in GROUPS],
            "RMSE",
            round(avg["all"]["rmse"][0], 2)
        )

    # Require ordinary-hour MAE no worse than regional. Minimize a fixed overall/peak composite on folds only.
    def cost(k):
        r = stats[k]["summary"]
        if r["ordinary"]["mae"][0] > stats["Regional"]["summary"]["ordinary"]["mae"][0]:
            return np.inf
        return 0.65 * r["all"]["mae"][0] + 0.35 * r["high"]["mae"][0]

    chosen = min(stats, key=cost)
    print("CV choice", chosen)
    assert chosen != "Regional", "Keep the existing regional model."
    residuals = sorted(
        abs(row.pm25 - pred) / (15 + pred)
        for _, b, p in folds
        for row, pred in zip(b.itertuples(), p[chosen])
        if row.days >= 2
    )
    radius = residuals[int(np.ceil(0.9 * (len(residuals) + 1))) - 1]
    return (
        dict(chosen=chosen, stats=stats, folds=[meta for meta, _, _ in folds]),
        radius,
    )


def freeze():
    d = develop()
    result, radius = validate(d)
    a = d[(d.days >= 2) & (d.available < pd.Timestamp(CUTOFF))]
    model, pred = fit_station(a, a, result["chosen"])
    m = (
        pack(model, FEATURES, VARS + HISTORY)
        if model
        else dict(order=FEATURES, required=VARS + HISTORY, type="median")
    )
    m.update(
        sites=[],
        name=result["chosen"],
        radius=radius,
        domain={k: [float(a[k].min()), float(a[k].max())] for k in VARS + HISTORY},
    )
    assert np.allclose(
        pred,
        [station_score(m, row) for row in a[FEATURES].to_numpy()],
        rtol=0,
        atol=1e-8,
    )
    result.update(
        train=describe(a, pred),
        lastRelease=str(a.available.max()),
        lags=LAGS,
        dataHash=hashlib.sha256(OUT.read_bytes()).hexdigest(),
        features=FEATURES,
    )
    frozen = json.dumps(
        dict(model=m, results=result), allow_nan=False, separators=(",", ":")
    )
    (DIR / "frozen.json").write_text(frozen, encoding="utf8")
    print(
        "Frozen",
        hashlib.sha256(frozen.encode()).hexdigest(),
        result["train"]["all"],
        flush=True,
    )


if __name__ == "__main__":
    freeze()
