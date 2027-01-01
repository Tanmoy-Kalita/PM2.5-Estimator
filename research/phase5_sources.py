"""Pre-2025 geographic priors. Raw data stay in the study cache."""

import hashlib, requests, zipfile
from pathlib import Path
from download import CACHE, ROOT

V = CACHE / "phase5"
V.mkdir(exist_ok=True)
ZEN = "https://zenodo.org/api/records/13694585"


def download():
    meta = requests.get(ZEN, timeout=40).json()
    for year in [2022, 2021]:
        info = next(x for x in meta["files"] if x["key"] == f"full_model_{year}.zip")
        p = V / info["key"]
        if not p.exists():
            r = requests.get(info["links"]["self"], timeout=90)
            r.raise_for_status()
            assert (
                len(r.content) == info["size"]
                and "md5:" + hashlib.md5(r.content).hexdigest() == info["checksum"]
            )
            p.write_bytes(r.content)
        with zipfile.ZipFile(p) as z:
            print(p, len(z.namelist()), z.namelist()[:4], flush=True)


import numpy as np
import pandas as pd
import io, gzip
from scipy.io import netcdf_file
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree
from rasterio.warp import transform

POWER = "https://raw.githubusercontent.com/wri/global-power-plant-database/7a91cfbb2a4e272597acbc00506d61fc1ec73b3d/output_database/global_power_plant_database.csv"


def build():
    p = V / "power.csv"
    if not p.exists():
        r = requests.get(POWER, timeout=50)
        r.raise_for_status()
        p.write_bytes(r.content)
    units = pd.read_csv(p, low_memory=False).query(
        'country=="IND" and primary_fuel=="Coal"'
    )
    assert len(units) == 253
    # Reproject the centers of a 0.1 degree output grid to the file CRS.
    lat, lon = np.mgrid[0:330, 0:330]
    lat = 38.95 - lat * 0.1
    lon = 66.05 + lon * 0.1
    cube = np.zeros((330, 330, 27), dtype=np.uint8)
    yearly = np.zeros((329, 288))
    for m in range(1, 13):
        a = []
        for year in [2021, 2022]:
            with zipfile.ZipFile(V / f"full_model_{year}.zip") as z:
                for name in sorted(z.namelist()):
                    if not name.startswith(
                        f"full_model_{year}/V01FL_PM25_India_{year}{m:02}"
                    ) or not name.endswith(".nc4"):
                        continue
                    with netcdf_file(io.BytesIO(z.read(name)), mmap=False) as f:
                        v = f.variables
                        if not a and m == 1:
                            xx, yy = transform(
                                "EPSG:4326",
                                v["spatial_ref"].crs_wkt.decode(),
                                lon.ravel(),
                                lat.ravel(),
                            )
                            j = (
                                np.rint((np.asarray(xx) - 2815000) / 10000)
                                .astype(int)
                                .reshape(lat.shape)
                            )
                            i = (
                                np.rint((5455000 - np.asarray(yy)) / 10000)
                                .astype(int)
                                .reshape(lat.shape)
                            )
                            ok = (i >= 0) & (j >= 0) & (i < 329) & (j < 288)
                        assert v["x"].data[0] == 2815000 and v["y"].data[0] == 5455000
                        a.append(v["pm25_pred"].data.copy())
        assert len(a) >= 56
        a = np.stack(a)
        n = (a >= 0).sum(axis=0)
        good = n >= 40
        mu = np.maximum(a, 0).sum(axis=0) / np.maximum(n, 1)
        freq = 100 * (a > 100).sum(axis=0) / np.maximum(n, 1)
        # Extend at most 20 km to fill edge cells along coasts.
        dist, (y, x) = distance_transform_edt(~good, return_indices=True)
        for channel, r in [(m, mu), (m + 12, freq)]:
            cube[:, :, channel][ok] = (
                np.where(dist <= 2, r[y, x], 0)[i[ok], j[ok]].round().clip(0, 255)
            )
        print(m, len(a), good.sum(), flush=True)
    valid = (cube[:, :, 1:13] > 0).all(axis=2)
    cube[:, :, 0] = np.round(cube[:, :, 1:13].mean(axis=2))
    tree = cKDTree(np.c_[units.latitude * 111, units.longitude * 100])
    dist, k = tree.query(np.c_[lat.ravel() * 111, lon.ravel() * 100], k=10)
    cube[:, :, 25] = np.round(dist[:, 0].reshape(lat.shape)).clip(0, 255)
    cube[:, :, 26] = (
        np.round(
            20
            * np.log1p(
                (units.capacity_mw.to_numpy()[k] * np.exp(-dist / 30)).sum(axis=1)
            )
        )
        .reshape(lat.shape)
        .clip(0, 255)
    )
    cube[~valid] = 0
    assert valid.sum() > 29000
    buf = gzip.compress(cube.tobytes(), mtime=0)
    (V / "context.gz").write_bytes(buf)
    print("cells", valid.sum(), "bytes", len(buf))


if __name__ == "__main__":
    download()
    build()
