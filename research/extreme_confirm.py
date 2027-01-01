"""Second set of unseen cities for an independent model disagreement check."""

import extreme_data as data
from extreme_train import json, ROOT, D, detect, np, pd, FULL
from src.estimate import score
import sys

CONFIRM = {
    2583: "Panchkula",
    6954: "Chikkaballapur",
    6961: "Damoh",
    6966: "Eloor",
    8153: "Chamarajanagar",
    10537: "Bagalkot",
    10909: "Ramanagara",
    12041: "Koppal",
    45008: "Gummidipoondi",
    233416: "Prayagraj",
    270703: "Sasaram",
    270720: "Katihar",
    270726: "Siwan",
    270728: "Saharsa",
    278671: "Jhansi",
    358467: "Bareilly",
    346439: "Khurja",
    3409378: "Keonjhar",
    3409380: "Bileipada",
    3409418: "Dausa",
    3409419: "Barmer",
    3409420: "Hanumangarh",
    3409443: "Bundi",
    3409462: "Jalgaon",
    3409467: "Nanded",
    3409502: "Balasore",
    3409503: "Barbil",
    3409507: "Byasanagar",
    3409527: "Perundurai",
    330021: "Firozabad",
}


def evaluate():
    d = pd.read_csv(D / "confirm.csv", float_precision="round_trip")
    assert d.complete.all() and set(d.city).isdisjoint(data.NEW.values())
    v = json.loads((ROOT / "frontend/public/extreme.json").read_bytes())
    assert set(d.city).isdisjoint(v["results"]["cities"])

    def predict(m):
        return np.array([score(m, x) for x in d[m["order"]].to_numpy()])

    old = predict(
        json.loads((ROOT / "frontend/public/weather.json").read_bytes())["model"]
    )
    new = predict(v["model"])
    from weather_train import metrics
    from peak_audit import gain

    d["Regional"], d["Station"] = old, new
    out = dict(
        before=metrics(d, old),
        after=metrics(d, new),
        either=detect(d.pm25, (old > 100) | (new > 100)),
        both=detect(d.pm25, (old > 100) & (new > 100)),
        gain=gain(d),
        extremeGain=gain(d[d.pm25 > 100]),
        cities=sorted(d.city.unique()),
        start=d.date.min(),
        end=d.date.max(),
    )
    (ROOT / "research/extreme_confirmation.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )
    print(out)


if __name__ == "__main__":
    if "--score" in sys.argv:
        evaluate()
    else:
        assert set(CONFIRM).isdisjoint(
            [*data.ADD, *data.CITIES, *data.EXTRA, *data.NEW]
        )
        data.NEW = CONFIRM
        data.collect(True)
        data.assemble(True, output="confirm.csv")
