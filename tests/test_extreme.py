"""Phase 4 public artifact checks. No station or API access needed."""

from pathlib import Path
import gzip, json, hashlib

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "frontend/public"
STUDY = ROOT / "research"
model = json.loads((PUBLIC / "extreme.json").read_bytes())
cv = json.loads((STUDY / "extreme_cv.json").read_bytes())
audit = json.loads((STUDY / "extreme_results.json").read_bytes())


def test_forward_city_blocks():
    assert cv["hash"] == audit["hash"]
    assert cv["lastRelease"] < audit["begin"]
    assert len(cv["folds"]) == 5
    prev = ""
    for f in cv["folds"]:
        assert prev < f["start"] <= f["end"] < audit["begin"]
        assert max(f["lastRelease"], f["trainEnd"]) < f["start"]
        assert set(f["cities"]).isdisjoint(f["training"])
        prev = f["end"]
    assert set(cv["cities"]).isdisjoint(audit["cities"])
    assert set(audit["remoteCities"]) <= set(audit["cities"])


def test_frozen_export():
    previous = json.loads((PUBLIC / "weather.json").read_bytes())["model"]
    assert model["model"]["order"] == previous["order"]
    assert set(previous["order"]).isdisjoint(
        ["pm25", "cams", "site", "city", "available"]
    )
    assert len(model["model"]["trees"]) == 144
    assert model["flag"] is None
    assert not audit["approved"]["risk"]
    assert audit["approved"]["regression"]
    r = model["results"]
    assert r["stats"][r["chosen"]]["test"] == audit["after"]["all"]
    assert r["detector"] == audit["detector"]
    assert r["severe"] == audit["after"]["severe"]


def test_land_bundle():
    buf = (PUBLIC / "land.bin.gz").read_bytes()
    assert hashlib.sha256(buf).hexdigest() == model["landHash"]
    raw = gzip.decompress(buf)
    assert len(raw) == 825 * 825 * 4
    for i in range(3):
        assert max(raw[i::4]) == 100
