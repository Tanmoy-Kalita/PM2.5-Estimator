"""Compare the frozen regional workflow against a fixed nearby-station blend."""

from datetime import timedelta
import json, numpy as np, pandas as pd
from transfer_data import V, pairs, TARGETS
from phase5_audit import compare, gain, flags
from phase5_train import ROOT, PUBLIC
from peak_train import LAGS, context
from src.estimate import score


def weight(km):
    return 0.8 - 0.02 * km if 0.5 <= km <= 15 else 0


def evaluate(d, sites):
    region = json.loads((PUBLIC / "extreme.json").read_bytes())["model"]
    monitor = json.loads((PUBLIC / "station.json").read_bytes())["model"]
    links = pairs()
    assert set(d.site).isdisjoint(sites.site)
    assert not d.duplicated(["site", "stamp"]).any()
    assert not sites.duplicated(["site", "stamp"]).any()
    assert d.complete.all()
    book = {}
    availability = {}
    for r in sites.itertuples():
        key = (r.site, r.date)
        book.setdefault(key, []).append(
            (int(r.stamp[11:13]), r.pm25, r.pm10, r.carbon_monoxide)
        )
        availability[key] = pd.Timestamp(r.available)
    before = []
    after = []
    count = []
    source = []
    distance = []
    for r in d.to_dict("records"):
        stamp = pd.Timestamp(r["stamp"])
        km, s = links[r["site"]]
        assert s != r["site"] and 0.5 <= km <= 15
        prior = [(s, str(stamp.date() - timedelta(days=n))) for n in LAGS]
        use = [
            k for k in prior if len(book.get(k, [])) >= 12 and availability[k] <= stamp
        ]
        levels = context(
            [book[k] for k in use], stamp.hour, r["pm10"], r["carbon_monoxide"]
        )
        pred = score(region, [r[k] for k in region["order"]])
        before.append(pred)
        count.append(len(use))
        source.append(s)
        distance.append(km)
        if levels:
            remote = score(
                dict(monitor, bias=monitor["bias"] + levels[1]),
                [r[k] for k in monitor["order"][:-4]] + levels,
            )
            pred = pred + weight(km) * (remote - pred)
        after.append(pred)
    d = d.assign(Regional=before, Station=after, days=count, source=source, km=distance)
    d["alarm"] = d.Station > 100
    return d


def main():
    d = evaluate(
        pd.read_csv(V / "targets.csv", float_precision="round_trip"),
        pd.read_csv(V / "sources.csv", float_precision="round_trip"),
    )
    d.to_csv(V / "transfer.csv", index=False)
    r = compare(d)
    a, b = r["before"], r["after"]
    passed = (
        b["all"]["mae"] < a["all"]["mae"]
        and b["severe"]["mae"] < a["severe"]["mae"]
        and b["severe"]["hits"] > a["severe"]["hits"]
        and b["severe"]["falseAlarms"] <= a["severe"]["falseAlarms"]
    )
    q, bad = flags(d)
    r.update(
        approved=passed,
        quality=q,
        filtered=compare(d.drop(index=bad)),
        eligible=compare(d[d.days >= 2]),
        gain=gain(d),
        extremeGain=gain(d[d.pm25 > 100]),
        cities={k: compare(g) for k, g in d.groupby("city")},
        start=d.date.min(),
        end=d.date.max(),
        fallback=int((d.days < 2).sum()),
    )
    report = {
        k: v
        for k, v in r.items()
        if k in ["before", "after", "approved", "fallback", "gain", "extremeGain"]
    }
    print(report)
    (ROOT / "research/transfer_results.json").write_text(
        json.dumps(r, allow_nan=False, indent=2) + "\n"
    )
    path = PUBLIC / "phase5.json"
    bundle = json.loads(path.read_bytes())
    bundle["transfer"] = report
    path.write_text(json.dumps(bundle, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
