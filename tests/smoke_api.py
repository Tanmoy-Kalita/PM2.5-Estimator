"""Run against the local Docker service. Add --all to test every model family."""

import csv
import io
import json
import math
import os
import sys
import time
import urllib.request
from datetime import date, timedelta

BASE = os.getenv("PM25_API", "http://localhost:8501")


def request(path, data=None, content_type="application/json"):
    if isinstance(data, dict):
        data = json.dumps(data).encode()
    req = urllib.request.Request(
        BASE + path, data=data, headers={"Content-Type": content_type}
    )
    with urllib.request.urlopen(req, timeout=120) as response:
        return response.read()


def main():
    assert json.loads(request("/api/health"))["status"] == "ok"
    assert b"PM2.5 Estimator" in request("/")
    assert b"Training lab" in request("/lab.html") or b"PM2.5 Estimator" in request(
        "/lab.html"
    )
    assert json.loads(request("/health"))["status"] == "ok"
    assert (
        json.loads(
            request(
                "/predict",
                {"site": "3409439", "date": "2026-11-01", "inputs": {"pm10": 45}},
            )
        )["model"]
        == "particle"
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "Date",
            "NO2",
            "SO2",
            "CO",
            "O3",
            "Optical_Depth_047",
            "temperature_2m",
            "RelativeHumidity",
            "WindSpeed",
            "PM2.5",
        ]
    )
    size = 23 if "--small" in sys.argv else 60
    for i in range(size):
        writer.writerow(
            [
                (date(2025, 1, 1) + timedelta(days=i)).isoformat(),
                15 + math.sin(i / 4) * 4,
                4 + i % 5,
                300 + i,
                30 + i % 9,
                0.1 + i / 1000,
                20 + i % 11,
                50 + i % 20,
                3 + i % 4,
                20 + math.sin(i / 4) * 5 + i % 5,
            ]
        )
    dataset = json.loads(
        request(
            "/api/datasets/csv?name=Smoke%20test",
            buffer.getvalue().encode(),
            "text/csv",
        )
    )
    assert dataset["summary"]["count"] == size
    all_models = "--all" in sys.argv
    job = json.loads(
        request(
            "/api/jobs",
            {
                "dataset_id": dataset["id"],
                "run_ml": True,
                "run_dl": True,
                "run_ens": all_models,
                "run_hyb": all_models,
                "run_kfold": True,
                "dl_epochs": 1,
                "dl_batch_size": 16,
            },
        )
    )
    deadline = time.monotonic() + 1800
    while job["status"] in ("queued", "running") and time.monotonic() < deadline:
        time.sleep(3)
        job = json.loads(request("/api/jobs/" + job["id"]))
        print(job["status"], job["message"], flush=True)
    assert job["status"] == "complete", job["message"]
    result = job["result"]
    assert len(result["models"]) == (15 if all_models else 8)
    assert len(result["kfold"]) == 6
    assert all(
        len(m["predicted"]) == len(result["actual"]) for m in result["models"].values()
    )
    print("Smoke test passed:", ", ".join(result["models"]))


if __name__ == "__main__":
    main()
