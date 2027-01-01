"""No-download tests for Phase 5. Confirm no promotion when the criteria fail."""

import json, hashlib, gzip
from pathlib import Path
from research.phase5_gate import approve, passes_detection

ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / "frontend/public"


def report(name):
    return json.loads((ROOT / "research" / f"{name}.json").read_bytes())


def test_frozen_phases():
    for name in ("phase5", "adapt"):
        cv, audit = report(name + "_cv"), report(name + "_results")
        assert cv["frozen"] == audit["hash"]
        assert cv["latest"] < audit["start"]
        assert set(cv["cities"]).isdisjoint(audit["cities"])
        assert len(cv["folds"]) == 5
        for f in cv["folds"]:
            assert f["lastRelease"] < f["start"] <= f["end"] < audit["start"]
            assert set(f["cities"]).isdisjoint(
                f.get("trainCities", f.get("trainingCities"))
            )


def test_release_gate():
    audit = report("phase5_results")
    assert approve(audit["before"], audit["after"], audit["flag"]) == audit["approved"]
    base = dict(hits=10, falseAlarms=5)
    assert passes_detection(base, dict(hits=11, falseAlarms=5, falsePositiveRate=0.10))
    assert not passes_detection(
        base, dict(hits=11, falseAlarms=6, falsePositiveRate=0.10)
    )
    assert not passes_detection(base, dict(hits=10, falseAlarms=0, falsePositiveRate=0))
    assert not passes_detection(
        base, dict(hits=11, falseAlarms=4, falsePositiveRate=0.13)
    )


def test_profile_and_public_results():
    public = json.loads((PUB / "phase5.json").read_bytes())
    raw = (PUB / "context.bin.gz").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == public["contextHash"]
    assert len(gzip.decompress(raw)) == 330 * 330 * 27
    r = report("phase5_results")
    assert public["results"]["flag"] == r["flag"]
    assert bool(public["model"]) == r["approved"]["regression"]
    assert bool(public["flag"]) == r["approved"]["detector"]
    assert bool(public["station"]) == report("adapt_results")["approved"]
