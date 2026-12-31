import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  runFor,
  breakdown,
  inspectTree,
  benchmark,
  timing,
} from "../src/computation.js";
import { estimate, liveGrid } from "../src/inference.js";
import { predictRegional } from "../src/hourly.js";
import { corrected } from "../src/station.js";
import { otherBatch } from "../src/india.js";
const read = (name) =>
  JSON.parse(
    readFileSync(new URL("../public/" + name + ".json", import.meta.url)),
  );
const study = read("study");
function verify(result) {
  const run = runFor(result);
  assert.ok(run.elapsed >= 0 && Number.isFinite(run.elapsed));
  const { start, change } = breakdown(run);
  assert.ok(Math.abs(Math.max(0, start + change) - result.estimate) < 1e-9);
  assert.equal(JSON.stringify(result).includes("elapsed"), false);
  if (run.model) {
    let total = run.model.bias;
    for (let i = 0; i < run.model.trees.length; i++) {
      const leaf = inspectTree(run, i);
      for (const s of leaf.steps) {
        assert.equal(s.value, Math.fround(run.x[s.i]));
        assert.equal(s.left, s.value <= s.threshold);
      }
      total += leaf.change;
    }
    assert.equal(Math.max(0, total), result.estimate);
  }
}

test("fetching Pune data never evaluates a model", async (t) => {
  const hourly = {},
    hourly_units = {};
  const d = new Date(Date.now() + 19800000 - 86400000)
    .toISOString()
    .slice(0, 10);
  hourly.time = Array.from(
    { length: 24 },
    (_, i) => d + "T" + String(i).padStart(2, "0") + ":00",
  );
  for (const k of [
    "pm10",
    "nitrogen_dioxide",
    "ozone",
    "carbon_monoxide",
    "pm2_5",
  ]) {
    hourly[k] = Array(24).fill(5);
    hourly_units[k] = "µg/m³";
  }
  t.mock.method(globalThis, "fetch", async () => ({
    ok: true,
    json: async () => ({ utc_offset_seconds: 19800, hourly, hourly_units }),
  }));
  const row = await liveGrid(
    { gridKeys: study.gridKeys },
    study.samples[0].site,
  );
  assert.equal(row.result, undefined);
  verify(estimate(study, row.site, row.date, row.inputs, "grid"));
});
test("regional snapshot is immutable under manual edits and all tree paths sum to the answer", () => {
  const model = read("hourly").model;
  const inputs = Object.fromEntries(
    model.required.map((k) => [k, k === "aerosol_optical_depth" ? 0.45 : 18]),
  );
  const row = {
    stamp: "2026-11-22T10:00",
    inputs: Object.freeze(inputs),
    candidates: [{}],
    yesterday: [],
  };
  const a = predictRegional(model, row),
    b = predictRegional(model, row, { ...inputs, pm10: 450 });
  assert.equal(b.scenario, true);
  assert.equal(b.values, null);
  assert.deepEqual(b.candidates, []);
  assert.notEqual(a.result.estimate, b.result.estimate);
  assert.equal(row.inputs.pm10, 18);
  assert.deepEqual(a, predictRegional(model, row));
  verify(a.result);
  verify(b.result);
  const m = read("station").model;
  verify(
    corrected(m, Object.fromEntries(m.order.map((k) => [k, 1])), {
      values: { profile: 110 },
      sources: ["2026-11-14", "2026-11-18"],
    }),
  );
  for (const row of study.samples) {
    const { date, site, pm25, ...v } = row;
    verify(estimate(study, site, date, v));
  }
});
test("the clock fallback reports a measured mean only for unresolved tree runs", () => {
  const run = { model: { bias: 3, trees: [1, -0.25] }, x: [], elapsed: 0 };
  const times = [10, 11];
  assert.deepEqual(
    benchmark(run, () => times.shift()),
    { count: 512, mean: 1 / 512 },
  );
  assert.equal(timing(benchmark(run, () => 0).mean), "Below timer resolution");
  assert.equal(benchmark({ ...run, elapsed: 0.1 }), null);
  assert.equal(timing(0.002), "2.00 µs");
});
test("private ridge contributions use the earlier mean and reconcile to the estimated value", () => {
  const rows = Array.from({ length: 80 }, (_, i) => {
    const pm = 20 + ((37 * i) % 150);
    return [
      new Date(Date.UTC(2026, 5, 1 + i)).toISOString().slice(0, 10),
      String(pm),
      String(pm * 0.4),
    ];
  });
  const out = otherBatch(
    study,
    null,
    {
      header: ["date", "pm10", "pm25"],
      map: { site: -1, date: 0, pm10: 1, pm25: 2 },
      rows,
    },
    true,
  );
  assert.equal(out.filter((r) => r.result).length, 20);
  for (const row of out.slice(60)) verify(row.result);
});
