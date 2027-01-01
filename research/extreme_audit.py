"""One-time release audit of frozen models. No threshold fitting on these locations."""

from extreme_train import (
    D,
    ROOT,
    NEW,
    CUT,
    enrich,
    metrics,
    detect,
    BASE,
    expit,
    np,
    pd,
    hashlib,
    json,
    CatBoostClassifier,
    CatBoostRegressor,
    BUNDLE,
)
from src.estimate import score
from peak_audit import gain
from sklearn.metrics import average_precision_score, brier_score_loss
from peak_quality import flags


def approve(before, after, alert):
    # Decide independently whether to replace the regressor and whether to add a detector.
    base = before["severe"]
    reg = (
        after["all"]["mae"] < before["all"]["mae"]
        and after["severe"]["mae"] <= 0.95 * base["mae"]
        and after["ordinary"]["mae"] <= 1.15 * before["ordinary"]["mae"]
    )
    risk = (
        alert["recall"] >= base["hits"] / base["n"] + 0.08
        and alert["precision"] >= 0.65
    )
    return dict(regression=reg, risk=risk)


def audit():
    cv = json.loads((ROOT / "research/extreme_cv.json").read_bytes())
    raw = (D / "frozen.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == cv["hash"]
    obj = json.loads(raw)
    assert hashlib.sha256(BUNDLE.read_bytes()).hexdigest() == obj["landHash"]
    reg, flag = obj["model"], obj["flag"]
    previous = json.loads((ROOT / "frontend/public/weather.json").read_bytes())["model"]
    d = enrich(pd.read_csv(D / "audit.csv", float_precision="round_trip"))
    assert (
        d.complete.all()
        and d.date.min() >= str(CUT)
        and set(d.city) == set(NEW.values())
        and set(d.city).isdisjoint(cv["cities"])
    )
    assert not d.duplicated(["site", "stamp"]).any()

    def predict(model, offset=0):
        return np.array(
            [
                score(dict(model, bias=model["bias"] + offset), v) - offset
                for v in d[model["order"]].to_numpy()
            ]
        )

    d["Regional"] = predict(previous)
    d["Station"] = predict(reg)
    prob = expit(flag["alpha"] * predict(flag, 1000) + flag["beta"])
    d["prob"] = prob
    d["alarm"] = prob >= flag["threshold"]
    for kind, model, cls in [
        ("reg", reg, CatBoostRegressor),
        ("clf", flag, CatBoostClassifier),
    ]:
        m = cls()
        m.load_model(str(D / f"{kind}.cbm"))
        pred = m.predict(d[model["order"]], prediction_type="RawFormulaVal")
        if kind == "reg":
            np.testing.assert_allclose(
                np.maximum(0, pred), d.Station, atol=1e-7, rtol=0
            )
        else:
            np.testing.assert_allclose(
                expit(flag["alpha"] * pred + flag["beta"]), prob, atol=1e-7, rtol=0
            )

    def summary(f):
        return dict(
            before=metrics(f, f.Regional.to_numpy()),
            after=metrics(f, f.Station.to_numpy()),
            detector=detect(f.pm25, f.alarm),
        )

    results = summary(d)
    decision = approve(
        **{k: results[k] for k in ["before", "after"]}, alert=results["detector"]
    )
    # Report both candidates even when rejected.
    served = reg if decision["regression"] else previous
    values = d.Station if decision["regression"] else d.Regional
    d["coverage"] = abs(values - d.pm25) <= served["radius"] * (values + 15)
    quality, bad = flags(d)
    from extreme_train import data
    from sklearn.metrics.pairwise import haversine_distances

    coords = ["latitude", "longitude"]
    pts = data().drop_duplicates("site")[coords]
    nearest = 6371 * haversine_distances(np.radians(d[coords]), np.radians(pts)).min(1)
    far = d[nearest >= 50]
    results.update(
        remote=summary(far),
        remoteCities=sorted(far.city.unique()),
        baseAP=average_precision_score(d.pm25 > 100, d.Regional),
        newAP=average_precision_score(d.pm25 > 100, d.Station),
        prevalence=float((d.pm25 > 100).mean()),
    )
    results.update(
        approved=decision,
        hash=cv["hash"],
        begin=d.date.min(),
        end=d.date.max(),
        coverage=float(d.coverage.mean()),
        peakCoverage=float(d[d.pm25 > 60].coverage.mean()),
        gain=gain(d),
        highGain=gain(d[d.pm25 > 60]),
        extremeGain=gain(d[d.pm25 > 100]),
        quality=quality,
        filtered=summary(d.drop(index=bad)),
        cities={c: summary(g) for c, g in d.groupby("city")},
        ap=average_precision_score(d.pm25 > 100, prob),
        brier=brier_score_loss(d.pm25 > 100, prob),
    )
    d.to_csv(D / "scored.csv", index=False)
    (ROOT / "research/extreme_results.json").write_text(
        json.dumps(results, allow_nan=False, indent=2) + "\n"
    )
    for key in [
        "before",
        "after",
        "detector",
        "approved",
        "gain",
        "extremeGain",
        "quality",
        "coverage",
        "peakCoverage",
    ]:
        print(key, results[key])
    # Always publish the study, and only export approved models.
    stats = {}
    for k in (BASE, cv["chosen"]):
        summary_cv = cv["summary"][k]
        test = results["before" if k == BASE else "after"]
        stats[k] = {
            **summary_cv["all"],
            "peak": summary_cv["high"]["mae"],
            "test": test["all"],
        }
    r = dict(
        stats=stats,
        chosen=cv["chosen"] if decision["regression"] else BASE,
        train=cv["train"]["all"],
        cities=cv["cities"],
        folds=cv["folds"],
        byCity={
            k: dict(
                **v["after" if decision["regression"] else "before"]["all"],
                previous=v["before"]["all"]["mae"],
            )
            for k, v in results["cities"].items()
        },
        fallback=0,
        start=results["begin"],
        end=results["end"],
        previous=results["before"],
        **{k: results[k] for k in ["approved", "detector", "coverage", "peakCoverage"]},
    )
    r["candidate"] = results["after"]
    r.update(
        **{
            k: results["after" if decision["regression"] else "before"][k]
            for k in ["high", "severe"]
        }
    )
    package = dict(
        schema=1,
        results=r,
        landHash=obj["landHash"],
        model=reg if decision["regression"] else None,
        flag=flag if decision["risk"] else None,
    )
    (ROOT / "frontend/public/extreme.json").write_text(
        json.dumps(package, allow_nan=False, separators=(",", ":"))
    )


if __name__ == "__main__":
    audit()
