"""NOAA-20 VIIRS JRR-AOD India daylight subset. Times in UTC seconds."""

import io
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import requests

ROOT = "https://noaa-nesdis-n20-pds.s3.amazonaws.com/"
CACHE = Path(".chat-context/viirs")
CACHE.mkdir(exist_ok=True, parents=True)


def listing(day):
    r = requests.get(
        ROOT,
        params={"list-type": 2, "prefix": day.strftime("VIIRS-JRR-AOD/%Y/%m/%d/")},
        timeout=20,
    )
    r.raise_for_status()
    for key, modified in re.findall(r"<Key>([^<]+)</Key><LastModified>([^<]+)", r.text):
        end = datetime.strptime(key.split("_")[-2][1:15], "%Y%m%d%H%M%S").replace(
            tzinfo=timezone.utc
        )
        if 6 <= end.hour < 11:
            yield key, int(end.timestamp()) + 1, int(
                datetime.fromisoformat(modified.replace("Z", "+00:00")).timestamp()
            )


def path(entry, ext):
    return CACHE / (entry[0].split("/")[-1] + ext)


def bounds(entry):
    try:
        p = path(entry, ".box")
        if not p.exists():
            r = requests.get(
                ROOT + entry[0], headers={"Range": "bytes=0-49151"}, timeout=15
            )
            r.raise_for_status()
            pairs = re.search(rb"POLYGON\(\(([^)]+)", r.content)[1]
            x, y = np.array(
                [list(map(float, pair.split())) for pair in pairs.split(b",")]
            ).T
            p.write_text(json.dumps([min(x), min(y), max(x), max(y)]))
        a, b, c, d = json.loads(p.read_text())
        if a < 100 and c > 65 and b < 39 and d > 5:
            return entry, (a, b, c, d)
    except Exception as error:
        print("Skipped footprint", entry[0], error)


def cells(f):
    lat, lon, aod, qc = (f[k][:] for k in ("Latitude", "Longitude", "AOD550", "QCAll"))
    valid = (
        (lat >= 6)
        & (lat < 38)
        & (lon >= 66)
        & (lon < 99)
        & (qc == 0)
        & (aod >= 0)
        & (aod <= 5)
    )
    ids = ((lat[valid] - 6) * 10).astype(int) * 330 + ((lon[valid] - 66) * 10).astype(
        int
    )
    count = np.bincount(ids)
    total = np.bincount(ids, weights=aod[valid])
    return [
        [int(i), int(count[i]), round(total[i] / count[i], 4)]
        for i in np.flatnonzero(count >= 5)
    ]


def extract(entry):
    p = path(entry, ".json")
    try:
        if not p.exists():
            r = requests.get(ROOT + entry[0], timeout=45)
            r.raise_for_status()
            import h5py

            with h5py.File(io.BytesIO(r.content)) as f:
                rows = cells(f)
            p.write_text(json.dumps([*entry, rows], separators=(",", ":")))
        return json.loads(p.read_text())
    except Exception as error:
        print("Skipped retrieval", entry[0], error)


def footprints(day):
    with ThreadPoolExecutor(12) as pool:
        return list(filter(None, pool.map(bounds, listing(day))))


def snapshot(now):
    passes = []
    for offset in (0, 1):
        day = now - timedelta(days=offset)
        if offset == 0 and now.hour < 6:
            continue
        try:
            entries = [
                e
                for e, _ in footprints(day)
                if e[1] <= e[2] <= now.timestamp() and now.timestamp() - e[1] <= 86400
            ]
            with ThreadPoolExecutor(3) as pool:
                passes.extend(x for x in pool.map(extract, entries) if x and x[3])
        except Exception as error:
            print("Missing orbit", error)
    return {"asOf": int(now.timestamp()), "passes": passes}


if __name__ == "__main__":
    data = snapshot(datetime.now(timezone.utc))
    print(
        len(data["passes"]), "granules", sum(len(x[3]) for x in data["passes"]), "cells"
    )
    Path(sys.argv[1]).write_text(json.dumps(data, separators=(",", ":")))
    for p in CACHE.glob("*.nc.*"):
        if time.time() - p.stat().st_mtime > 259200:
            p.unlink()
