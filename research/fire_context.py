"""Optional NOAA-20 FIRMS context. Never used as a historical predictor."""

import csv, io, json, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import urlopen

URL = "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_South_Asia_7d.csv"


def snapshot(data, now):
    points = set()
    for row in csv.DictReader(io.StringIO(data)):
        if row["satellite"] != "N20" or row["confidence"] not in {"nominal", "high"}:
            continue
        lat, lon = float(row["latitude"]), float(row["longitude"])
        if not (4 <= lat <= 40 and 65 <= lon <= 101):
            continue
        t = datetime.strptime(
            row["acq_date"] + row["acq_time"].zfill(4), "%Y-%m-%d%H%M"
        ).replace(tzinfo=timezone.utc)
        if now - timedelta(hours=24) < t <= now:
            points.add((lat, lon, int(t.timestamp())))
    return dict(asOf=int(now.timestamp()), points=sorted(points)) if points else None


if __name__ == "__main__":
    path = Path(sys.argv[1])
    try:
        with urlopen(URL, timeout=30) as r:
            result = snapshot(r.read().decode(), datetime.now(timezone.utc))
    except Exception as exc:
        print("FIRMS context unavailable", exc)
        result = None
    print(len(result["points"]) if result else 0, "detections")
    path.write_text(json.dumps(result, separators=(",", ":")))
