"""One pass per date selected using only rounded public monitor coordinates."""

import json
import sys
from pathlib import Path
from viirs import footprints, extract, ThreadPoolExecutor, datetime

PLAN = Path("research/viirs_sites.json")


def plan():
    import pandas as pd

    root = Path(".chat-context/study/phase5")
    dev = pd.read_pickle(root / "dev.pkl")
    audit = pd.read_csv(root / "scored.csv")
    days = pd.concat([dev[dev.date >= "2026-10-01"], audit]).drop_duplicates(
        ["date", "site"]
    )
    coords = {
        day: group[["longitude", "latitude"]].round(2).values.tolist()
        for day, group in days.groupby("date")
    }
    PLAN.write_text(json.dumps(coords, indent=None))


def best(item):
    day, sites = item

    def overlap(pair):
        a, b, c, d = pair[1]
        return sum(a + 1 <= x <= c - 1 and b + 1 <= y <= d - 1 for x, y in sites)

    options = footprints(datetime.fromisoformat(day))
    if options:
        return extract(max(options, key=overlap)[0])


if __name__ == "__main__":
    if "--plan" in sys.argv:
        plan()
    else:
        with ThreadPoolExecutor(3) as pool:
            sample = list(
                filter(None, pool.map(best, json.loads(PLAN.read_text()).items()))
            )
        print(len(sample), "swaths")
        Path("sample.tmp").write_text(json.dumps(sample, separators=(",", ":")))
