"""Fit the Pune estimators, run a chronological benchmark, export portable models."""

from pathlib import Path
import hashlib, json, sys
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import TimeSeriesSplit
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from download import ROOT, STATIONS

sys.path.insert(0, str(ROOT))
from src.estimate import score, vector
from src.config import BEST_PARAMS

SITES = {str(i): n for i, n in STATIONS.items() if i != 11613}
CUTOFF = "2026-09-01"
FIELDS = ["pm10", "o3", "relativehumidity", "temperature"]
GRID = ["grid_pm10", "grid_nitrogen_dioxide", "grid_ozone", "grid_carbon_monoxide"]
ROUTES = {"full": FIELDS, "particle": ["pm10"], "gas": FIELDS[1:], "grid": GRID}
LIMITS = dict(
    zip(
        FIELDS + GRID,
        [
            [0, 500],
            [0, 200],
            [0, 100],
            [-5, 55],
            [0, 500],
            [0, 300],
            [0, 500],
            [0, 4000],
        ],
    )
)
PUBLIC = ROOT / "frontend/public"
DATA = ROOT / "research/daily.csv"
ALL_DATES = pd.date_range("2025-03-01", "2026-12-20").strftime("%Y-%m-%d").to_numpy()
DEV = ALL_DATES[ALL_DATES < CUTOFF]
FOLDS = [
    (DEV[a], DEV[b]) for a, b in TimeSeriesSplit(n_splits=5, test_size=75).split(DEV)
]


def models():
    return {
        "Seasonal median": None,
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=12)),
        "KNN": make_pipeline(
            StandardScaler(), KNeighborsRegressor(n_neighbors=12, weights="uniform")
        ),
        "Original RF": RandomForestRegressor(**BEST_PARAMS["RF"], n_jobs=2),
        "Boosting": GradientBoostingRegressor(
            n_estimators=80,
            max_depth=2,
            min_samples_leaf=9,
            learning_rate=0.065,
            random_state=42,
        ),
    }


def errors(y, p):
    e = np.asarray(p) - np.asarray(y)
    return (
        dict(
            n=len(e),
            mae=float(np.abs(e).mean()),
            rmse=float(np.sqrt((e * e).mean())),
            bias=float(e.mean()),
        )
        if len(e)
        else dict(n=0)
    )


def pack(model, order, keys):
    out = dict(order=order, required=keys, sites=list(SITES))
    if hasattr(model, "steps"):
        scaler, reg = model.steps[0][1], model.steps[1][1]
        w = reg.coef_ / scaler.scale_
        return dict(
            out,
            type="ridge",
            weights=w.tolist(),
            bias=float(reg.intercept_ - scaler.mean_ @ w),
        )

    def encode(t, i=0):
        if t.children_left[i] == -1:
            return float(t.value[i, 0, 0] * model.learning_rate)
        return [
            int(t.feature[i]),
            float(t.threshold[i]),
            encode(t, t.children_left[i]),
            encode(t, t.children_right[i]),
        ]

    return dict(
        out,
        type="boost",
        bias=float(model.init_.constant_[0, 0]),
        trees=[encode(t.tree_) for t in model.estimators_[:, 0]],
    )


def get_data():
    d = pd.read_csv(DATA, dtype={"site": str})
    assert not d.duplicated(["date", "site"]).any() and d.shape[0] == 5 * len(ALL_DATES)
    d = d[d.site.isin(SITES)].copy()
    for k, (lo, hi) in LIMITS.items():
        d.loc[~d[k].between(lo, hi), k] = np.nan
    angle = (pd.to_datetime(d.date).dt.month - 1) * np.pi / 6
    d["sine"], d["cosine"] = np.sin(angle), np.cos(angle)
    for i in SITES:
        d["site_" + i] = (d.site == i).astype(float)
    d["quarter"] = pd.to_datetime(d.date).dt.quarter
    return d


def paired(d, before, after):
    """95% paired moving-block bootstrap for MAE gain. Keep dates together."""
    t = (
        pd.DataFrame({"v": abs(before - d.pm25) - abs(after - d.pm25), "day": d.date})
        .groupby("day")
        .v.agg(["sum", "count"])
    )
    t = t.reindex(ALL_DATES[ALL_DATES >= CUTOFF], fill_value=0).to_numpy()
    rng = np.random.default_rng(42)
    idx = (rng.integers(0, len(t), (2000, 16, 1)) + np.arange(7)) % len(t)
    v = t[idx].sum(axis=(1, 2))
    return np.quantile(v[:, 0] / v[:, 1], [0.025, 0.975]).tolist()


