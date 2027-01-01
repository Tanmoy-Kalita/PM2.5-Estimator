"""Release invariants that do not require the private local download cache."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CV = json.loads((ROOT / "research/weather_cv.json").read_bytes())
AUDIT = json.loads((ROOT / "research/weather_results.json").read_bytes())
WEB = json.loads((ROOT / "frontend/public/weather.json").read_bytes())


def test_forward_folds_and_new_cities():
    test = AUDIT["test"]
    assert set(CV["cities"]).isdisjoint(test["cities"])
    assert len(CV["folds"]) == 5
    previous = ""
    for fold in CV["folds"]:
        assert previous < fold["start"] <= fold["end"] < test["begin"]
        assert max(fold["lastRelease"], fold["trainEnd"]) < fold["start"]
        assert set(fold["cities"]).isdisjoint(test["cities"])
        previous = fold["end"]


def test_weather_export_and_release_gate():
    model = WEB["model"]
    assert model["order"] == CV["features"]
    assert len(set(model["order"])) == 32
    assert not any("pm25" in field.lower() for field in model["order"])
    assert len(model["trees"]) == 96
    test = AUDIT["test"]
    assert AUDIT["promote"]
    for group, limit in [("high", 0.95), ("all", 1.01), ("ordinary", 1.10)]:
        assert test["after"][group]["mae"] <= limit * test["before"][group]["mae"]
    results = WEB["results"]
    for key in ["coverage", "peakCoverage", "fallback"]:
        assert results[key] == test[key]
    assert results["stats"][results["chosen"]]["test"] == test["after"]["all"]
    assert results["severe"] == test["after"]["severe"]
