"""Fetch GFS historical forecasts for model development, caching each site independently."""

from concurrent.futures import ThreadPoolExecutor
import json, time
from urllib.parse import urlencode
import pandas as pd
from expand import FINAL_PATH, ADDED
from weather_holdout import AUDIT
from live_data import STATIONS, OUT
from peak_data import MONITORS
from download import CACHE, fetch

WEATHER = [
    "boundary_layer_height",
    "wind_speed_10m",
    "wind_direction_10m",
    "relative_humidity_2m",
    "temperature_2m",
    "precipitation",
    "surface_pressure",
    "temperature_80m",
]
POINTS = {**MONITORS, **STATIONS}
W = CACHE / "weather"
W.mkdir(exist_ok=True)


def source():
    return pd.concat(
        [pd.read_csv(p) for p in (OUT, ADDED, FINAL_PATH)], ignore_index=True
    )


def collect(args):
    site, df = args
    p = POINTS[str(site)]
    start = df.stamp.min()[:10]
    end = df.stamp.max()[:10]
    path = W / f"{site}.json"
    if path.exists():
        return
    url = "https://historical-forecast-api.open-meteo.com/v1/forecast?" + urlencode(
        dict(
            latitude=p["lat"],
            longitude=p["lon"],
            models="gfs_global",
            hourly=",".join(WEATHER),
            timezone="Asia/Kolkata",
            start_date=start,
            end_date=end,
        )
    )
    try:
        data = fetch(url)
        r = json.loads(data)
        assert r["utc_offset_seconds"] == 19800
        print(
            site,
            start,
            end,
            len(data),
            [sum(v is None for v in r["hourly"][k]) for k in WEATHER],
            flush=True,
        )
        path.write_bytes(data)
        time.sleep(1.5)
    except Exception as e:
        print(site, e, flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        import sys

        df = pd.read_csv(AUDIT) if "--audit" in sys.argv else source()
        list(pool.map(collect, df.groupby("site", sort=False)))
