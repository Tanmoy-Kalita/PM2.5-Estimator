"""Evaluate changes to the history-enabled branch on 41 other locations."""

from adapt_train import V, PUBLIC, ROOT, START, CHECK, build, json, pd, np, hashlib
from phase5_features import enrich
from phase5_audit import compare, gain, flags
from catboost import CatBoostRegressor
from src.estimate import score


def main():
    cv = json.loads((ROOT / "research/adapt_cv.json").read_bytes())
    raw = (V / "local_model.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == cv["frozen"] and cv["latest"] < str(START)
    old = json.loads((PUBLIC / "station.json").read_bytes())["model"]
    new = json.loads(raw)
    df = pd.read_csv(V / "local.csv", float_precision="round_trip").assign(
        origin="audit"
    )
    df.available = pd.to_datetime(df.available, format="mixed")
    df = enrich(df)
    assert set(df.site) <= set(CHECK) and set(df.city).isdisjoint(cv["cities"])
    d = build(df)
    d = d[d.date >= str(START)].copy()
    assert d.date.min() >= str(START)

    def predict(m, f):
        return np.array(
            [
                score(dict(m, bias=m["bias"] + p), v)
                for p, v in zip(f.profile, f[m["order"]].to_numpy())
            ]
        )

    d["Regional"] = predict(old, d)
    d["Station"] = d.Regional.copy()
    ok = d.usable
    d.loc[ok, "Station"] = predict(new, d[ok])
    native = CatBoostRegressor()
    native.load_model(str(V / "local.cbm"))
    np.testing.assert_allclose(
        d.Station[ok],
        np.maximum(0, d.profile[ok] + native.predict(d.loc[ok, new["order"]])),
        atol=1e-7,
        rtol=0,
    )
    d["alarm"] = d.Station > 100
    r = compare(d)
    a, b = r["before"], r["after"]
    passed = (
        b["all"]["mae"] < a["all"]["mae"]
        and b["severe"]["mae"] <= a["severe"]["mae"]
        and b["severe"]["falseAlarms"] <= a["severe"]["falseAlarms"]
        and b["severe"]["hits"] >= a["severe"]["hits"]
    )
    quality, bad = flags(d)
    r.update(
        approved=passed,
        quality=quality,
        filtered=compare(d.drop(index=bad)),
        gain=gain(d),
        extremeGain=gain(d[d.pm25 > 100]),
        cities=sorted(d.city.unique()),
        fallback=int((~ok).sum()),
        hash=cv["frozen"],
        start=d.date.min(),
        end=d.date.max(),
    )
    print(a, b, passed, r["gain"], r["extremeGain"])
    d.to_csv(V / "station_scored.csv", index=False)
    (ROOT / "research/adapt_results.json").write_text(
        json.dumps(r, indent=2, allow_nan=False) + "\n"
    )
    path = PUBLIC / "phase5.json"
    package = json.loads(path.read_bytes())
    package.update(
        station=new if passed else None,
        stationStudy=dict(
            before=a,
            after=b,
            approved=passed,
            cities=d.city.nunique(),
            summary=cv["summary"][cv["chosen"]],
        ),
    )
    path.write_text(json.dumps(package, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
