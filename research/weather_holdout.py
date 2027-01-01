"""Independent station-free test, selected by location before modelling."""

from expand import (
    CITIES,
    FINAL,
    EXTRA,
    TEST,
    FRESH,
    STATIONS,
    MONITORS,
    CUTOFF,
    LAST,
    index,
    save,
    target,
    VARS,
    grid,
    CACHE,
)
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd

SITES = {
    5588: "Bhiwadi",
    5625: "Mandi Gobindgarh",
    5632: "Mandideep",
    6923: "Muzaffarnagar",
    6939: "Bathinda",
    6968: "Vapi",
    10747: "Kannur",
    10902: "Chikkamagaluru",
    301389: "Baddi",
    3409338: "Begusarai",
    3409372: "Chittoor",
    3409466: "Parbhani",
}
AUDIT = CACHE / "weather_holdout.csv"
if __name__ == "__main__":
    assert all(
        set(SITES.values()).isdisjoint(s.values())
        for s in [CITIES, FINAL, EXTRA, TEST, FRESH]
    )
    rows = []
    days = [CUTOFF + timedelta(days=i) for i in range(0, (LAST - CUTOFF).days, 4)]
    with ThreadPoolExecutor(6) as pool:
        for s, city in SITES.items():
            STATIONS[str(s)] = MONITORS[str(s)]
            listing = index(s)
            dates = [d for d in days if d in listing]
            tasks = [pool.submit(save, listing[d][0]) for d in dates]
            values = grid(s, days)
            if sum(f.result() for f in tasks):
                raise RuntimeError(city)
            for d in dates:
                for stamp, pm, n in target(CACHE / Path(listing[d][0]).name, s, d):
                    x = values[stamp][:-1]
                    if all(v is not None and v >= 0 for v in x):
                        rows.append(
                            dict(
                                city=city,
                                site=s,
                                stamp=stamp,
                                pm25=pm,
                                slots=n,
                                held=2,
                                **dict(zip(VARS, x))
                            )
                        )
            print(city, len(rows), flush=True)
    pd.DataFrame(rows).to_csv(AUDIT, index=False, lineterminator="\n")
