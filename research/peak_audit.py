"""One frozen comparison in previously unused cities. Include all regional fallbacks."""

import json, hashlib, sys
import numpy as np
import pandas as pd
from peak_data import audit_rows, FRESH, FIRST, EXAMPLE, LAST, DIR, ROOT
from peak_train import engineer, describe, score, FEATURES, station_score


def audit(sites, m, base):
    d = engineer(pd.DataFrame(audit_rows(sites)))
    d = d[d.date >= (LAST if EXAMPLE in sites else FIRST)].copy()
    assert set(sites.values()) == set(d.city)
    d["Regional"] = [score(base, x) for x in d[base["order"]].to_numpy()]
    ok = d.days >= 2
    d["History"] = np.where(ok, d.profile, d.Regional)
    d["Station"] = d.Regional
    d.loc[ok, "Station"] = [station_score(m, x) for x in d.loc[ok, FEATURES].to_numpy()]
    d["covered"] = (d.Station - d.pm25).abs() <= (15 + d.Station) * np.where(
        ok, m["radius"], base["radius"]
    )
    return d


def gain(d):
    # Resample whole cities, keeping correlated hours together.
    if not len(d):
        return None
    change = (d.Regional - d.pm25).abs() - (d.Station - d.pm25).abs()
    clusters = change.groupby(d.city).agg(["sum", "size"]).to_numpy()
    ix = np.random.default_rng(42).integers(len(clusters), size=(10000, len(clusters)))
    draws = clusters[ix].sum(axis=1)
    return dict(
        n=len(d),
        cities=len(clusters),
        better=int((clusters[:, 0] > 0).sum()),
        maeReduction=float(change.mean()),
        interval=np.quantile(draws[:, 0] / draws[:, 1], [0.025, 0.975]).tolist(),
    )


def compare():
    frozen = (DIR / "frozen.json").read_bytes()
    v = json.loads(frozen)
    r = v["results"]
    base = json.loads((ROOT / "frontend/public/hourly.json").read_bytes())
    assert not set(FRESH.values()).intersection(
        base["results"]["cities"] + list(base["results"]["byCity"])
    )
    d = audit(FRESH, v["model"], base["model"])
    ok = d.days >= 2
    r.update(
        frozenHash=hashlib.sha256(frozen).hexdigest(),
        testStart=str(d.date.min()),
        testEnd=str(d.date.max()),
        n=len(d),
        eligible=int(ok.sum()),
        coverage=float(d.loc[ok, "covered"].mean()),
        test={k: describe(d, d[k]) for k in ("Regional", "History", "Station")},
        byCity={
            city: {k: describe(g, g[k]) for k in ("Regional", "Station")}
            for city, g in d.groupby("city")
        },
        gains={
            k: gain(d[mask])
            for k, mask in dict(
                all=d.pm25 >= 0,
                high=d.pm25 > 60,
                severe=d.pm25 > 100,
                ordinary=d.pm25 <= 60,
            ).items()
        },
    )
    print("Counts", r["n"], r["eligible"], r["coverage"])
    for k in r["test"]:
        print(
            k,
            [
                (g, round(x["mae"], 2), round(x["rmse"], 2), round(x["bias"], 2))
                for g, x in r["test"][k].items()
            ],
        )
    print(r["gains"])
    for c, t in r["byCity"].items():
        print(c, *[round(t[k]["all"]["mae"], 2) for k in ("Regional", "Station")])
    d.to_csv(DIR / "audit.csv", index=False, float_format="%.17g")
    r["auditHash"] = hashlib.sha256((DIR / "audit.csv").read_bytes()).hexdigest()
    example = audit({EXAMPLE: "Guwahati"}, v["model"], base["model"])
    print("Diagnostic", example.tail(1).to_string(index=False))
    print("Day", describe(example, example.Station)["all"])
    print("Day regional", describe(example, example.Regional)["all"])
    r["diagnostic"] = dict(
        station=EXAMPLE,
        date=str(LAST),
        n=len(example),
        old=describe(example, example.Regional)["all"],
        updated=describe(example, example.Station)["all"],
        last=example.iloc[-1][
            ["stamp", "days", "profile", "typical", "pm25", "Regional", "Station"]
        ].to_dict(),
    )
    if "--publish" in sys.argv:
        assert r["chosen"] == "Residual"
        assert all(r["gains"][k]["interval"][0] > 0 for k in ("all", "high"))
        assert r["gains"]["ordinary"]["maeReduction"] > 0
        (ROOT / "research/peak_results.json").write_text(
            json.dumps(r, allow_nan=False, indent=2) + "\n", encoding="utf8"
        )
        summary = {
            k: r[k]
            for k in [
                "chosen",
                "lags",
                "test",
                "testStart",
                "testEnd",
                "eligible",
                "coverage",
                "n",
                "gains",
                "frozenHash",
            ]
        }
        (ROOT / "frontend/public/station.json").write_text(
            json.dumps(
                dict(model=v["model"], results=summary),
                allow_nan=False,
                separators=(",", ":"),
            ),
            encoding="utf8",
        )
    (DIR / "evaluated.json").write_text(
        json.dumps(v, allow_nan=False, separators=(",", ":")), encoding="utf8"
    )


if __name__ == "__main__":
    compare()
