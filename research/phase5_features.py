"""Immutable historical profiles and backward-looking ventilation features."""

from phase5_sources import V
from extreme_data import D, W, FULL, periods
from extreme_train import data
from peak_quality import flags
import gzip, json
import pandas as pd, numpy as np

HIST = ["annualBackground", "monthBackground", "extremeFrequency"]
PLANT = ["coalDistance", "coalIndex"]
MET = [
    "wind24",
    "mixing24",
    "calmHours",
    "invertedHours",
    "rain24",
    "humidity24",
    "tempSwing",
    "pressureTrend",
]


def add_weather(path):
    h = pd.DataFrame(json.loads(path.read_bytes())["hourly"]).set_index("time")
    assert (
        pd.to_datetime(h.index).to_series().diff().dropna() == pd.Timedelta(hours=1)
    ).all()
    w = h.wind_speed_10m
    t = h.temperature_2m
    inv = h.temperature_80m - t
    p = h.surface_pressure
    return pd.DataFrame(
        dict(
            wind24=w.rolling(24).mean(),
            mixing24=h.boundary_layer_height.rolling(24).mean(),
            calmHours=(w < 6).where(w.notna()).rolling(24).sum(),
            invertedHours=(inv > 0).where(inv.notna()).rolling(24).sum(),
            rain24=h.precipitation.rolling(24).sum(),
            humidity24=h.relative_humidity_2m.rolling(24).mean(),
            tempSwing=t.rolling(24).max() - t.rolling(24).min(),
            pressureTrend=p - p.shift(12),
        )
    ).round(4)


def enrich(d):
    grid = np.frombuffer(
        gzip.decompress((V / "context.gz").read_bytes()), dtype="u1"
    ).reshape(330, 330, 27)
    i = np.floor((39 - d.latitude) * 10).astype(int)
    j = np.floor((d.longitude - 66) * 10).astype(int)
    m = d.stamp.str[5:7].astype(int)
    d[HIST + PLANT] = np.stack(
        [grid[i, j, k] for k in [0, m, m + 12, 25, 26]], axis=1
    ).astype("int32")
    frames = []
    for site, g in d.groupby("site", sort=False):
        root = {"old": W, "more": D, "added": V, "audit": V}[g.origin.iloc[0]]
        if root == W:
            paths = [W / f"{site}.json"]
        else:
            paths = sorted(root.glob(f"{site}-*-met.json"))
        w = pd.concat([add_weather(p) for p in paths])
        frames.append(g.join(w, on="stamp", validate="many_to_one"))
    f = pd.concat(frames).sort_index()
    f["usable"] = (
        (f.annualBackground > 0) & np.isfinite(f[MET]).all(axis=1) & f.complete
    )
    return f


def training():
    d = data()
    d["origin"] = np.where(d.original, "old", "more")
    a = pd.read_csv(V / "more.csv", float_precision="round_trip").assign(origin="added")
    a.available = pd.to_datetime(a.available, format="mixed")
    f = pd.concat([d, a[a.complete]], ignore_index=True)
    assert not f.duplicated(
        ["site", "stamp"]
    ).any() and f.available.max() < pd.Timestamp("2026-12-17")
    return enrich(f)


if __name__ == "__main__":
    f = training()
    print("Rows", len(f), f.usable.sum(), f.city.nunique(), flush=True)
    quality, bad = flags(f)
    f["suspect"] = f.index.isin(bad)
    print(quality, flush=True)
    (V / "quality.json").write_text(json.dumps(quality))
    f.to_pickle(V / "dev.pkl")
