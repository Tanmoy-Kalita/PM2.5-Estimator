"""Forward, geographically blocked model selection. Run before opening audit.csv."""

import json, hashlib
import pandas as pd
import numpy as np
from catboost import CatBoostClassifier, CatBoostRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from extreme_data import CUT, D, NEW, W, FULL
from weather_train import export, aggregate, metrics, SETTINGS
from land import enrich, FIELDS, BUNDLE
from download import ROOT
from scipy.special import expit

ALL = FULL + FIELDS
BASE = "Phase 3 recipe"
RECIPES = {
    BASE: (FULL, 25, 1),
    "Expanded": (FULL, 45, 1),
    "Land": (ALL, 45, 1),
    "Weighted": (ALL, 45, 1.35),
    "Robust": (ALL, 25, 1),
}
WINDOWS = [
    ("2025-11-01", "2025-12-15"),
    ("2025-12-16", "2026-01-31"),
    ("2026-10-01", "2026-10-31"),
    ("2026-11-01", "2026-11-21"),
    ("2026-11-22", "2026-12-14"),
]


def regression(name, train):
    features, delta, wt = RECIPES[name]
    a = train[train.original] if name == BASE else train
    params = (
        SETTINGS if name == BASE else dict(SETTINGS, iterations=144, l2_leaf_reg=12)
    )
    return CatBoostRegressor(**params, loss_function=f"Huber:delta={delta}").fit(
        a[features], a.pm25, sample_weight=np.where(a.pm25 > 100, wt, 1.0)
    )


CONFIG = {
    "land": (ALL, 5),
    "regional": (FULL, 5),
    "shallow": (FULL, 3),
    "air": (FULL[:-3], 4),
}


def classifier(a, k):
    features, depth = CONFIG[k]
    return CatBoostClassifier(
        **dict(SETTINGS, iterations=128, depth=depth, l2_leaf_reg=12)
    ).fit(a[features], a.pm25 > 100)


def detect(y, p):
    observed = np.asarray(y) > 100
    hits = int((observed & p).sum())
    n = int(observed.sum())
    alarms = int(p.sum())
    return dict(
        n=n,
        hits=hits,
        falseAlarms=alarms - hits,
        recall=hits / max(n, 1),
        precision=hits / max(alarms, 1),
    )


