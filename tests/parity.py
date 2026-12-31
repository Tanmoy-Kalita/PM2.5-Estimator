"""Compare browser, portable Python and the served REST artifact on every test row."""

import csv, json, sys, subprocess
from pathlib import Path
import requests

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from src.estimate import bundle, estimate

study = bundle()
cases = []
expected = []
with (root / "research/daily.csv").open(encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if (
            row["site"] not in study["stations"]
            or row["date"] < study["cutoff"]
            or not row["pm25"]
        ):
            continue
        for name, m in study["models"].items():
            if any(not row[k] for k in m["required"]):
                continue
            inputs = {k: float(row[k]) for k in m["required"]}
            case = dict(
                site=row["site"],
                date=row["date"],
                inputs=inputs,
                source="grid" if name == "grid" else "station",
            )
            ref = estimate(study, row["site"], row["date"], inputs, case["source"])
            assert ref["model"] == name
            expected.append(ref)
            cases.append(case)
assert len(cases) == sum(r["interval"]["n"] for r in study["results"].values())
script = """
import fs from "node:fs"
import {estimate} from "./src/inference.js"
const study=JSON.parse(fs.readFileSync("public/study.json"))
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,"utf8")).map(r=>estimate(study,r.site,r.date,r.inputs,r.source))))
"""
js = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", script],
        input=json.dumps(cases).encode(),
        cwd=root / "frontend",
    )
)
assert len(js) == len(cases)
worst = 0.0
client = requests.Session()
for i, (a, b) in enumerate(zip(expected, js)):
    for k, v in a.items():
        if isinstance(v, float):
            worst = max(worst, abs(v - b[k]))
        else:
            assert v == b[k]
    if len(sys.argv) > 1:
        r = client.post(sys.argv[1].rstrip("/") + "/predict", json=cases[i], timeout=10)
        r.raise_for_status()
        assert r.json() == a, (r.json(), a)
print(
    len(cases),
    "predictions, worst absolute JS difference",
    worst,
    "HTTP checked",
    len(sys.argv) > 1,
)
assert worst < 1e-8
