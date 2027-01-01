"""Package only the frozen, approved single CatBoost model with displayed results."""

from download import ROOT
from weather_data import W
import hashlib, json


def publish():
    cv = json.loads((ROOT / "research/weather_cv.json").read_bytes())
    audit = json.loads((ROOT / "research/weather_results.json").read_bytes())
    frozen = (W / "frozen.json").read_bytes()
    assert audit["promote"] and hashlib.sha256(frozen).hexdigest() == cv["hash"]
    obj = json.loads(frozen)
    assert len(obj["models"]) == 1 and cv["recipe"] == "Geography"
    test = audit["test"]
    stats = {}
    for key, name, field in [
        ("Previous", "Phase 2", "before"),
        ("Weather + trends", cv["recipe"], "after"),
    ]:
        s = cv["summary"][name]
        stats[key] = dict(
            **s["all"],
            peak=s["high"]["mae"],
            test=test[field]["all"],
            peakTest=test[field]["high"]["mae"]
        )
    r = dict(
        stats=stats,
        chosen="Weather + trends",
        train=cv["train"]["all"],
        cities=cv["cities"],
        folds=cv["folds"],
        byCity={
            k: dict(**v["after"]["all"], previous=v["before"]["all"]["mae"])
            for k, v in test["cities"].items()
        },
        coverage=test["coverage"],
        peakCoverage=test["peakCoverage"],
        fallback=test["fallback"],
        start=test["begin"],
        end=test["end"],
        high=test["after"]["high"],
        previous=test["before"],
        severe=test["after"]["severe"],
    )
    (ROOT / "frontend/public/weather.json").write_text(
        json.dumps(
            dict(schema=1, model=obj["models"][0], results=r),
            allow_nan=False,
            separators=(",", ":"),
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    publish()
