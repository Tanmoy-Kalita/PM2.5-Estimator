"""Single-station transfer to new cities. Keep each held site out of all fitting."""

import csv, gzip, hashlib, json
import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit
from india_data import CITIES, DEVELOPMENT, HOLDOUT, CUTOFF, DATA, CACHE, ROOT
from train import models, pack, errors
from src.estimate import score, vector

KEYS = ["pm10", "sine", "cosine"]
METHODS = ["Median", "Ratio", "Ridge", "Boosting"]


def filter_training(a):
    # Large cross-channel inconsistencies in the development station data.
    # Apply only inside each training window. Never censor evaluation errors.
    return a[a.pm25 <= 1.5 * a.pm10 + 10]


def fit(a, b):
    assert a.date.max() < b.date.min()
    assert set(a.city).isdisjoint(b.city)
    ratio = (a.loc[a.pm10 > 0, "pm25"] / a.loc[a.pm10 > 0, "pm10"]).median()
    predict = {
        "Median": np.full(len(b), a.pm25.median()),
        "Ratio": ratio * b.pm10.to_numpy(),
    }
    fitted = {}
    for name in ["Ridge", "Boosting"]:
        model = models()[name].fit(a[KEYS], a.pm25)
        fitted[name] = model
        predict[name] = np.maximum(0, model.predict(b[KEYS]))
    return predict, fitted


def locations(sites=CITIES):
    lookup = {}
    for site, city in sites.items():
        for path in sorted(CACHE.glob(f"location-{site}-*.csv.gz"), reverse=True):
            with gzip.open(path, "rt", encoding="utf8") as f:
                row = next(csv.DictReader(f), None)
            if row and row["lat"] and row["lon"]:
                lookup[site] = dict(
                    city=city,
                    name=row["location"].split(",")[0],
                    lat=float(row["lat"]),
                    lon=float(row["lon"]),
                )
                break
    return lookup


def main():
    df = pd.read_csv(DATA)
    assert not df.duplicated(["site", "date"]).any()
    a, b = df[df.held == 0].copy(), df[df.held == 1].copy()
    assert a.date.max() < str(CUTOFF) <= b.date.min()
    assert set(a.site) <= set(DEVELOPMENT) and set(b.site) <= set(HOLDOUT)
    for data in (a, b):
        phase = (pd.to_datetime(data.date).dt.month - 1) * np.pi / 6
        data["sine"], data["cosine"] = np.sin(phase), np.cos(phase)
    stats = {k: dict(folds=[]) for k in METHODS}
    residuals = {k: [] for k in METHODS}
    days = np.array(sorted(a.date.unique()))
    folds = []
    for i, (tr, va) in enumerate(TimeSeriesSplit(n_splits=5, test_size=18).split(days)):
        sites = list(DEVELOPMENT)[i::5]
        x = a[a.date.isin(days[tr]) & ~a.site.isin(sites)]
        z = a[a.date.isin(days[va]) & a.site.isin(sites)]
        forecasts, _ = fit(filter_training(x), z)
        folds.append(
            dict(
                trainEnd=x.date.max(),
                start=z.date.min(),
                end=z.date.max(),
                cities=sorted(z.city.unique()),
                n=len(z),
            )
        )
        for name, p in forecasts.items():
            stats[name]["folds"].append(errors(z.pm25, p))
            residuals[name].extend(abs(z.pm25 - p) / (p + 15))
    for record in stats.values():
        for metric in ["mae", "rmse"]:
            values = [f[metric] for f in record["folds"]]
            record[metric] = [float(np.mean(values)), float(np.std(values, ddof=1))]
    chosen = min(["Ridge", "Boosting"], key=lambda n: stats[n]["mae"][0])
    rs = sorted(residuals[chosen])
    radius = rs[int(np.ceil(0.9 * (len(rs) + 1))) - 1]
    all_train_size = len(a)
    a = filter_training(a)
    predictions, fitted = fit(a, b)
    for name, p in predictions.items():
        stats[name]["test"] = errors(b.pm25, p)
    model = fitted[chosen]
    artifact = pack(model, KEYS, ["pm10"])
    artifact.update(
        sites=[],
        name=chosen,
        radius=radius,
        domain={"pm10": [float(a.pm10.min()), float(a.pm10.max())]},
    )
    b["pred"] = predictions[chosen]
    for r in b.to_dict("records"):
        assert (
            abs(score(artifact, vector(artifact, "", r["date"], r)) - r["pred"]) < 1e-8
        )
    covered = (abs(b.pm25 - b.pred) <= radius * (b.pred + 15)).mean()
    result = dict(
        chosen=chosen,
        stats=stats,
        folds=folds,
        filtered=all_train_size - len(a),
        byCity={city: errors(g.pm25, g.pred) for city, g in b.groupby("city")},
        train=errors(a.pm25, np.maximum(0, model.predict(a[KEYS]))),
        cities=sorted(a.city.unique()),
        coverage=float(covered),
        cutoff=str(CUTOFF),
        sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
        inversions=[int((x.pm25 > x.pm10).sum()) for x in (a, b)],
    )
    print(
        json.dumps(
            {
                **result,
                "stats": {
                    k: {m: v for m, v in x.items() if m != "folds"}
                    for k, x in stats.items()
                },
            },
            ensure_ascii=False,
        )
    )
    out = {"model": artifact, "results": result, "stations": locations()}
    (ROOT / "frontend/public/india.json").write_text(
        json.dumps(out, separators=(",", ":"), allow_nan=False), encoding="utf8"
    )
    (ROOT / "research/india_results.json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
