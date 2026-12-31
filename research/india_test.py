"""Additional fixed-model check in different cities after quality rule review."""

from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
import hashlib, json
import pandas as pd
from india_data import CITIES, CUTOFF, LAST, CACHE, ROOT, keys, save, day
from india_train import locations, filter_training
from india_data import DATA
from src.estimate import vector, score
from train import errors

EXTERNAL = {
    3409371: "Surat",
    317035: "Dehradun",
    234568: "Kanpur",
    5648: "Siliguri",
    5628: "Visakhapatnam",
    8190: "Thiruvananthapuram",
    3409342: "Imphal",
}


def check():
    assert set(EXTERNAL.values()).isdisjoint(CITIES.values())
    path = ROOT / "frontend/public/india.json"
    data = json.loads(path.read_bytes())
    m = data["model"]
    dates = [CUTOFF + timedelta(days=i) for i in range((LAST - CUTOFF).days + 1)]
    with ThreadPoolExecutor(8) as pool:
        files = [
            k
            for part in pool.map(keys, [(s, 2026) for s in EXTERNAL])
            for k in part
            if k[-15:-7] >= CUTOFF.strftime("%Y%m%d")
        ]
        print(len(files), "files", flush=True)
        assert not sum(pool.map(save, files))
    available = {k.split("/")[-1] for k in files}
    obs = []
    for site, city in EXTERNAL.items():
        for d in dates:
            p = CACHE / f"location-{site}-{d:%Y%m%d}.csv.gz"
            if p.name not in available:
                continue
            values = day(p, site, d.isoformat())
            if "pm25" in values and 0 <= values.get("pm10", -1) <= 500:
                pred = score(m, vector(m, "", d.isoformat(), values))
                obs.append(
                    dict(
                        city=city,
                        site=site,
                        date=d,
                        pm10=values["pm10"],
                        pm25=values["pm25"],
                        prediction=pred,
                    )
                )
    g = pd.DataFrame(obs)
    out = CACHE / "external.csv"
    g.to_csv(out, index=False, lineterminator="\n")
    r = dict(
        errors(g.pm25, g.prediction),
        byCity={city: errors(v.pm25, v.prediction) for city, v in g.groupby("city")},
        sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
        files=len(files),
        coverage=float(
            ((g.prediction - g.pm25).abs() <= m["radius"] * (g.prediction + 15)).mean()
        ),
    )
    earlier = pd.read_csv(DATA)
    earlier = filter_training(earlier[earlier.held == 0])
    ratio = (
        earlier.loc[earlier.pm10 > 0, "pm25"] / earlier.loc[earlier.pm10 > 0, "pm10"]
    ).median()
    high = g[g.pm25 > 60]
    r["high"] = errors(high.pm25, high.prediction)
    r["ratio"] = errors(g.pm25, ratio * g.pm10)
    r["median"] = errors(g.pm25, earlier.pm25.median())
    print(r)
    data["results"]["external"] = r
    data["stations"].update(locations(EXTERNAL))
    data["stations"].update(
        locations({k: "Pune" for k in [3409439, 3409438, 3409436, 11609]})
    )
    path.write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False), encoding="utf8"
    )
    (ROOT / "research/india_results.json").write_text(
        json.dumps(data["results"], allow_nan=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    check()
