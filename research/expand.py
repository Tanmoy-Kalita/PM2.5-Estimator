"""Additional India training stations and a dedicated out-of-city audit sample."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import pandas as pd
from peak_data import index, MONITORS, STATIONS, FRESH
from live_data import grid, target, VARS, CITIES
from india_data import FIRST, CUTOFF, LAST
from download import CACHE, save
from pathlib import Path

EXTRA = {
    2596: "Solapur",
    5565: "Chandrapur",
    5566: "Talcher",
    5602: "Asansol",
    6935: "Hisar",
    6958: "Panipat",
    6976: "Meerut",
    60659: "Puducherry",
    270725: "Purnia",
    3409365: "Korba",
    3409387: "Hubballi",
    3409403: "Bikaner",
}
TEST = {
    7979: "Sagar",
    10910: "Karnal",
    228840: "Gorakhpur",
    270697: "Moradabad",
    3409340: "Gangtok",
    3409382: "Rourkela",
}
ADDED = CACHE / "expanded.csv"

FINAL = {
    5544: "Patiala",
    5594: "Muzaffarpur",
    5609: "Rajamahendravaram",
    5649: "Tirupati",
    5667: "Dewas",
    6962: "Ankleshwar",
    7283: "Rohtak",
    7901: "Thrissur",
    10545: "Ajmer",
    3409321: "Haldia",
    3409411: "Nagaon",
    3409442: "Bhilwara",
}
FINAL_PATH = CACHE / "final_cities.csv"


def collect(final=False):
    rows = []
    assert set(EXTRA.values()).isdisjoint(TEST.values())
    assert not (set(EXTRA.values()) | set(TEST.values())) & (
        set(CITIES.values()) | set(FRESH.values())
    )
    with ThreadPoolExecutor(8) as pool:
        assert set(FINAL.values()).isdisjoint(
            [*CITIES.values(), *FRESH.values(), *TEST.values(), *EXTRA.values()]
        )
        for s, city in (FINAL if final else {**EXTRA, **TEST}).items():
            STATIONS[str(s)] = MONITORS[str(s)]
            start, end = (FIRST, CUTOFF) if s in EXTRA else (CUTOFF, LAST)
            days = [
                start + timedelta(days=i)
                for i in range(0, (end - start).days, 8 if s in EXTRA else 4)
            ]
            listing = {
                d: k
                for y in {d.year for d in days}
                for d, (k, _) in index(s, y).items()
            }
            selected = [d for d in days if d in listing]
            print(city, len(selected), flush=True)
            if not selected:
                continue
            downloads = list(pool.submit(save, listing[d]) for d in selected)
            values = grid(s, days)
            assert not sum(f.result() for f in downloads)
            for d in selected:
                for stamp, pm, n in target(CACHE / Path(listing[d]).name, s, d):
                    x = values[stamp][:-1]
                    if all(v is not None and v >= 0 for v in x):
                        rows.append(
                            dict(
                                city=city,
                                site=s,
                                stamp=stamp,
                                pm25=pm,
                                slots=n,
                                held=int(s not in EXTRA),
                                **dict(zip(VARS, x))
                            )
                        )
            pd.DataFrame(rows).to_csv(FINAL_PATH if final else ADDED, index=False)
            print("total", len(rows), flush=True)


if __name__ == "__main__":
    import sys

    collect("--final" in sys.argv)
