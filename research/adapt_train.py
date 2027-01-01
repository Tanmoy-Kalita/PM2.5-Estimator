"""Use previously published site reports only in the optional station branch."""

from datetime import date, timedelta
from statistics import median
from phase5_train import (
    V,
    PUBLIC,
    ROOT,
    SETTINGS,
    json,
    hashlib,
    pd,
    np,
    metrics,
    aggregate,
    export,
    CatBoostRegressor,
    split,
)
from peak_train import HISTORY, FEATURES, context, fit_station, LAGS
from phase5_features import FULL, MET
from adapt_data import CHECK, START

EXTRA = [
    "recentLevel",
    "recentChange",
    "lowProfile",
    "highProfile",
    "priorSpread",
    "reportedHigh",
    "typicalPM10",
    "localRatio",
]
RECIPES = {
    "Weather": FULL + HISTORY,
    "Recent": FULL + HISTORY + EXTRA,
    "History and weather": FULL + MET + HISTORY + EXTRA,
}


def build(df):
    days = {}
    available = {}
    for row in df.itertuples():
        key = (row.site, date.fromisoformat(row.date))
        days.setdefault(key, []).append(
            (int(row.stamp[11:13]), row.pm25, row.pm10, row.carbon_monoxide)
        )
        available[key] = row.available
    assert not df.duplicated(["site", "stamp"]).any()
    extra = []
    keep = []
    for row in df.itertuples():
        stamp = pd.Timestamp(row.stamp)
        keys = [(row.site, stamp.date() - timedelta(days=n)) for n in LAGS]
        valid = [
            k for k in keys if len(days.get(k, ())) >= 12 and available[k] <= stamp
        ]
        if len(valid) < 2:
            continue
        assert all(
            k[1] < stamp.date() and k[0] == row.site and available[k] <= stamp
            for k in valid
        )
        use = [days[k] for k in valid]
        history = context(use, stamp.hour, row.pm10, row.carbon_monoxide)
        levels = [median(r[1] for r in day) for day in use]
        local = []
        for day in use:
            close = [r for r in day if (r[0] - stamp.hour + 26) % 24 <= 4]
            local.append(median(r[1] for r in (close if len(close) >= 2 else day)))
        pm = median(median(r[2] for r in day) for day in use)
        extra.append(
            history
            + [
                levels[0],
                levels[0] - history[0],
                min(local),
                max(local),
                max(levels) - min(levels),
                sum(r[1] > 100 for day in use for r in day) / sum(map(len, use)),
                pm,
                (history[0] + 10) / (pm + 10),
            ]
        )
        keep.append(row.Index)
    d = df.loc[keep].copy()
    d[HISTORY + EXTRA] = extra
    return d


def train(a, name):
    return CatBoostRegressor(
        **dict(SETTINGS, iterations=128, l2_leaf_reg=18), loss_function="Huber:delta=30"
    ).fit(a[RECIPES[name]], a.pm25 - a.profile)


def main():
    df = pd.read_pickle(V / "dev.pkl")
    assert not set(df.site) & set(CHECK)
    assert df.available.max() < pd.Timestamp(START)
    d = build(df)
    d = d[d.usable]
    assert not set(d.city) & set(CHECK.values())
    print("available", len(d), d.city.nunique(), flush=True)
    stats = {name: [] for name in ["Previous", *RECIPES]}
    folds = []
    residuals = {name: [] for name in RECIPES}
    for i in range(5):
        a, b = split(d, i)
        folds.append(
            dict(
                n=len(b),
                train=len(a),
                lastRelease=str(a.available.max()),
                start=b.date.min(),
                end=b.date.max(),
                trainCities=sorted(a.city.unique()),
                cities=sorted(b.city.unique()),
            )
        )
        # Compare refitted recipe on identical training observations.
        _, p = fit_station(a, b, "Residual")
        stats["Previous"].append(metrics(b, p))
        for name, cols in RECIPES.items():
            p = np.maximum(0, b.profile.to_numpy() + train(a, name).predict(b[cols]))
            stats[name].append(metrics(b, p))
            residuals[name].extend(np.abs(p - b.pm25) / (p + 15))
        print("fold", i, len(a), len(b), flush=True)
    cv = {k: aggregate(v) for k, v in stats.items()}

    def ranks(k):
        values = stats[k]
        return [sum(x["severe"][m] for x in values) for m in ["hits", "falseAlarms"]]

    for k, v in cv.items():
        print(k, v["all"]["mae"], v["severe"]["mae"], ranks(k), flush=True)

    def loss(k):
        hits, fp = ranks(k)
        return (
            cv[k]["all"]["mae"][0]
            + 0.25 * cv[k]["severe"]["mae"][0]
            + 0.02 * (fp - hits)
        )

    best = min(RECIPES, key=loss)
    cols = RECIPES[best]
    estimator = train(d, best)
    m = export(estimator, cols)
    radius = sorted(residuals[best])[int(np.ceil(0.9 * (len(residuals[best]) + 1))) - 1]
    m.update(
        name="Residual",
        radius=radius,
        domain={k: [float(d[k].min()), float(d[k].max())] for k in cols},
    )
    buf = json.dumps(m, allow_nan=False, separators=(",", ":")).encode()
    (V / "local_model.json").write_bytes(buf)
    estimator.save_model(str(V / "local.cbm"))
    report = dict(
        chosen=best,
        stats=stats,
        summary=cv,
        folds=folds,
        cities=sorted(d.city.unique()),
        latest=str(d.available.max()),
        training=metrics(
            d, np.maximum(0, d.profile.to_numpy() + estimator.predict(d[cols]))
        ),
        frozen=hashlib.sha256(buf).hexdigest(),
    )
    (ROOT / "research/adapt_cv.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print("Frozen", best, report["frozen"])


if __name__ == "__main__":
    main()
