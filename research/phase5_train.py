"""Only development data. Freeze model and operating point before release scoring."""

import json, hashlib, shutil
import numpy as np
import pandas as pd
from catboost import CatBoostRegressor, CatBoostClassifier
from sklearn.metrics import average_precision_score
from sklearn.linear_model import LogisticRegression
from scipy.special import expit
from phase5_features import V, HIST, MET, PLANT, FULL
from phase5_data import START, SITES
from extreme_train import split, regression, detect, SETTINGS
from weather_train import aggregate, metrics, export
from download import ROOT

PUBLIC = ROOT / "frontend/public"
PREVIOUS = "Phase 4"
CONFIG = {
    "Weather history": FULL + MET,
    "Historical grid": FULL + MET + HIST,
    "Power and grid": FULL + MET + HIST + PLANT,
    "Quality weighted": FULL + MET + HIST,
}
# Include one geography-light candidate. Keep the same production tree evaluator.
DETECTORS = {
    "Regional": (FULL + MET, 4),
    "Historical": (FULL + MET + HIST, 4),
    "Transport": (FULL[:-3] + MET + HIST + PLANT, 4),
}


def fit(a, name):
    weights = np.where(a.suspect, 0.35, 1.0) if name == "Quality weighted" else None
    return CatBoostRegressor(
        **dict(SETTINGS, iterations=140, l2_leaf_reg=15), loss_function="Huber:delta=40"
    ).fit(a[CONFIG[name]], a.pm25, sample_weight=weights)


def detector(a, name):
    cols, depth = DETECTORS[name]
    return CatBoostClassifier(
        **dict(SETTINGS, iterations=120, depth=depth, l2_leaf_reg=16)
    ).fit(a[cols], a.pm25 > 100)


def threshold(values, y, cap):
    # Threshold is strict. Ties never spend extra alarms.
    negatives = np.sort(np.asarray(values)[np.asarray(y) <= 100])[::-1]
    return float(negatives[min(cap, len(negatives) - 1)])


def select(oof):
    y = oof.pm25
    base = detect(y, oof[PREVIOUS] > 100)
    cap = int(min(0.1226 * (y <= 100).sum(), base["falseAlarms"]))
    out = {}
    for name in DETECTORS:
        raw = oof[name].to_numpy()
        cut = threshold(raw, y, cap)
        out[name] = dict(
            cut=cut,
            ap=float(average_precision_score(y > 100, raw)),
            **detect(y, raw > cut)
        )
    winner = max(out, key=lambda k: (out[k]["hits"], out[k]["ap"]))
    return winner, out, base


def main():
    d = pd.read_pickle(V / "dev.pkl")
    assert set(d.site).isdisjoint(SITES) and set(d.city).isdisjoint(SITES.values())
    assert d.available.max() < pd.Timestamp(START)
    eligible = d[d.usable]
    print("data", len(d), len(eligible), d.city.nunique(), flush=True)
    folds = []
    records = []
    stats = {k: [] for k in [PREVIOUS, *CONFIG]}
    for i in range(5):
        a, b = split(d, i)
        b = b[b.usable]
        original = a[a.origin != "added"]
        train = a[a.usable]
        r = b[["pm25", "site", "city", "stamp"]].copy()
        folds.append(
            dict(
                n=len(b),
                training=len(train),
                start=b.date.min(),
                end=b.date.max(),
                trainEnd=train.date.max(),
                lastRelease=str(train.available.max()),
                cities=sorted(b.city.unique()),
                trainingCities=sorted(train.city.unique()),
            )
        )
        r[PREVIOUS] = np.maximum(0, regression("Expanded", original).predict(b[FULL]))
        for name, cols in CONFIG.items():
            r[name] = np.maximum(0, fit(train, name).predict(b[cols]))
        for name, (cols, _) in DETECTORS.items():
            r[name] = detector(train, name).predict(
                b[cols], prediction_type="RawFormulaVal"
            )
        for name in stats:
            stats[name].append(metrics(b, r[name].to_numpy()))
        records.append(r)
        print("fold", i, len(b), flush=True)
    oof = pd.concat(records)
    oof.to_csv(V / "oof.csv", index=False)
    cv = {k: aggregate(v) for k, v in stats.items()}

    def cost(k):
        return sum(
            cv[k][g]["mae"][0] * w
            for g, w in [("all", 0.55), ("high", 0.2), ("severe", 0.25)]
        )

    for k, v in cv.items():
        print(
            k,
            [round(v[g]["mae"][0], 2) for g in v],
            detect(oof.pm25, oof[k] > 100),
            flush=True,
        )
    name = min(CONFIG, key=cost)
    best, detectors, base = select(oof)
    print(name, best, detectors, flush=True)
    cols = CONFIG[name]
    reg = fit(eligible, name)
    clf = detector(eligible, best)
    model = export(reg, cols)
    flag = export(clf, DETECTORS[best][0])
    residual = np.abs(oof[name] - oof.pm25) / (oof[name] + 15)
    radius = float(np.sort(residual)[int(np.ceil(0.9 * (len(residual) + 1))) - 1])
    model.update(
        name=name,
        radius=radius,
        domain={k: [float(eligible[k].min()), float(eligible[k].max())] for k in cols},
    )
    flag.update(cut=detectors[best]["cut"], name=best)
    # Separate regression and detector gates. Unchanged fallback for unavailable context.
    context = (V / "context.gz").read_bytes()
    bundle = dict(
        model=model, flag=flag, contextHash=hashlib.sha256(context).hexdigest()
    )
    frozen = json.dumps(bundle, allow_nan=False, separators=(",", ":")).encode()
    (V / "frozen5.json").write_bytes(frozen)
    reg.save_model(str(V / "reg.cbm"))
    clf.save_model(str(V / "clf.cbm"))
    report = dict(
        folds=folds,
        stats=stats,
        summary=cv,
        detectors=detectors,
        operatingBase=base,
        chosen=name,
        detector=best,
        training=metrics(eligible, np.maximum(reg.predict(eligible[cols]), 0)),
        cities=sorted(eligible.city.unique()),
        latest=str(d.available.max()),
        quality=json.loads((V / "quality.json").read_bytes()),
        frozen=hashlib.sha256(frozen).hexdigest(),
    )
    (ROOT / "research/phase5_cv.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print("frozen", report["frozen"], flush=True)


if __name__ == "__main__":
    main()
