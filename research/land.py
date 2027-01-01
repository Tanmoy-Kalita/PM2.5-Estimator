"""Build 0.04-degree land context from ESA WorldCover 2021 and WorldPop 2020."""

import gzip, hashlib, json, struct
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.windows import from_bounds
from download import ROOT, CACHE, fetch
import requests

D = CACHE / "extreme"
D.mkdir(exist_ok=True)
POP = "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/IND/ind_ppp_2020_1km_Aggregated.tif"
BUNDLE = ROOT / "frontend/public/land.bin.gz"
FIELDS = ["built", "crop", "trees", "population"]


def sample(lat, lon):
    path = D / f"N{lat:02}E{lon:03}.npy"
    if path.exists():
        return np.load(path)
    u = f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{path.stem}_Map.tif"
    for attempt in range(4):
        try:
            r = requests.get(u, headers={"Range": "bytes=0-131071"}, timeout=35)
            if r.status_code == 404:
                return np.zeros((75, 75, 3), dtype=np.uint8)
            r.raise_for_status()
            b = r.content
            # Classic little-endian GeoTIFF. Read just the leading block of the COG
            # through the last compressed tile of the 32x overview.
            assert b[:4] == b"II*\x00"
            pos = struct.unpack_from("<I", b, 4)[0]
            while pos:
                n = struct.unpack_from("<H", b, pos)[0]
                tags = {
                    k: (c, v)
                    for k, t, c, v in struct.iter_unpack(
                        "<HHII", b[pos + 2 : pos + 2 + 12 * n]
                    )
                }
                if tags[256][1] == 1125:
                    break
                pos = struct.unpack_from("<I", b, pos + 2 + 12 * n)[0]
            assert pos

            def values(tag):
                count, v = tags[tag]
                return np.frombuffer(b, "<u4", count, v)

            end = int(max(values(324) + values(325)))
            if end > len(b):
                r = requests.get(
                    u, headers={"Range": f"bytes={len(b)}-{end-1}"}, timeout=35
                )
                assert r.status_code == 206
                b += r.content
            with rasterio.MemoryFile(b) as f, f.open() as t:
                a = t.read(1, out_shape=(1125, 1125))
            out = np.stack(
                [
                    np.round((a.reshape(75, 15, 75, 15) == k).mean((1, 3)) * 100)
                    for k in [50, 40, 10]
                ],
                axis=-1,
            ).astype("uint8")
            np.save(path, out)
            return out
        except Exception:
            if attempt == 3:
                raise


def build():
    p = D / "pop.tif"
    if not p.exists():
        p.write_bytes(fetch(POP))
    with rasterio.open(p) as r:
        pop = r.read(
            1,
            window=from_bounds(66, 6, 99, 39, r.transform),
            boundless=True,
            out_shape=(825, 825),
            resampling=Resampling.average,
        )
        pop = np.rint(20 * np.log1p(np.maximum(pop, 0))).clip(0, 255).astype("uint8")
    land = np.zeros((825, 825, 4), dtype="uint8")
    land[:, :, 3] = pop

    def tile(pair):
        i, j = pair
        y, x = slice(i * 75, (i + 1) * 75), slice(j * 75, (j + 1) * 75)
        if pop[y, x].max() > 0:
            land[y, x, :3] = sample(36 - 3 * i, 66 + 3 * j)
            print(i, j, flush=True)

    with ThreadPoolExecutor(5) as pool:
        list(pool.map(tile, np.ndindex((11, 11))))
    BUNDLE.write_bytes(gzip.compress(land.tobytes(), mtime=0))
    print(BUNDLE.stat().st_size, hashlib.sha256(land.tobytes()).hexdigest())


def enrich(d):
    a = np.frombuffer(gzip.decompress(BUNDLE.read_bytes()), "u1").reshape(825, 825, 4)
    i = np.floor((39 - d.latitude) * 25).astype(int)
    j = np.floor((d.longitude - 66) * 25).astype(int)
    assert i.between(1, 823).all() and j.between(1, 823).all()
    d[FIELDS] = sum(
        a[i + y, j + x].astype("int32") for y in [-1, 0, 1] for x in [-1, 0, 1]
    )
    return d


if __name__ == "__main__":
    build()
