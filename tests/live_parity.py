"""Recheck hourly model across Python, browser module, and optionally Docker."""

import json, sys, subprocess, csv, hashlib
from pathlib import Path
import requests
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from src.estimate import hourly_artifact, hourly_estimate

d = hourly_artifact()
model = d["model"]
path = root / ".chat-context/study/final_cities.csv"
assert hashlib.sha256(path.read_bytes()).hexdigest() == d["results"]["sha256"]
with path.open() as f:
    rows = [r for r in csv.DictReader(f) if r["held"] == "1"]
cases = [
    {
        "site": r["city"],
        "date": r["stamp"],
        "source": "hourly",
        "inputs": {k: float(r[k]) for k in model["required"]},
    }
    for r in rows
]
js = """
import fs from "node:fs";
import {predictHour} from "./src/hourly.js";
const {model}=JSON.parse(fs.readFileSync("public/hourly.json"));
const x=JSON.parse(fs.readFileSync(0,"utf8"));
process.stdout.write(JSON.stringify(x.map(r=>predictHour(model,r.date,r.inputs))));
"""
predictions = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", js],
        input=json.dumps(cases).encode(),
        cwd=root / "frontend",
    )
)
client = requests.Session()
http = 0
errors = []
for index, (case, pred) in enumerate(zip(cases, predictions, strict=True)):
    expected = hourly_estimate(case["site"], case["date"], case["inputs"])
    assert pred == expected
    errors.append(pred["estimate"] - float(rows[index]["pm25"]))
    if len(sys.argv) > 1 and index % 50 == 0:
        response = client.post(
            sys.argv[1].rstrip("/") + "/predict", json=case, timeout=10
        )
        response.raise_for_status()
        assert response.json() == expected
        http += 1
metrics = d["results"]["stats"][d["results"]["chosen"]]["test"]
assert len(errors) == metrics["n"]
assert np.isclose(np.mean(np.abs(errors)), metrics["mae"])
assert np.isclose(np.sqrt(np.mean(np.square(errors))), metrics["rmse"])
print(
    len(errors),
    "hourly JS and Python predictions matched,",
    http,
    "Docker requests verified, MAE",
    metrics["mae"],
)
