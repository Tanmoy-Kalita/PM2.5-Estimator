"""Cross-check the published scores and temporal separation without raw archives."""

from pathlib import Path
import json
from statistics import mean, stdev

import pytest

ROOT = Path(__file__).resolve().parents[1]
report = json.loads((ROOT / "research/release.json").read_bytes())
bundle = json.loads((ROOT / "frontend/public/hourly.json").read_bytes())


def test_fold_isolation():
    excluded = set(report["audit"]["final"]["byCity"])
    assert len(excluded) == 12
    assert excluded.isdisjoint(report["cities"])
    assert len(report["cities"]) == 28
    assert len(report["folds"]) == len(report["foldScores"]) == 5
    for f in report["folds"]:
        assert max(f["trainEnd"], f["lastRelease"][:10]) < f["start"]
        assert f["start"] < f["end"] < report["start"]
        assert excluded.isdisjoint(f["cities"])
    for group, metrics in report["cv"].items():
        for metric, values in metrics.items():
            scores = [f[group][metric] for f in report["foldScores"] if f[group]["n"]]
            assert values == pytest.approx([mean(scores), stdev(scores)])


def test_deployed_results_match_audit():
    r = bundle["results"]
    a = report["audit"]["final"]
    assert report["promote"]
    assert r["sha256"] == report["sha256"]
    assert a["after"]["all"] == r["stats"][r["chosen"]]["test"]
    assert r["high"] == a["after"]["high"]
    assert bundle["model"]["radius"] == report["radius"]
    assert not {"site", "pm25", "cams", "pm2_5", "slots"}.intersection(
        bundle["model"]["order"]
    )
    for group, tol in [("ordinary", 1.05), ("all", 1), ("high", 1)]:
        assert a["after"][group]["mae"] <= tol * a["before"][group]["mae"]
        by_city = [c["after"][group] for c in a["byCity"].values()]
        pooled = sum(v["n"] * v.get("mae", 0) for v in by_city) / sum(
            v["n"] for v in by_city
        )
        assert pooled == pytest.approx(a["after"][group]["mae"])
