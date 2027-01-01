"""Reconstruct JS features, publication guards, predictions and fallbacks from raw rows."""

from pathlib import Path
import json, subprocess, sys
from datetime import date
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))
from peak_data import FRESH, FIRST, EXAMPLE, LAST, audit_rows, index, VARS, DIR

audit = pd.read_csv(DIR / "audit.csv", float_precision="round_trip")
expect = json.loads((ROOT / "research/peak_results.json").read_bytes())
script = """
import fs from "node:fs";
import {estimateAtStation,predictHour} from "./src/hourly.js";
const {model} = JSON.parse(fs.readFileSync("public/station.json"));
const {model:base}=JSON.parse(fs.readFileSync("public/hourly.json"));
const sites=JSON.parse(fs.readFileSync(0,"utf8"));
const result=[];
for(const [site,{files,cases}] of Object.entries(sites)){
  const history=new Map(Object.entries(files));
  for(const x of cases){
    const value = estimateAtStation(model,site,x,history);
    const p=value??predictHour(base,x.stamp,x.inputs);
    result.push([site,x.stamp,p.estimate,value?.sources.length??0]);
  }
}
process.stdout.write(JSON.stringify(result));
"""
payload = {}
for sites, start in [(FRESH, FIRST), ({EXAMPLE: "Guwahati"}, LAST)]:
    release = {s: index(s) for s in sites}
    for r in audit_rows(sites):
        site, stamp = str(r["site"]), r["stamp"]
        day = stamp[:10]
        p = payload.setdefault(site, dict(files={}, cases=[]))

        published = (
            release[int(site)][date.fromisoformat(day)][1].isoformat() + "+05:30"
        )
        p["files"].setdefault(day, dict(site=site, published=published, rows=[]))[
            "rows"
        ].append(
            dict(stamp=stamp, pm10=r["pm10"], co=r["carbon_monoxide"], actual=r["pm25"])
        )
        if day >= str(start):
            p["cases"].append(dict(stamp=stamp, inputs={k: r[k] for k in VARS}))
result = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", script],
        input=json.dumps(payload).encode(),
        cwd=ROOT / "frontend",
    )
)
got = {(int(site), stamp): (p, n) for site, stamp, p, n in result}
assert len(got) == len(audit) + expect["diagnostic"]["n"] == len(result)
from src.estimate import score

regional = json.loads((ROOT / "frontend/public/hourly.json").read_bytes())["model"]
for row in audit.itertuples():
    val, days = got[row.site, row.stamp]
    assert days == (row.days if row.days >= 2 else 0)
    expected = (
        row.Station
        if days
        else score(regional, [getattr(row, k) for k in regional["order"]])
    )
    assert val == expected
assert (
    got[EXAMPLE, expect["diagnostic"]["last"]["stamp"]][0]
    == expect["diagnostic"]["last"]["Station"]
)
print(
    len(audit),
    "JS predictions including fallbacks matched Python exactly; Guwahati",
    got[EXAMPLE, expect["diagnostic"]["last"]["stamp"]],
)
