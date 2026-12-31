"""Test all transfer holdouts and compare private expanding ridge to sklearn."""

from pathlib import Path
import csv, json, sys, subprocess
import numpy as np
import requests
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge

base = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(base))
from src.estimate import estimate, bundle

folder = base / ".chat-context/study"
with (folder / "india.csv").open() as f:
    daily = list(csv.DictReader(f))
with (folder / "external.csv").open() as f:
    cases = [r for r in daily if r["held"] == "1"] + list(csv.DictReader(f))
assert len(cases) > 500
script = """
import fs from "node:fs";
import {parseCsv} from "./src/inference.js";
import {transfer,otherBatch,localColumns} from "./src/india.js";
const s=JSON.parse(fs.readFileSync("public/study.json"));
const national=JSON.parse(fs.readFileSync("public/india.json"));
const [cases,daily]=JSON.parse(fs.readFileSync(0,"utf8"));
const values=cases.map(r=>transfer(national,r.date,+r.pm10));
const csv=["station,date,pm10,pm25",...daily.map(r=>[r.site,r.date,r.pm10,r.pm25].join(","))].join("\\n");
const local=otherBatch(s,national,localColumns(parseCsv(csv)),true);
console.log(JSON.stringify([values,local.map(r=>r.result?.estimate??null)]));
"""
pred, local = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", script],
        input=json.dumps([cases, daily]).encode(),
        cwd=base / "frontend",
    )
)
session = requests.Session()
for row, val in zip(cases, pred, strict=True):
    args = dict(
        site=row["city"],
        day=row["date"],
        inputs={"pm10": float(row["pm10"])},
        source="india",
    )
    result = estimate(bundle(), **args)
    assert result == val
    if len(sys.argv) > 1:
        args["date"] = args.pop("day")
        resp = session.post(sys.argv[1].rstrip("/") + "/predict", json=args, timeout=6)
        resp.raise_for_status()
        assert resp.json() == val
print(
    len(cases), "identical Python / JS predictions. Docker checked", len(sys.argv) > 1
)
errors = []
history = {}
for row, value in zip(daily, local, strict=True):
    train = history.setdefault(row["site"], [])
    phase = (int(row["date"][5:7]) - 1) * np.pi / 6
    x = [float(row["pm10"]), np.sin(phase), np.cos(phase)]
    if value is not None:
        assert len(train) >= 60
        a, b = zip(*train)
        expected = (
            make_pipeline(StandardScaler(), Ridge(alpha=10)).fit(a, b).predict([x])[0]
        )
        assert abs(value - max(0, expected)) < 1e-7
        errors.append(abs(float(row["pm25"]) - value))
    train.append((x, float(row["pm25"])))
assert len(errors) > 200
print(len(errors), "private predictions agree with sklearn, MAE", np.mean(errors))
