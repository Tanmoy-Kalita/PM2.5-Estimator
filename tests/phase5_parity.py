"""Raw historical feeds through the released browser routing and tree evaluator."""

import json, subprocess
import pandas as pd
import numpy as np
from phase5_data import START, V, archive
from download import ROOT

script = """
import fs from "node:fs";
import {gunzipSync} from "node:zlib";
import {weatherAt,parseWeather} from "./src/weather.js";
import {extended,gridAt} from "./src/phase5.js";
import {scoreSnapshot} from "./src/hourly.js";
const bytes=gunzipSync(fs.readFileSync('public/context.bin.gz'));
const read=k=>JSON.parse(fs.readFileSync("public/"+k+".json"));
const m={...read('hourly').model,enhanced:read('weather').model,extreme:{...read('extreme'),phase5:read('phase5')}};
const out=[];
for(const {point,air,met,times} of JSON.parse(fs.readFileSync(0,"utf8"))){
 const weather=parseWeather(met),h=air.hourly,cell=gridAt(bytes,point);
 const grid=new Map(h.time.map((t,i)=>[t,{inputs:Object.fromEntries(Object.keys(h).filter(k=>k!=='time').map(k=>[k,h[k][i]]))}]));
 for(const stamp of times) {
 const row={stamp,inputs:grid.get(stamp).inputs,weather:weatherAt(point,stamp,grid,weather),extended:extended(stamp,weather,cell)};
 const r=scoreSnapshot(m,row);
 out.push([r.estimate,r.lower,r.upper,r.peakFlag??(r.estimate>100),!!row.extended]);
 }
}
process.stdout.write(JSON.stringify(out))
"""
d = pd.read_csv(V / "scored.csv", float_precision="round_trip")
parts = []
for s, g in d.groupby("site", sort=False):
    parts.append(
        dict(
            point=archive.POINTS[str(s)],
            air=json.loads((V / f"{s}-{START}-air.json").read_bytes()),
            met=json.loads((V / f"{s}-{START}-met.json").read_bytes()),
            times=g.stamp.tolist(),
        )
    )
result = subprocess.check_output(
    ["node", "--input-type=module", "-e", script],
    cwd=ROOT / "frontend",
    input=json.dumps(parts).encode(),
)
y, lo, hi, alarm, valid = np.array(json.loads(result)).T
bundle = json.loads((ROOT / "frontend/public/phase5.json").read_bytes())
assert np.array_equal(valid, d.usable)
np.testing.assert_allclose(y, d.served, rtol=0, atol=1e-7)
assert np.array_equal((lo <= d.pm25) & (d.pm25 <= hi), d.coverage)
assert np.array_equal(alarm, d.alarm if bundle["flag"] else d.served > 100)
print(
    len(y),
    "raw browser replays matched release scores, alarm status, fallbacks and coverage",
)
