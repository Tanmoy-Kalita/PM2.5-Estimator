"""Freeze regional model selection before inspecting later cities."""

import hashlib, json
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor
from catboost import CatBoostRegressor
from expand import ADDED, EXTRA, TEST
from live_train import INPUTS, VARS, ROOT, OUT, CUTOFF
from peak_train import split, regressor, describe
from peak_data import index


def prepare(df):
    d = df.copy()
    stamps = pd.to_datetime(d.stamp)
    d["date"] = stamps.dt.date
    for key, angle in [
        ("hour", stamps.dt.hour * np.pi / 12),
        ("month", (stamps.dt.month - 1) * np.pi / 6),
    ]:
        d[key + "Sin"] = np.sin(angle).round(8)
        d[key + "Cos"] = np.cos(angle).round(8)
    assert not d.duplicated(["site", "stamp"]).any()
    assert np.isfinite(d[INPUTS]).all().all()
    return d


def models():
    common = dict(n_estimators=96, random_state=42, n_jobs=3)
    return {
        "Original": regressor(),
        "Expanded": regressor(),
        "Peak weighted": regressor(),
        "Extra Trees": ExtraTreesRegressor(**common, max_depth=9, min_samples_leaf=40),
        "XGBoost": XGBRegressor(
            **common,
            max_depth=4,
            learning_rate=0.055,
            min_child_weight=50,
            reg_lambda=10
        ),
        "LightGBM": LGBMRegressor(
            **common,
            num_leaves=12,
            min_child_samples=60,
            learning_rate=0.055,
            verbosity=-1
        ),
        "CatBoost": CatBoostRegressor(
            iterations=96,
            depth=5,
            learning_rate=0.075,
            l2_leaf_reg=8,
            verbose=False,
            thread_count=3,
            random_seed=42,
            allow_writing_files=False,
        ),
    }


def train(name, m, d):
    a = d[~d.site.isin(EXTRA)] if name == "Original" else d
    kwargs = (
        {"sample_weight": np.where(a.pm25 > 60, 1.55, 1.0)}
        if name == "Peak weighted"
        else {}
    )
    m.fit(a[INPUTS], a.pm25, **kwargs)
    return a


def predict(m, d):
    return np.maximum(0, m.predict(d[INPUTS]))


def run():
    base, added = pd.read_csv(OUT), pd.read_csv(ADDED)
    assert set(EXTRA) <= set(added.site)
    d = prepare(
        pd.concat([base.query("held==0"), added.query("held==0")], ignore_index=True)
    )
    assert d.date.max() < CUTOFF and not set(d.site) & set(TEST)
    lookup = {
        (s, y): index(s, y)
        for s, y in set(zip(d.site, pd.to_datetime(d.stamp).dt.year))
    }
    d["available"] = [lookup[s, t.year][t][1] for s, t in zip(d.site, d.date)]
    d = d[d.available < pd.Timestamp(CUTOFF)]
    stats = {n: [] for n in models()}
    folds = []
    for i in range(5):
        a, b = split(d, i)
        folds.append(
            dict(
                start=str(b.date.min()),
                end=str(b.date.max()),
                lastRelease=str(a.available.max()),
                cities=sorted(b.city.unique()),
                train=len(a),
            )
        )
        for n, m in models().items():
            train(n, m, a)
            stats[n].append(describe(b, predict(m, b)))
        print("fold", i + 1, flush=True)
    summary = {
        n: {
            g: {
                k: [float(np.mean(v)), float(np.std(v, ddof=1))]
                for k in ["mae", "rmse", "bias"]
                for v in [[r[g][k] for r in rows if r[g]["n"]]]
            }
            for g in rows[0]
        }
        for n, rows in stats.items()
    }
    for n, r in summary.items():
        print(n, *[round(r[g]["mae"][0], 3) for g in r], round(r["all"]["rmse"][0], 3))

    def cost(n):
        r, old = summary[n], summary["Original"]
        if any(
            r[g]["mae"][0] > old[g]["mae"][0] * tol
            for g, tol in [("ordinary", 1.05), ("all", 1.0), ("high", 1.0)]
        ):
            return np.inf
        return 0.65 * r["all"]["mae"][0] + 0.35 * r["high"]["mae"][0]

    winner = min(stats, key=cost)
    print("frozen choice", winner, flush=True)
    report = dict(
        folds=folds,
        summary=summary,
        stats=stats,
        winner=winner,
        cities=sorted(d.city.unique()),
        hashes={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (OUT, ADDED)
        },
    )
    path = ROOT / "research/phase2.json"
    path.write_text(json.dumps(report, allow_nan=False, indent=2))
    test = prepare(added.query("held==1"))
    assert test.date.min() >= CUTOFF and set(test.city).isdisjoint(d.city)
    assert set(test.site) <= set(TEST)
    report["audit"] = {}
    for n, m in models().items():
        a = train(n, m, d)
        pred = predict(m, test)
        report["audit"][n] = dict(
            train=describe(a, predict(m, a)), test=describe(test, pred)
        )
        print(n, "test", *[round(r["mae"], 2) for r in describe(test, pred).values()])
    report["testCities"] = sorted(test.city.unique())
    path.write_text(json.dumps(report, allow_nan=False, indent=2))


if __name__ == "__main__":
    run()
