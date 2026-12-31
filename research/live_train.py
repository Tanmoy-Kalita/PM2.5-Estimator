"""Hourly India nowcast. Joint forward-time and held-city validation."""

import hashlib, json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from live_data import OUT, VARS, INPUTS, ROOT, DEVELOPMENT, CUTOFF
from src.estimate import score
from train import errors, pack


def data():
    d = pd.read_csv(OUT)
    assert not d.duplicated(["site", "stamp"]).any()
    assert not {"cams", "pm25", "site", "city", "slots"}.intersection(INPUTS)
    t = pd.to_datetime(d.stamp)
    d["date"] = t.dt.date
    for name, v in [
        ("hour", t.dt.hour * np.pi / 12),
        ("month", (t.dt.month - 1) * np.pi / 6),
    ]:
        d[name + "Sin"] = np.sin(v).round(8)
        d[name + "Cos"] = np.cos(v).round(8)
    assert d[INPUTS].notna().all().all()
    return d


def fit(a, b):
    assert a.date.max() < b.date.min() and set(a.city).isdisjoint(b.city)
    fitted = {
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=100)),
        "Boosting": GradientBoostingRegressor(
            n_estimators=96,
            max_depth=3,
            min_samples_leaf=60,
            learning_rate=0.065,
            random_state=42,
            loss="huber",
            alpha=0.85,
        ),
    }
    forecasts = {"Median": np.full(len(b), a.pm25.median()), "CAMS": b.cams.to_numpy()}
    for name, model in fitted.items():
        model.fit(a[INPUTS], a.pm25)
        forecasts[name] = np.maximum(0, model.predict(b[INPUTS]))
    return forecasts, fitted


def fold(a, i):
    start = CUTOFF - timedelta(days=75 * (5 - i))
    sites = list(DEVELOPMENT)[i::5]
    x = a[(a.date < start) & ~a.site.isin(sites)]
    z = a[
        (a.date >= start) & (a.date < start + timedelta(days=75)) & a.site.isin(sites)
    ]
    preds, _ = fit(x, z)
    print("Fold", i + 1, len(x), len(z), flush=True)
    return (
        dict(
            trainEnd=str(x.date.max()),
            start=str(z.date.min()),
            end=str(z.date.max()),
            cities=sorted(z.city.unique()),
            n=len(z),
        ),
        z.pm25.to_numpy(),
        preds,
    )


def main():
    d = data()
    a, b = d[d.held == 0], d[d.held == 1].copy()
    assert a.date.max() < CUTOFF <= b.date.min()
    print(a.groupby("city").size(), len(a), len(b), flush=True)
    stats = {k: dict(folds=[]) for k in ("Median", "CAMS", "Ridge", "Boosting")}
    residuals = {k: [] for k in stats}
    folds = []
    with ThreadPoolExecutor(2) as pool:
        for meta, truth, preds in pool.map(lambda i: fold(a, i), range(5)):
            folds.append(meta)
            for name, p in preds.items():
                stats[name]["folds"].append(errors(truth, p))
                residuals[name].extend(abs(truth - p) / (15 + p))
    for name, r in stats.items():
        for metric in ["mae", "rmse"]:
            values = [f[metric] for f in r["folds"]]
            r[metric] = [float(np.mean(values)), float(np.std(values, ddof=1))]
    chosen = min(["Ridge", "Boosting"], key=lambda name: stats[name]["mae"][0])
    rs = sorted(residuals[chosen])
    radius = rs[int(np.ceil(0.9 * (len(rs) + 1))) - 1]
    preds, fitted = fit(a, b)
    for name, p in preds.items():
        stats[name]["test"] = errors(b.pm25, p)
        print(
            name,
            stats[name]["mae"],
            stats[name]["rmse"],
            stats[name]["test"],
            flush=True,
        )
    model = fitted[chosen]
    artifact = pack(model, INPUTS, VARS)
    artifact.update(
        sites=[],
        name=chosen,
        radius=radius,
        domain={k: [float(a[k].min()), float(a[k].max())] for k in VARS},
    )
    b["pred"] = preds[chosen]
    for row, y in zip(b[INPUTS].to_numpy(), b.pred, strict=True):
        assert abs(score(artifact, row) - y) < 1e-8
    b["covered"] = (b.pm25 - b.pred).abs() <= radius * (15 + b.pred)
    high = b[b.pm25 > 60]
    byCity = {
        city: dict(
            **errors(g.pm25, g.pred),
            cams=errors(g.pm25, g.cams),
            coverage=float(g.covered.mean())
        )
        for city, g in b.groupby("city")
    }
    result = dict(
        chosen=chosen,
        stats=stats,
        folds=folds,
        byCity=byCity,
        train=errors(a.pm25, np.maximum(0, model.predict(a[INPUTS]))),
        cities=sorted(a.city.unique()),
        coverage=float(b.covered.mean()),
        high=errors(high.pm25, high.pred),
        cutoff=str(CUTOFF),
        sha256=hashlib.sha256(OUT.read_bytes()).hexdigest(),
    )
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in ["folds", "stats", "byCity"]}
        )
    )
    (ROOT / "frontend/public/hourly.json").write_text(
        json.dumps(
            dict(schema=1, model=artifact, results=result),
            allow_nan=False,
            separators=(",", ":"),
        ),
        encoding="utf8",
    )
    (ROOT / "research/hourly_results.json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
