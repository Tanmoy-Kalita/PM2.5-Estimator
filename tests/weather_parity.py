"""Replay real CAMS/GFS series in JS and independently check against the frozen Python export."""

from pathlib import Path
import sys, json, subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "research")]
from weather_holdout import SITES
from weather_data import W, POINTS
from weather_features import STATIONS, grid, CUTOFF, LAST, timedelta
from live_data import VARS

script = """
import fs from "node:fs";
import {parseWeather,weatherAt} from "./src/weather.js";
import {scoreSnapshot} from "./src/hourly.js";
const read=k=>JSON.parse(fs.readFileSync("public/"+k+".json"));
const {model}=read("hourly");
model.enhanced=read("weather").model;
const out=[];
for(const {point,met,grid,stamps} of JSON.parse(fs.readFileSync(0,"utf8"))){
 const weather=parseWeather(met);
 const air=new Map(Object.entries(grid).map(([stamp,inputs])=>[stamp,{inputs}]));
 for(const stamp of stamps){
   const row={stamp,inputs:air.get(stamp).inputs,weather:weatherAt(point,stamp,air,weather)};
   const r=scoreSnapshot(model,row);
   out.push([r.estimate,r.model==="weather",r.lower,r.upper]);
 }
}
process.stdout.write(JSON.stringify(out));
"""
test = pd.read_csv(W / "test.csv", float_precision="round_trip")
days = [CUTOFF + timedelta(days=i) for i in range(0, (LAST - CUTOFF).days, 4)]
payload = []
for site, rows in test.groupby("site", sort=False):
    assert site in SITES
    point = POINTS[str(site)]
    STATIONS[str(site)] = point
    air = {
        k: dict(zip(VARS, v))
        for k, v in grid(site, days).items()
        if all(i is not None and i >= 0 for i in v[:-1])
    }
    payload.append(
        dict(
            point=point,
            met=json.loads((W / f"{site}.json").read_bytes()),
            grid=air,
            stamps=rows.stamp.tolist(),
        )
    )
out = json.loads(
    subprocess.check_output(
        ["node", "--input-type=module", "-e", script],
        input=json.dumps(payload).encode(),
        cwd=ROOT / "frontend",
    )
)
y, used, lo, hi = np.array(out).T
assert np.array_equal(used, test.complete)
np.testing.assert_allclose(y, test.Station, atol=1e-7, rtol=0)
assert np.array_equal((lo <= test.pm25) & (test.pm25 <= hi), test.coverage)
print(
    f"{len(y)} checks including {int(len(y)-used.sum())} fallbacks and all interval flags passed."
)