def fit(train, evaluation, cols, name, m):
    if m is None:
        # A station-quarter median, falling back to station then network.
        by = train.groupby(["site", "quarter"]).pm25.median().to_dict()
        site = train.groupby("site").pm25.median().to_dict()
        common = train.pm25.median()
        pred = lambda a: np.array(
            [by.get((s, q), site.get(s, common)) for s, q in zip(a.site, a.quarter)]
        )
    else:
        m.fit(train[cols], train.pm25)
        pred = lambda a: np.maximum(0, m.predict(a[cols]))
    return pred(train), pred(evaluation)


def benchmark(d, keys, route):
    sub = d.dropna(subset=[*keys, "pm25"])
    train = sub[sub.date < CUTOFF]
    test = sub[sub.date >= CUTOFF].copy()
    cols = keys + ["sine", "cosine"] + ["site_" + s for s in SITES]
    stats = {k: dict(folds=[]) for k in models()}
    if route == "grid":
        stats["CAMS"] = {"folds": []}
    residuals = {k: [] for k in stats}
    for earlier, later in FOLDS:
        a = train[train.date.isin(earlier)]
        b = train[train.date.isin(later)]
        assert a.date.max() < b.date.min() and b.date.max() < CUTOFF
        for name, m in models().items():
            _, p = fit(a, b, cols, name, m)
            stats[name]["folds"].append(errors(b.pm25, p))
            residuals[name].extend(abs(b.pm25 - p) / (15 + p))
        if route == "grid":
            stats["CAMS"]["folds"].append(errors(b.pm25, b.grid_pm2_5))
    for name, record in stats.items():
        for metric in ["mae", "rmse"]:
            vs = [f[metric] for f in record["folds"]]
            record[metric] = [float(np.mean(vs)), float(np.std(vs, ddof=1))]
    # Only these two low-footprint representations are eligible for shipping.
    chosen = min(["Ridge", "Boosting"], key=lambda n: stats[n]["mae"][0])
    radii = sorted(residuals[chosen])
    radius = float(
        radii[min(len(radii) - 1, int(np.ceil(0.90 * (len(radii) + 1))) - 1)]
    )
    preds = {}
    for name, m in models().items():
        tr, p = fit(train, test, cols, name, m)
        preds[name] = p
        stats[name].update(train=errors(train.pm25, tr), test=errors(test.pm25, p))
        if name == chosen:
            artifact = dict(
                pack(m, cols, keys),
                radius=radius,
                name=chosen,
                domain={
                    k: [float(train[k].min()), float(train[k].max())] for k in keys
                },
            )
    if route == "grid":
        stats["CAMS"]["test"] = errors(test.pm25, test.grid_pm2_5)
    p = preds[chosen]
    for row, y in zip(test.to_dict("records"), p):
        assert (
            abs(score(artifact, vector(artifact, row["site"], row["date"], row)) - y)
            < 1e-8
        )
    test["pred"] = p
    test["lo"] = np.maximum(0, p - radius * (p + 15))
    test["hi"] = p + radius * (p + 15)
    test["hit"] = test.pm25.between(test.lo, test.hi)

    def strata(a):
        return (
            dict(
                errors(a.pm25, a.pred),
                coverage=float(a.hit.mean()),
                width=float((a.hi - a.lo).mean()),
            )
            if len(a)
            else {"n": 0}
        )

    transfer = {}
    for s in SITES:
        z = test[test.site == s]
        if len(z):
            _, yp = fit(train[train.site != s], z, cols, chosen, models()[chosen])
            transfer[s] = errors(z.pm25, yp)
    results = dict(
        chosen=chosen,
        stats=stats,
        interval=strata(test),
        bySite={k: strata(v) for k, v in test.groupby("site")},
        transfer=transfer,
        high=strata(test[test.pm25 > 60]),
        gainOverRF=paired(test, preds["Original RF"], p),
    )
    if route == "grid":
        results["gainOverCams"] = paired(test, test.grid_pm2_5, p)
    print(route, chosen, len(train), strata(test), flush=True)
    return artifact, results, test


