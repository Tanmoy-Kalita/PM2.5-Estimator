"""Independent monitors. Pair solely on distance before reading any test values."""

from adapt_data import CHECK, SITES, CONFIRM, START, END, archive, V
from datetime import timedelta
import json, sys
from math import sin, cos, asin, sqrt, radians
from download import ROOT
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from live_data import grid, target, VARS, STATIONS
from peak_data import index, MONITORS
from download import save, CACHE

# One target per city. Several cities have earlier training records from OTHER monitors.
TARGETS = {
    17: "Delhi",
    301: "Gurugram",
    407: "Hyderabad",
    227535: "Agra",
    2456: "Lucknow",
    2586: "Chennai",
    3409448: "Solapur",
    5548: "Bengaluru",
    7494: "Gaya",
    5587: "Jodhpur",
    5590: "Varanasi",
    3409451: "Nashik",
    10823: "Muzaffarpur",
    3409521: "Asansol",
    5612: "Jaipur",
    5614: "Howrah",
    3409520: "Durgapur",
    5621: "Nagpur",
    5631: "Ahmedabad",
    3409406: "Kota",
    304956: "Aurangabad",
    5652: "Patna",
    5662: "Kanpur",
    5665: "Ghaziabad",
    6927: "Mumbai",
    6937: "Gandhinagar",
    6977: "Navi Mumbai",
    6950: "Kolkata",
    7720: "Meerut",
    7292: "Indore",
    10820: "Faridabad",
    3409360: "Guwahati",
    3409369: "Gwalior",
    3409488: "Jabalpur",
    361378: "Bhopal",
    10914: "Chandigarh",
    3409331: "Pune",
    227384: "Prayagraj",
    270771: "Moradabad",
    3409469: "Thane",
    3409361: "Raipur",
    3409394: "Rourkela",
    3409493: "Vijayawada",
}
for group in [
    CHECK,
    CONFIRM,
    archive.NEW,
    SITES,
    archive.ADD,
    archive.EXTRA,
    archive.CITIES,
]:
    assert set(TARGETS).isdisjoint(group)


def distance(a, b):
    a, b = MONITORS[str(a)], MONITORS[str(b)]
    return 12742 * asin(
        sqrt(
            sin(radians(a["lat"] - b["lat"]) / 2) ** 2
            + cos(radians(a["lat"]))
            * cos(radians(b["lat"]))
            * sin(radians(a["lon"] - b["lon"]) / 2) ** 2
        )
    )


def pairs():
    out = {}
    for t in TARGETS:
        near = sorted(
            (distance(t, s), int(s)) for s in MONITORS if int(s) not in TARGETS
        )
        if 0.5 <= near[0][0] <= 15:
            out[t] = near[0]
    return out


if __name__ == "__main__":
    links = pairs()
    print("Pairs", len(links), flush=True)
    # Fetch history without target-site labels. Resolve only files released by each cutoff when scoring.
    if "--sources" in sys.argv:
        days = [START - timedelta(days=16) + timedelta(days=i) for i in range(24)]
        with ThreadPoolExecutor(6) as pool, ThreadPoolExecutor(2) as jobs:

            def source(s):
                STATIONS[str(s)] = MONITORS[str(s)]
                files = index(s)
                selected = [d for d in days if d in files]
                assert not sum(pool.map(save, [files[d][0] for d in selected]))
                values = grid(s, days)
                rows = []
                for d in selected:
                    for stamp, pm, n in target(CACHE / Path(files[d][0]).name, s, d):
                        x = values[stamp][:-1]
                        if all(v is not None and v >= 0 for v in x):
                            rows.append(
                                dict(
                                    site=s,
                                    date=str(d),
                                    stamp=stamp,
                                    pm25=pm,
                                    available=files[d][1],
                                    pm10=x[0],
                                    carbon_monoxide=x[3],
                                )
                            )
                print(s, len(rows), flush=True)
                return rows

            pd.DataFrame(
                sum(jobs.map(source, sorted(set(s for km, s in links.values()))), [])
            ).to_csv(V / "sources.csv", index=False)
    else:
        archive.NEW = {s: TARGETS[s] for s in links}
        archive.periods = lambda audit: [(START, END, 1)]
        archive.D = V
        archive.collect(True)
        archive.assemble(True, "targets.csv")