def split(df, i):
    # Spatial blocks assigned deterministically, without labels.
    start, end = WINDOWS[i]
    groups = ((df.latitude // 2) * 7 + (df.longitude // 2) * 3).astype(int) % 5
    b = df[(groups == i) & df.date.between(start, end)]
    a = df[(groups != i) & (df.date < start) & (df.available < pd.Timestamp(start))]
    # Remove adjacent sites on opposite sides of a block boundary.
    pts = a.drop_duplicates("site")
    near = set()
    for v in b.drop_duplicates("site").itertuples():
        mask = ((pts.latitude - v.latitude) * 110) ** 2 + (
            (pts.longitude - v.longitude) * 86
        ) ** 2 < 30**2
        near.update(pts.site[mask])
    a = a[~a.site.isin(near)]
    assert set(a.city).isdisjoint(b.city) and a.available.max() < pd.Timestamp(
        b.date.min()
    )
    return a, b


def data():
    d = pd.concat(
        [
            pd.read_csv(p, float_precision="round_trip").assign(original=k)
            for p, k in [(W / "training.csv", True), (D / "more.csv", False)]
        ],
        ignore_index=True,
    )
    d = d[d.complete].copy()
    d.available = pd.to_datetime(d.available, format="mixed")
    assert not d.duplicated(["site", "stamp"]).any()
    assert d.date.max() < str(CUT) and d.available.max() < pd.Timestamp(CUT)
    assert not set(d.city) & set(NEW.values()) and not set(d.site) & set(NEW)
    return enrich(d)


def main():
    d = data()
    folds = []
    stats = {k: [] for k in RECIPES}
    preds = []
    print("train", len(d), d.city.nunique(), (d.pm25 > 100).sum(), flush=True)
    for i in range(5):
        a, b = split(d, i)
        print(i, len(a), len(b), b.city.nunique(), (b.pm25 > 100).sum(), flush=True)
        folds.append(
            dict(
                n=len(b),
                train=len(a),
                trainEnd=a.date.max(),
                lastRelease=str(a.available.max()),
                start=b.date.min(),
                end=b.date.max(),
                cities=sorted(b.city.unique()),
                training=sorted(a.city.unique()),
            )
        )
        r = b[["pm25", "city", "date"]].copy()
        for name, (cols, _, _) in RECIPES.items():
            p = np.maximum(0, regression(name, a).predict(b[cols]))
            stats[name].append(metrics(b, p))
            r[name] = p
        for key, (cols, _) in CONFIG.items():
            r[key] = classifier(a, key).predict(
                b[cols], prediction_type="RawFormulaVal"
            )
        from xgboost import XGBClassifier
        from lightgbm import LGBMClassifier

        for key, cls in [("XGB", XGBClassifier), ("LightGBM", LGBMClassifier)]:
            opts = dict(verbosity=-1) if key == "LightGBM" else {}
            m = cls(
                n_estimators=100,
                max_depth=4,
                learning_rate=0.07,
                n_jobs=3,
                random_state=42,
                **opts,
            ).fit(a[FULL], a.pm25 > 100)
            r[key] = m.predict_proba(b[FULL])[:, 1]
        preds.append(r)
    cv = {k: aggregate(v) for k, v in stats.items()}
    oof = pd.concat(preds)
    for k, v in cv.items():
        print(
            k,
            [round(v[g]["mae"][0], 2) for g in v],
            detect(oof.pm25, oof[k] > 100),
            flush=True,
        )

    def cost(k):
        return sum(
            w * cv[k][g]["mae"][0]
            for g, w in zip(["all", "high", "severe"], [0.5, 0.2, 0.3])
        )

    winner = min(
        [
            k
            for k in RECIPES
            if k != BASE
            and cv[k]["all"]["mae"][0] <= cv[BASE]["all"]["mae"][0] * 1.04
            and cv[k]["ordinary"]["mae"][0] <= cv[BASE]["ordinary"]["mae"][0] * 1.2
        ],
        key=cost,
        default="Expanded",
    )
    # Calibration uses only out-of-fold predictions. The new release cities remain untouched.
    aps = {
        k: float(average_precision_score(oof.pm25 > 100, oof[k]))
        for k in [*CONFIG, "XGB", "LightGBM"]
    }
    print("AP", aps, flush=True)
    selected = max(CONFIG, key=aps.get)
    oof["raw"] = oof[selected]
    lr = LogisticRegression().fit(oof[["raw"]], oof.pm25 > 100)
    alpha, beta = float(lr.coef_[0, 0]), float(lr.intercept_[0])
    p = expit(alpha * oof.raw + beta)

    # Limit the flag rate to 5–10% of validation hours. Prefer precision at similar recall.
    def utility(t):
        v = detect(oof.pm25, p >= t)
        return (
            v["precision"] * v["recall"] / (0.5 * v["precision"] + v["recall"] + 1e-9)
        )

    threshold = float(max(np.quantile(p, np.linspace(0.9, 0.95, 6)), key=utility))
    print("calibration", alpha, beta, threshold, detect(oof.pm25, p >= threshold))
    residual = abs(oof[winner] - oof.pm25) / (15 + oof[winner])
    radius = float(np.sort(residual)[int(np.ceil(0.9 * (len(residual) + 1))) - 1])
    features = RECIPES[winner][0]
    reg = regression(winner, d)
    clf = classifier(d, selected)
    model = export(reg, features)
    model.update(
        name=winner,
        domain={k: [float(d[k].min()), float(d[k].max())] for k in features},
        radius=radius,
    )
    flag = export(clf, CONFIG[selected][0])
    flag.update(alpha=alpha, beta=beta, threshold=threshold)
    train = metrics(d, np.maximum(reg.predict(d[features]), 0))
    frozen = dict(
        model=model, flag=flag, landHash=hashlib.sha256(BUNDLE.read_bytes()).hexdigest()
    )
    raw = json.dumps(frozen, allow_nan=False, separators=(",", ":")).encode()
    (D / "frozen.json").write_bytes(raw)
    report = dict(
        detectors=aps,
        selected=selected,
        threshold=threshold,
        folds=folds,
        stats=stats,
        summary=cv,
        train=train,
        cities=sorted(d.city.unique()),
        chosen=winner,
        hash=hashlib.sha256(raw).hexdigest(),
        classifierAP=average_precision_score(oof.pm25 > 100, oof.raw),
        extremes=int((d.pm25 > 100).sum()),
        lastRelease=str(d.available.max()),
    )
    (ROOT / "research/extreme_cv.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    reg.save_model(str(D / "reg.cbm"))
    clf.save_model(str(D / "clf.cbm"))
    print("Frozen", winner, train["all"], report["hash"], flush=True)


if __name__ == "__main__":
    main()
