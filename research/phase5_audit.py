"""Single forward release check. Never fit a model or estimate a cutoff here."""

from pathlib import Path
import hashlib, json, shutil
import numpy as np, pandas as pd
from catboost import CatBoostClassifier, CatBoostRegressor
from sklearn.metrics.pairwise import haversine_distances
from phase5_train import PUBLIC, PREVIOUS, metrics, detect, ROOT, V
from phase5_features import enrich
from phase5_data import START, SITES
from phase5_gate import approve
from peak_quality import flags
from peak_audit import gain
from src.estimate import score


def counts(d, y):
    v = detect(d.pm25, y)
    return dict(**v, falsePositiveRate=v["falseAlarms"] / max(1, len(d) - v["n"]))


def compare(d):
    out = {}
    for name, field in [("before", "Regional"), ("after", "Station")]:
        v = metrics(d, d[field].to_numpy())
        v["severe"].update(counts(d, d[field] > 100))
        out[name] = v
    out["flag"] = counts(d, d.alarm)
    return out


def run():
    cv = json.loads((ROOT / "research/phase5_cv.json").read_bytes())
    raw = (V / "frozen5.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == cv["frozen"]
    obj = json.loads(raw)
    assert (
        hashlib.sha256((V / "context.gz").read_bytes()).hexdigest()
        == obj["contextHash"]
    )
    assert cv["latest"] < str(START)
    old = json.loads((PUBLIC / "extreme.json").read_bytes())["model"]
    d = enrich(
        pd.read_csv(V / "audit.csv", float_precision="round_trip").assign(
            origin="audit"
        )
    )
    assert set(d.city).isdisjoint(cv["cities"]) and set(d.site) <= set(SITES)
    assert d.date.min() >= str(START) and not d.duplicated(["site", "stamp"]).any()
    assert d.complete.all()

    def predict(m, f, scale=0):
        shifted = dict(m, bias=m["bias"] + scale)
        return np.array([score(shifted, x) - scale for x in f[m["order"]].to_numpy()])

    d["Regional"] = predict(old, d)
    d["Station"] = d.Regional.copy()
    d["alarm"] = d.Regional > 100
    valid = d[d.usable]
    for key, kind, cls in [
        ("model", "reg", CatBoostRegressor),
        ("flag", "clf", CatBoostClassifier),
    ]:
        m = obj[key]
        estimator = cls()
        estimator.load_model(str(V / f"{kind}.cbm"))
        values = estimator.predict(valid[m["order"]], prediction_type="RawFormulaVal")
        y = predict(m, valid, 1000 if key == "flag" else 0)
        np.testing.assert_allclose(
            y, values if key == "flag" else np.maximum(0, values), atol=1e-7, rtol=0
        )
        if key == "model":
            d.loc[d.usable, "Station"] = y
        else:
            d.loc[d.usable, "alarm"] = y > m["cut"]
    report = compare(d)
    decision = approve(**report)
    pts = pd.read_pickle(V / "dev.pkl").drop_duplicates("site")
    coords = ["latitude", "longitude"]
    dist = 6371 * haversine_distances(
        np.radians(d[coords]), np.radians(pts[coords])
    ).min(axis=1)
    q, bad = flags(d)
    d["served"] = d.Station if decision["regression"] else d.Regional
    d["coverage"] = abs(d.served - d.pm25) <= (d.served + 15) * np.where(
        d.usable & decision["regression"], obj["model"]["radius"], old["radius"]
    )
    d.to_csv(V / "scored.csv", index=False)
    report.update(
        hash=cv["frozen"],
        approved=decision,
        quality=q,
        filtered=compare(d.drop(index=bad)),
        remote=compare(d[dist >= 50]),
        remoteCities=sorted(d.city[dist >= 50].unique()),
        cities={c: compare(g) for c, g in d.groupby("city")},
        gain=gain(d),
        extremeGain=gain(d[d.pm25 > 100]),
        fallback=int((~d.usable).sum()),
        coverage=float(d.coverage.mean()),
        peakCoverage=float(d.coverage[d.pm25 > 60].mean()),
        start=d.date.min(),
        end=d.date.max(),
    )
    (ROOT / "research/phase5_results.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(
        {
            k: report[k]
            for k in [
                "before",
                "after",
                "flag",
                "approved",
                "gain",
                "extremeGain",
                "fallback",
            ]
        }
    )
    package = dict(
        schema=1,
        model=obj["model"] if decision["regression"] else None,
        flag=obj["flag"] if decision["detector"] else None,
        contextHash=obj["contextHash"],
        results={
            k: report[k]
            for k in [
                "approved",
                "before",
                "after",
                "flag",
                "coverage",
                "peakCoverage",
                "fallback",
                "start",
                "end",
                "remote",
            ]
        },
        cities=d.city.nunique(),
        train=cv["training"]["all"]["n"],
        trainCities=len(cv["cities"]),
        summary={k: cv["summary"][k] for k in [PREVIOUS, cv["chosen"]]},
        chosen=cv["chosen"],
    )
    (PUBLIC / "phase5.json").write_text(
        json.dumps(package, allow_nan=False, separators=(",", ":"))
    )
    shutil.copyfile(V / "context.gz", PUBLIC / "context.bin.gz")


if __name__ == "__main__":
    run()
