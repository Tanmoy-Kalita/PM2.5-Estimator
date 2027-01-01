"""Evaluate the frozen candidate without a single local station measurement as input."""

import json, hashlib
from math import exp
import numpy as np
import pandas as pd
from weather_holdout import AUDIT, SITES
from weather_data import W
from weather_train import metrics
from weather_features import join, INPUTS, CUTOFF
from peak_audit import gain
from peak_quality import flags
from download import ROOT
from src.estimate import score
from expand import FINAL_PATH


def infer(bundle, values):
    models = bundle["models"]
    if len(models) == 1:
        return score(models[0], values)
    gate, lo, hi = models

    def raw(model):
        return score(dict(model, bias=model["bias"] + 10000), values) - 10000

    prob = 1 / (1 + exp(-raw(gate)))
    return max(0.0, (1 - prob) * raw(lo) + prob * raw(hi))


def evaluate(path, cv, bundle, old):
    d = join(pd.read_csv(path))
    assert d.date.min() >= CUTOFF and set(d.city).isdisjoint(cv["cities"])
    if path == AUDIT:
        assert set(d.city) == set(SITES.values())
    d["Regional"] = [score(old, v) for v in d[INPUTS].to_numpy()]
    ok = d.complete
    d["Station"] = d.Regional
    d.loc[ok, "Station"] = [
        infer(bundle, v) for v in d.loc[ok, cv["features"]].to_numpy()
    ]
    d["coverage"] = abs(d.Station - d.pm25) <= (d.Station + 15) * np.where(
        ok, bundle["radius"], old["radius"]
    )
    quality, excluded = flags(d)

    def compare(g):
        return dict(
            before=metrics(g, g.Regional.to_numpy()),
            after=metrics(g, g.Station.to_numpy()),
        )

    report = dict(
        **compare(d),
        begin=str(d.date.min()),
        end=str(d.date.max()),
        fallback=int((~ok).sum()),
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        coverage=float(d.coverage.mean()),
        peakCoverage=float(d[d.pm25 > 60].coverage.mean()),
        gain=gain(d),
        peakGain=gain(d[d.pm25 > 60]),
        severeGain=gain(d[d.pm25 > 100]),
        quality=quality,
        filtered=compare(d.drop(index=excluded)),
        cities={c: compare(g) for c, g in d.groupby("city")},
    )
    print(path.name, report["before"], report["after"], report["peakGain"], flush=True)
    if path == AUDIT:
        d.to_csv(W / "test.csv", index=False, lineterminator="\n")
    return report


def main():
    cv = json.loads((ROOT / "research/weather_cv.json").read_bytes())
    buf = (W / "frozen.json").read_bytes()
    assert hashlib.sha256(buf).hexdigest() == cv["hash"]
    bundle = json.loads(buf)
    training = pd.read_csv(W / "training.csv", float_precision="round_trip")
    actual = [
        infer(bundle, v)
        for v in training.loc[training.complete, cv["features"]].to_numpy()
    ]
    np.testing.assert_allclose(actual, np.load(W / "expected.npy"), atol=1e-7, rtol=0)
    old = json.loads((ROOT / "frontend/public/hourly.json").read_bytes())["model"]
    test = evaluate(AUDIT, cv, bundle, old)
    # Release guard. No selection of runners-up on the test set.
    promote = all(
        test["after"][g]["mae"] <= tol * test["before"][g]["mae"]
        for g, tol in [("high", 0.95), ("all", 1.01), ("ordinary", 1.10)]
    )
    out = dict(promote=promote, test=test)
    if all((W / f"{s}.json").exists() for s in pd.read_csv(FINAL_PATH).site.unique()):
        out["previous"] = evaluate(FINAL_PATH, cv, bundle, old)
    (ROOT / "research/weather_results.json").write_text(
        json.dumps(out, allow_nan=False, indent=2) + "\n"
    )
    print("Promote", promote)


if __name__ == "__main__":
    main()
