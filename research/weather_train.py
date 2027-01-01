"""Train station-free models with five forward city splits. Freeze before scoring new cities."""

import hashlib, json
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRegressor
from weather_data import source, W
from weather_features import FULL, MET, TEMPORAL, join, INPUTS
from peak_train import describe, split
from release import fit as refit
from download import ROOT

RECIPES = {
    "Weather": (INPUTS + MET, "Huber:delta=25", 1),
    "Weather and trends": (INPUTS + MET + TEMPORAL, "Huber:delta=25", 1),
    "Geography": (FULL, "Huber:delta=25", 1),
    "Peak": (FULL, "Huber:delta=25", 1.35),
    "Squared": (FULL, "RMSE", 1),
    "Regimes": (FULL, "gate", 1),
}
SETTINGS = dict(
    iterations=96,
    depth=5,
    learning_rate=0.085,
    l2_leaf_reg=8,
    random_seed=42,
    thread_count=3,
    verbose=False,
    allow_writing_files=False,
)


def fit(name, a):
    features, loss, weight = RECIPES[name]
    x, y = a[features], a.pm25

    def model(loss):
        return CatBoostRegressor(**SETTINGS, loss_function=loss)

    if loss == "gate":
        high = y > 60
        return [
            CatBoostClassifier(**SETTINGS).fit(x, high),
            model("RMSE").fit(x[~high], y[~high]),
            model("Huber:delta=30").fit(x[high], y[high]),
        ]
    return [model(loss).fit(x, y, sample_weight=np.where(y > 60, weight, 1.0))]


def infer(name, models, d):
    x = d[RECIPES[name][0]]
    if len(models) == 1:
        return np.maximum(0, models[0].predict(x))
    p = models[0].predict_proba(x)[:, 1]
    return np.maximum(0, (1 - p) * models[1].predict(x) + p * models[2].predict(x))


def metrics(d, p):
    y = d.pm25.to_numpy()
    result = describe(d, p)
    for k, t in [("high", 60), ("severe", 100)]:
        result[k].update(
            hits=int(((p > t) & (y > t)).sum()),
            falseAlarms=int(((p > t) & (y <= t)).sum()),
        )
    return result


def aggregate(folds):
    return {
        g: {
            k: [float(np.mean(v)), float(np.std(v, ddof=1))]
            for k in ["mae", "rmse", "bias"]
            for v in [[r[g][k] for r in folds if r[g]["n"]]]
        }
        for g in folds[0]
    }


def export(m, features):
    path = W / "tree.json"
    m.save_model(str(path), format="json")
    obj = json.loads(path.read_bytes())
    scale, bias = obj["scale_and_bias"]

    def encode(tree):
        splits = tree["splits"] or []

        def branch(i, mask):
            if i == len(splits):
                return scale * tree["leaf_values"][mask]
            s = splits[i]
            assert s["split_type"] == "FloatFeature"
            return [
                s["float_feature_index"],
                float(np.float32(s["border"])),
                branch(i + 1, mask),
                branch(i + 1, mask + (1 << i)),
            ]

        return branch(0, 0)

    return dict(
        type="catboost",
        bias=bias[0],
        order=features,
        required=features,
        trees=[encode(t) for t in obj["oblivious_trees"]],
    )


def build(d):
    folds = []
    residuals = {n: [] for n in RECIPES}
    stats = {n: [] for n in ["Phase 2", *RECIPES]}
    for i in range(5):
        a, b = split(d, i)
        _, baseline = refit(a, b)
        stats["Phase 2"].append(metrics(b, baseline))
        eligible = b.complete.to_numpy()
        x = a[a.complete]
        y = b[eligible]
        for name in RECIPES:
            p = baseline.copy()
            p[eligible] = infer(name, fit(name, x), y)
            stats[name].append(metrics(b, p))
            residuals[name].extend(abs(y.pm25 - p[eligible]) / (15 + p[eligible]))
        folds.append(
            dict(
                train=len(x),
                lastRelease=str(a.available.max()),
                trainEnd=str(a.date.max()),
                start=str(b.date.min()),
                end=str(b.date.max()),
                cities=sorted(b.city.unique()),
                n=len(b),
                usable=len(y),
            )
        )
        print("fold", i + 1, flush=True)
    summary = {n: aggregate(v) for n, v in stats.items()}
    for n, v in summary.items():
        print(n, *[round(v[g]["mae"][0], 2) for g in v], round(v["all"]["rmse"][0], 2))

    def cost(n):
        s = summary[n]
        if any(
            s[g]["mae"][0] > summary["Phase 2"][g]["mae"][0] * tol
            for g, tol in [("all", 1.01), ("ordinary", 1.08)]
        ):
            return np.inf
        return (
            0.45 * s["all"]["mae"][0]
            + 0.4 * s["high"]["mae"][0]
            + 0.15 * s["severe"]["mae"][0]
        )

    name = min(summary, key=cost)
    print("Winner", name, flush=True)
    if name == "Phase 2":
        raise RuntimeError("No eligible challenger")
    x = d[d.complete]
    fitted = fit(name, x)
    features = RECIPES[name][0]
    models = [export(m, features) for m in fitted]
    rs = sorted(residuals[name])
    radius = rs[int(np.ceil(0.90 * (len(rs) + 1))) - 1]
    metrics_train = metrics(x, infer(name, fitted, x))
    for m in models:
        m.update(
            radius=radius,
            name=name,
            domain={k: [float(x[k].min()), float(x[k].max())] for k in features},
        )
    bundle = dict(models=models, recipe=name, radius=radius)
    buf = json.dumps(bundle, allow_nan=False, separators=(",", ":")).encode()
    (W / "frozen.json").write_bytes(buf)
    report = dict(
        stats=stats,
        summary=summary,
        folds=folds,
        recipe=name,
        train=metrics_train,
        cities=sorted(x.city.unique()),
        features=features,
        hash=hashlib.sha256(buf).hexdigest(),
        importance=dict(zip(features, fitted[0].get_feature_importance().tolist())),
    )
    (ROOT / "research/weather_cv.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    np.save(W / "expected.npy", infer(name, fitted, x))
    print("Frozen", report["hash"], len(buf), flush=True)


if __name__ == "__main__":
    d = join(source().query("held==0"), train=True)
    assert len(d) == 46889 and d.city.nunique() == 28
    d.to_csv(W / "training.csv", index=False, lineterminator="\n")
    build(d)
