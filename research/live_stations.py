"""Discover recently reporting Indian monitors from public OpenAQ archives.

Location IDs seeded from the public India bounding-box inventory. Names,
coordinates and reporting availability come from the source archive itself.
"""

import csv, io, gzip, json, re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from xml.etree import ElementTree
from download import ROOT, CACHE, BASE, fetch

INDEX = "https://raw.githubusercontent.com/damanjz/india-air-quality-bi/main/reference/openaq_locations_india_bbox.csv"
AGENCIES = set(
    "MPCB UPPCB RSPCB KSPCB DPCC TNPCB IITM BSPCB HSPCB CPCB WBPCB MPPCB APPCB OSPCB TSPCB IMD CECB PCBA PPCB BMC GPCB APCB WBSPCB UKPCB CPCC IMC JKPCC JMC JSPCB SSPCB NPCB SMC HPPCB PPCC JKSPCB APSPCB IITK".split()
)
AGENCIES.update(
    [
        "Kerala PCB",
        "Tripura SPCB",
        "Manipur PCB",
        "Meghalaya PCB",
        "Mizoram PCB",
        "IIT Kanpur",
    ]
)
SNAPSHOT = date(2026, 12, 31)
OUT = ROOT / "frontend/public/monitors.json"


def discover(s):
    prefix = f"records/csv.gz/locationid={s}/year={SNAPSHOT.year}/month={SNAPSHOT:%m}/"
    folder = CACHE / "inventory"
    listing = folder / f"{s}-{SNAPSHOT}.xml"
    if not listing.exists():
        listing.write_bytes(fetch(BASE + "?list-type=2&prefix=" + prefix))
    keys = sorted(
        [
            r.text
            for r in ElementTree.fromstring(listing.read_bytes()).findall(".//{*}Key")
            if (SNAPSHOT - timedelta(days=14)).strftime("%Y%m%d")
            <= r.text[-15:-7]
            <= SNAPSHOT.strftime("%Y%m%d")
        ],
        reverse=True,
    )
    for key in keys[:3]:
        path = folder / key.split("/")[-1]
        if not path.exists():
            path.write_bytes(fetch(BASE + key))
        with gzip.open(path, "rt", encoding="utf8") as f:
            rows = [
                r
                for r in csv.DictReader(f)
                if r["location_id"] == s
                and r["parameter"] == "pm25"
                and r["units"] == "µg/m³"
                and r["datetime"].endswith("+05:30")
                and r["lat"]
                and r["lon"]
                and r["value"].strip()
                and 0 <= float(r["value"]) <= 1000
            ]
        if len(rows) < 6 or len({r["value"] for r in rows}) < 3:
            continue
        r = rows[-1]
        name = re.sub(r"-\d+$", "", r["location"]).strip()
        lat, lon = float(r["lat"]), float(r["lon"])
        if 6 <= lat <= 38 and 68 <= lon <= 98:
            return s, dict(name=name, lat=lat, lon=lon)
    return s, None


def main():
    folder = CACHE / "inventory"
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / "india.csv"
    if not path.exists():
        path.write_bytes(fetch(INDEX))
    stations = {
        r["location_id"]
        for r in csv.DictReader(io.StringIO(path.read_text(encoding="utf8")))
        if re.sub(r"-\d+$", "", r["location"].split(" - ")[-1]).strip() in AGENCIES
    }
    stations.discard("11613")  # Cross-channel inconsistency documented in STUDY.md.
    print("Checking", len(stations), flush=True)
    monitors = {}
    with ThreadPoolExecutor(8) as pool:
        for i, (site, meta) in enumerate(pool.map(discover, sorted(stations, key=int))):
            if meta:
                monitors[site] = meta
            if i % 100 == 0:
                print(i, len(monitors), flush=True)
    print(len(monitors), "with recent PM2.5")
    assert len(monitors) > 100
    OUT.write_text(
        json.dumps(
            {"asOf": str(SNAPSHOT), "stations": monitors}, separators=(",", ":")
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
