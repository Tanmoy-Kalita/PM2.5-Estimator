"""Replay every release hour with the browser's raw data transformations."""

import json, subprocess
import pandas as pd
import numpy as np
from extreme_data import D, CUT, POINTS
from download import ROOT

script = """
import fs from "node:fs";
import {gunzipSync} from "node:zlib";
import {weatherAt,parseWeather} from "./src/weather.js";
import {landAt} from "./src/extreme.js";
import {scoreSnapshot} from "./src/hourly.js";
const land=gunzipSync(fs.readFileSync('public/land.bin.gz'));
const read=k=>JSON.parse(fs.readFileSync("public/"+k+".json"));
const m={...read('hourly').model,enhanced:read('weather').model,extreme:read('extreme')};
const out=[];
for (const {point,air,met,times} of JSON.parse(fs.readFileSync(0,"utf8"))) {
 const weather=parseWeather(met),h=air.hourly;
 const grid=new Map(h.time.map((t,i)=>[t,{inputs:Object.fromEntries(Object.keys(h).filter(k=>k!=='time').map(k=>[k,h[k][i]]))}]));
 for(const stamp of times) {
 const row={stamp,inputs:grid.get(stamp).inputs,weather:{...weatherAt(point,stamp,grid,weather),...landAt(land,point)}};
 const r=scoreSnapshot(m,row);
 out.push([r.estimate,r.reference??-1,r.lower,r.upper]);
 }
}
process.stdout.write(JSON.stringify(out))
"""
d = pd.read_csv(D / "scored.csv", float_precision="round_trip")
parts = []
for site, g in d.groupby("site", sort=False):
    parts.append(
        dict(
            point=POINTS[str(site)],
            air=json.loads((D / f"{site}-{CUT}-air.json").read_bytes()),
            met=json.loads((D / f"{site}-{CUT}-met.json").read_bytes()),
            times=g.stamp.tolist(),
        )
    )
result = subprocess.check_output(
    ["node", "--input-type=module", "-e", script],
    cwd=ROOT / "frontend",
    input=json.dumps(parts).encode(),
)
y, p, lo, hi = np.array(json.loads(result)).T
deployed = json.loads((ROOT / "frontend/public/extreme.json").read_bytes())
np.testing.assert_allclose(
    y, d.Station if deployed["model"] else d.Regional, rtol=0, atol=1e-7
)
np.testing.assert_allclose(
    p, d.Regional if deployed["model"] else -1, rtol=0, atol=1e-7
)
assert np.array_equal((lo <= d.pm25) & (d.pm25 <= hi), d.coverage)
print(len(y), "browser predictions, reference predictions and coverage checks matched")