def outage_analysis(d, tests):
    test = d[d.date >= CUTOFF].copy()
    # Precedence is fixed, no label or later-day information controls routing.
    test["route"] = "none"
    for route in ["gas", "particle", "full"]:
        test.loc[test[ROUTES[route]].notna().all(axis=1), "route"] = route
    lost = test.pm25.isna()
    freq = test[lost].route.value_counts().to_dict()
    for r, z in tests.items():
        test[r] = z.pred
        test[r + "_hit"] = z.hit
    matrix = d.pivot(index="date", columns="site", values="pm25")
    peers = {s: matrix.drop(columns=s).median(axis=1) for s in SITES}
    test["peer"] = [peers[s][day] for s, day in zip(test.site, test.date)]
    test["adaptive"] = np.select(
        [test.route == r for r in ROUTES], [test[r] for r in ROUTES], default=test.grid
    )
    z = test[test.pm25.notna()].copy()
    common = z.dropna(subset=["full", "peer"])
    compare = {
        name: errors(common.pm25, common[name])
        for name in [
            "full",
            "particle",
            "gas",
            "grid",
            "grid_pm2_5",
            "peer",
            "adaptive",
        ]
    }
    # Whole loss blocks start together in the test calendar. The single-site
    # experiment permits other sites to report, never the masked site's PM2.5.
    outages = {}
    for length in [1, 3, 7]:
        pairs = []
        days = ALL_DATES[ALL_DATES >= CUTOFF]
        for s, g in z.groupby("site"):
            for i in range(0, len(days) - length + 1, length):
                window = days[i : i + length]
                part = g[g.date.isin(window)]
                before = matrix[s].loc[matrix.index < window[0]].dropna()
                if len(part) == length and len(before):
                    pairs.append(part.assign(persistence=before.iloc[-1]))
        blocks = pd.concat(pairs)
        overlap = blocks.dropna(subset=["peer"])
        outages[str(length)] = {
            k: errors(overlap.pm25, overlap[k])
            for k in ["adaptive", "persistence", "peer", "grid", "grid_pm2_5"]
        }
    # Replay observed development missing-input combinations, independent
    # of test targets, on the same complete hidden records.
    missing = d[(d.date < CUTOFF) & d.pm25.isna()]
    counts = missing[FIELDS].notna().value_counts()
    rng = np.random.default_rng(42)

    def methods(mask):
        a, b, c, e = mask
        return (
            "full"
            if all(mask)
            else "particle" if a else "gas" if b and c and e else "grid"
        )

    pool = [methods(mask) for mask, count in counts.items() for _ in range(count)]
    chosen = rng.choice(pool, len(common))
    replay = np.array([common[k].iloc[i] for i, k in enumerate(chosen)])
    rates = {k: int((chosen == k).sum()) for k in ROUTES}
    return dict(
        gaps=int(lost.sum()),
        patterns=freq,
        observed=int((~lost).sum()),
        matched=compare,
        blocks=outages,
        replay=errors(common.pm25, replay),
        replayRoutes=rates,
        replayHitRate=float(
            np.mean([common[k + "_hit"].iloc[i] for i, k in enumerate(chosen)])
        ),
        replayMeanWidth=float(
            np.mean(
                [
                    tests[k].hi.loc[idx] - tests[k].lo.loc[idx]
                    for k, idx in zip(chosen, common.index)
                ]
            )
        ),
        adaptive=errors(z.pm25, z.adaptive),
        peersAvailable=int((lost & test.peer.notna()).sum()),
    )


def main():
    d = get_data()
    study = {
        "schema": 1,
        "units": {
            k: (
                "°C"
                if k == "temperature"
                else "%" if k == "relativehumidity" else "µg/m³"
            )
            for k in FIELDS + GRID
        },
        "stations": SITES,
        "cutoff": CUTOFF,
        "end": ALL_DATES[-1],
        "keys": FIELDS,
        "gridKeys": GRID,
        "limits": LIMITS,
        "models": {},
        "results": {},
        "folds": [[a[0], a[-1], b[0], b[-1]] for a, b in FOLDS],
        "sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
        "days": len(d),
        "labels": int(d.pm25.count()),
        "files": int(d.file.sum()),
    }
    tests = {}
    for route, keys in ROUTES.items():
        study["models"][route], study["results"][route], tests[route] = benchmark(
            d, keys, route
        )
    study["outages"] = outage_analysis(d, tests)
    samples = []
    eligible = tests["full"].sort_values("date")
    for lo, hi in [(30, 60), (0, 30), (60, 90), (90, 200)]:
        subset = eligible[(eligible.pm25 > lo) & (eligible.pm25 <= hi)]
        if len(subset):
            row = subset.iloc[len(subset) // 2]
            samples.append({k: row[k] for k in ["site", "date", *FIELDS, "pm25"]})
    study["samples"] = samples
    (PUBLIC / "study.json").write_text(
        json.dumps(study, allow_nan=False, separators=(",", ":")), encoding="utf8"
    )
    (ROOT / "research/results.json").write_text(
        json.dumps(
            {k: v for k, v in study.items() if k != "models"}, allow_nan=False, indent=2
        )
        + "\n",
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
