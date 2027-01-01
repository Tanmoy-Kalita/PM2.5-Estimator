"""Build the browser artifact from the frozen release and verify station fallback."""

import json, hashlib
import pandas as pd
import numpy as np
from peak_train import engineer, describe, station_score, FEATURES, INPUTS, score
from peak_quality import flags
from expand import FINAL_PATH, ADDED
from live_data import OUT, ROOT


def read(p):
    return json.loads(p.read_bytes())


def publish():
    r = read(ROOT / "research/release.json")
    assert r["promote"]
    assert hashlib.sha256(FINAL_PATH.read_bytes()).hexdigest() == r["sha256"]
    model = read(ADDED.parent / "challenger.json")
    original = read(ROOT / "research/phase2.json")
    public = ROOT / "frontend/public"
    station = read(public / "station.json")["model"]
    d = engineer(pd.read_csv(FINAL_PATH))
    d["regional"] = [score(model, x) for x in d[INPUTS].to_numpy()]
    ok = d.days >= 2
    d["local"] = d.regional
    d.loc[ok, "local"] = [
        station_score(station, x) for x in d.loc[ok, FEATURES].to_numpy()
    ]
    a = r["audit"]["final"]
    assert np.isclose(a["after"]["all"]["mae"], abs(d.regional - d.pm25).mean())
    quality, exclude = flags(d)
    clean = d.drop(index=exclude)
    q = dict(
        quality=quality,
        withoutFlagged=describe(clean, clean.regional),
        eligible=int(ok.sum()),
        combined=describe(d, d.local),
        coverage=float(
            (
                abs(d.local - d.pm25)
                <= (15 + d.local) * np.where(ok, station["radius"], model["radius"])
            ).mean()
        ),
    )
    prior = read(ROOT / "research/regional_v1.json")["model"]
    for name, s in [("earlier", pd.read_csv(OUT)), ("added", pd.read_csv(ADDED))]:
        train = s.query("held==0")
        q[name] = flags(train)[0]
    q["withoutFlaggedBefore"] = describe(
        clean, [score(prior, x) for x in clean[INPUTS].to_numpy()]
    )
    (ROOT / "research/release_quality.json").write_text(
        json.dumps(q, indent=2, allow_nan=False) + "\n"
    )
    stats = {}
    for label, cv, t in [
        ("Previous", original["summary"]["Original"], a["before"]),
        ("Expanded Huber", r["cv"], a["after"]),
    ]:
        stats[label] = dict(
            **cv["all"],
            test=t["all"],
            peak=cv["high"]["mae"],
            peakTest=t["high"]["mae"]
        )
    result = dict(
        chosen="Expanded Huber",
        stats=stats,
        train=r["train"]["all"],
        cities=r["cities"],
        folds=r["folds"],
        cutoff="2026-09-01",
        byCity={
            k: dict(**v["after"]["all"], previous=v["before"]["all"]["mae"])
            for k, v in a["byCity"].items()
        },
        high=a["after"]["high"],
        coverage=a["coverage"],
        peakCoverage=a["peakCoverage"],
        sha256=r["sha256"],
        start=r["start"],
        end=r["end"],
        combined=q["combined"],
        eligible=q["eligible"],
        localCoverage=q["coverage"],
    )
    (public / "hourly.json").write_text(
        json.dumps(
            dict(schema=1, model=model, results=result),
            allow_nan=False,
            separators=(",", ":"),
        )
    )
    print(q["combined"], quality, q["eligible"])


if __name__ == "__main__":
    publish()
