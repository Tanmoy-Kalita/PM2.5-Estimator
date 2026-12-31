"""Download public OpenAQ station files without API credentials. Cache outside git."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree
import gzip, threading
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".chat-context" / "study"
STATIONS = {
    3409439: "Pune University",
    3409438: "Katraj Dairy",
    3409436: "Wakad",
    11613: "Shivajinagar",
    11609: "Mhada Colony",
}
BASE = "https://openaq-data-archive.s3.amazonaws.com/"
FIRST, LAST = "20250301", "20261220"
local = threading.local()


def fetch(url):
    if not hasattr(local, "client"):
        local.client = requests.Session()
        local.client.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(
                    total=4,
                    backoff_factor=0.6,
                    status_forcelist=[429, 500, 502, 503, 504],
                )
            ),
        )
    r = local.client.get(url, timeout=35)
    r.raise_for_status()
    return r.content


def keys(pair):
    site, year = pair
    prefix = f"records/csv.gz/locationid={site}/year={year}/"
    root = ElementTree.fromstring(fetch(BASE + "?list-type=2&prefix=" + prefix))
    assert root.findtext("{*}IsTruncated") == "false"
    return [
        e.text for e in root.findall(".//{*}Key") if FIRST <= e.text[-15:-7] <= LAST
    ]


def save(key):
    path = CACHE / Path(key).name
    if not path.exists():
        try:
            content = fetch(BASE + key)
            assert b"location_id" in gzip.decompress(content)[:100]
            path.write_bytes(content)
        except Exception as exc:
            print(key, exc, flush=True)
            return 1
    return 0


if __name__ == "__main__":
    CACHE.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(10) as pool:
        files = [
            key
            for part in pool.map(keys, [(i, y) for i in STATIONS for y in [2025, 2026]])
            for key in part
        ]
        print(len(files), files[:1], flush=True)
        assert len(files) > 2000
        missing = 0
        for j, error in enumerate(pool.map(save, files)):
            missing += error
            if j % 250 == 0:
                print(j, missing, flush=True)
        assert not missing
