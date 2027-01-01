"""Single challenger fixed after the exploratory round. Never fit on audit cities."""

import hashlib, json
import numpy as np
import pandas as pd
from phase2 import prepare, predict
from live_train import INPUTS, VARS, ROOT, OUT, CUTOFF, pack, score
from peak_train import split, regressor, describe
from peak_data import index
from expand import ADDED
from expand import FINAL, FINAL_PATH
from peak_audit import gain


def fit(a, b):
    m = regressor().fit(
        a[INPUTS], a.pm25, sample_weight=np.where(a.pm25 > 60, 1.15, 1.0)
    )
    return m, predict(m, b)


def evaluate():
    prior = json.loads((ROOT / "research/regional_v1.json").read_bytes())
    base, extra = pd.read_csv(OUT), pd.read_csv(ADDED)
    d = prepare(
        pd.concat([base.query("held==0"), extra.query("held==0")], ignore_index=True)
    )
    lookup = {
        (s, y): index(s, y)
        for s, y in set(zip(d.site, pd.to_datetime(d.stamp).dt.year))
    }
    d["available"] = [lookup[s, t.year][t][1] for s, t in zip(d.site, d.date)]
    d = d[d.available < pd.Timestamp(CUTOFF)]
    assert d.date.max() < CUTOFF
    folds, stats, ratios = [], [], []
    for i in range(5):
        a, b = split(d, i)
        _, p = fit(a, b)
        stats.append(describe(b, p))
        ratios.extend(abs(p - b.pm25) / (15 + p))
        folds.append(
            dict(
                trainEnd=str(a.date.max()),
                start=str(b.date.min()),
                end=str(b.date.max()),
                cities=sorted(b.city.unique()),
                train=len(a),
                lastRelease=str(a.available.max()),
            )
        )
        print("fold", i + 1, stats[-1]["all"], flush=True)
    summary = {
        g: {
            k: [float(np.mean(v)), float(np.std(v, ddof=1))]
            for k in ["mae", "rmse", "bias"]
            for v in [[r[g][k] for r in stats if r[g]["n"]]]
        }
        for g in stats[0]
    }
    radius = sorted(ratios)[int(np.ceil(0.9 * (len(ratios) + 1))) - 1]
    m, p = fit(d, d)
    artifact = pack(m, INPUTS, VARS)
    artifact.update(
        sites=[],
        name="Expanded Huber",
        radius=radius,
        domain={k: [float(d[k].min()), float(d[k].max())] for k in VARS},
    )
    report = dict(
        folds=folds,
        cv=summary,
        foldScores=stats,
        train=describe(d, p),
        cities=sorted(d.city.unique()),
        radius=radius,
    )
    print("Frozen", summary, flush=True)
    test = prepare(pd.read_csv(FINAL_PATH))
    assert set(test.site) <= set(FINAL) and set(test.city).isdisjoint(d.city)
    assert test.date.min() >= CUTOFF and d.available.max() < pd.Timestamp(
        test.date.min()
    )
    report.update(
        sha256=hashlib.sha256(FINAL_PATH.read_bytes()).hexdigest(),
        start=str(test.date.min()),
        end=str(test.date.max()),
    )
    report["audit"] = {}
    for name, t in [("final", test), ("previous", prepare(base.query("held==1")))]:
        t = t.copy()
        for k, model in [("Regional", prior["model"]), ("Station", artifact)]:
            t[k] = [score(model, x) for x in t[INPUTS].to_numpy()]
        assert np.allclose(t.Station, predict(m, t), rtol=0, atol=1e-8)
        t["covered"] = abs(t.Station - t.pm25) <= radius * (15 + t.Station)
        report["audit"][name] = dict(
            before=describe(t, t.Regional),
            after=describe(t, t.Station),
            coverage=float(t.covered.mean()),
            peakCoverage=float(t[t.pm25 > 60].covered.mean()),
            gain=gain(t),
            peakGain=gain(t[t.pm25 > 60]),
            byCity={
                c: dict(
                    n=len(g),
                    before=describe(g, g.Regional),
                    after=describe(g, g.Station),
                )
                for c, g in t.groupby("city")
            },
        )
        print(name, report["audit"][name]["gain"], report["audit"][name]["peakGain"])
    old = json.loads((ROOT / "research/phase2.json").read_bytes())["summary"][
        "Original"
    ]
    check = report["audit"]["final"]
    report["promote"] = all(
        summary[g]["mae"][0] <= old[g]["mae"][0] * tol
        and check["after"][g]["mae"] <= check["before"][g]["mae"] * tol
        for g, tol in [("ordinary", 1.05), ("all", 1), ("high", 1)]
    )
    print("promote", report["promote"])
    (ROOT / "research/release.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    (ADDED.parent / "challenger.json").write_text(json.dumps(artifact, allow_nan=False))


if __name__ == "__main__":
    evaluate()
