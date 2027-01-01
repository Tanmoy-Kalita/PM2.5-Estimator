"""Construct station-independent covariates at hour t. No centered windows."""

from datetime import timedelta
import json
import numpy as np
import pandas as pd
from weather_data import W, WEATHER, POINTS
from weather_holdout import SITES
from expand import EXTRA, FINAL, TEST, FIRST, LAST, CUTOFF
from live_data import STATIONS, grid, dates, INPUTS
from peak_data import index
from phase2 import prepare

MET = (
    WEATHER[:2]
    + WEATHER[3:7]
    + ["windEast", "windNorth", "inversion", "ventilation", "rain6"]
)
TEMPORAL = [
    "pmMean6",
    "pmMean24",
    "coMean24",
    "pmTrend6",
    "pmTrend24",
    "coTrend6",
    "dustAdjusted",
]
GEO = ["latitude", "longitude", "elevation"]
FULL = INPUTS + MET + TEMPORAL + GEO
UNITS = ["m", "km/h", "°", "%", "°C", "mm", "hPa", "°C"]


def climate(site, path=None, air_rows=None, timestamps=None):
    r = json.loads((path or W / f"{site}.json").read_bytes())
    assert [r["hourly_units"][k] for k in WEATHER] == UNITS
    assert r["utc_offset_seconds"] == 19800
    h = pd.DataFrame(r["hourly"]).set_index("time")
    times = pd.to_datetime(h.index)
    assert h.index.is_unique and ((times[1:] - times[:-1]) == timedelta(hours=1)).all()
    pt = POINTS[str(site)]
    STATIONS[str(site)] = pt
    if air_rows is not None:
        table = dict(zip(timestamps, air_rows, strict=True))
    elif site in {*SITES, *FINAL, *TEST, *EXTRA}:
        start, end, step = (FIRST, CUTOFF, 8) if site in EXTRA else (CUTOFF, LAST, 4)
        days = [start + timedelta(days=i) for i in range(0, (end - start).days, step)]
    else:
        days = dates(site)
    if air_rows is None:
        table = grid(site, days)
    air = pd.DataFrame.from_dict(table, orient="index")
    air.index = pd.to_datetime(air.index)
    air = air.sort_index()
    assert (
        air.index.is_unique
        and ((air.index[1:] - air.index[:-1]) == timedelta(hours=1)).all()
    )
    pm, co = air[0], air[3]
    out = h.copy()
    out.index = times
    angle = np.deg2rad(h.wind_direction_10m.to_numpy())
    out["windEast"] = -np.sin(angle) * out.wind_speed_10m
    out["windNorth"] = -np.cos(angle) * out.wind_speed_10m
    out["inversion"] = out.temperature_80m - out.temperature_2m
    out["ventilation"] = out.boundary_layer_height * out.wind_speed_10m / 3.6
    out["rain6"] = out.precipitation.rolling(6).sum()
    out["pmMean6"] = pm.rolling(6).mean()
    out["pmMean24"] = pm.rolling(24).mean()
    out["coMean24"] = co.rolling(24).mean()
    out["pmTrend6"] = pm - pm.shift(6)
    out["pmTrend24"] = pm - pm.shift(24)
    out["coTrend6"] = co - co.shift(6)
    out["dustAdjusted"] = (pm - air[6]).clip(lower=0)
    out["latitude"] = pt["lat"]
    out["longitude"] = pt["lon"]
    out["elevation"] = r["elevation"]
    out["check"] = pm
    out.index = out.index.strftime("%Y-%m-%dT%H:%M")
    return out[MET + TEMPORAL + GEO + ["check"]].round(6)


def join(raw, train=False):
    frames = []
    for site, group in raw.groupby("site", sort=False):
        a = group.join(climate(site), on="stamp", validate="one_to_one")
        assert np.allclose(a.pm10, a.pop("check"))
        frames.append(a)
    d = prepare(pd.concat(frames, ignore_index=True))
    if train:
        listings = {
            (s, y): index(s, y)
            for s, y in set(zip(d.site, pd.to_datetime(d.stamp).dt.year))
        }
        d["available"] = [listings[s, t.year][t][1] for s, t in zip(d.site, d.date)]
        d = d[d.available < pd.Timestamp(CUTOFF)]
        assert d.date.max() < CUTOFF and set(d.city).isdisjoint(SITES.values())
    d["complete"] = np.isfinite(d[FULL]).all(axis=1)
    return d
