import { ratioCheck } from "../src/station.js";
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { estimateAtStation } from "../src/hourly.js";
import { earlier, historyFeatures } from "../src/station.js";
const { model, results } = JSON.parse(
  readFileSync(new URL("../public/station.json", import.meta.url)),
);
test("flag nearly fixed relationships only with enough paired readings", () => {
  const rows = Array.from({ length: 15 }, (_, i) =>
    ["pm10", "pm25"].map((parameter) => ({
      parameter,
      datetime: "2026-12-28T" + String(i).padStart(2, "0") + ":00:00+05:30",
      units: "µg/m³",
      value: String((i + 10) * (parameter === "pm10" ? 1 : 0.56)),
      location_id: "a",
    })),
  ).flat();
  const flag = (r) => ratioCheck(r, "a", "2026-12-28");
  assert.equal(flag(rows).near, 15);
  assert.equal(flag(rows.slice(0, 20)), null);
  rows[1].value = "100";
  assert.equal(flag(rows), null);
});
const day = "2027-01-01",
  stamp = day + "T10:00";
const inputs = {
  pm10: 66.8,
  nitrogen_dioxide: 29,
  sulphur_dioxide: 9.5,
  carbon_monoxide: 875,
  ozone: 21,
  aerosol_optical_depth: 0.48,
  dust: 0,
};
function sample() {
  return new Map(
    [-4, 0, 1, 4, 8, 12, 16].map((n) => {
      const date = earlier(day, n);
      return [
        date,
        {
          site: "a",
          published: "2026-12-31T00:00:00Z",
          rows: Array.from({ length: 24 }, (_, i) => ({
            stamp: date + "T" + String(i).padStart(2, "0") + ":00",
            actual: 100 + n,
            pm10: 60,
            co: 500,
          })),
        },
      ];
    }),
  );
}
test("delayed profile excludes current answers, future files and other stations", () => {
  const files = sample(),
    run = () => estimateAtStation(model, "a", { stamp, inputs }, files);
  const a = run();
  assert.equal(a.profile, 110);
  assert.equal(a.sources.length, 4);
  for (const n of [-4, 0, 1])
    for (const row of files.get(earlier(day, n)).rows) row.actual = 910;
  assert.deepEqual(run(), a);
  files.get(earlier(day, 4)).published = "2027-01-01T04:30:01Z";
  assert.equal(run().sources.length, 3);
  files.get(earlier(day, 8)).site = "b";
  assert.equal(run().sources.length, 2);
  const last = files.get(earlier(day, 16));
  last.rows = last.rows.slice(0, 11);
  last.rows.push(last.rows[0]);
  assert.equal(run(), null);
  assert.equal(estimateAtStation(model, "a", null, files), null);
});
test("publication cutoff is inclusive at hour start and dates cross years", () => {
  const files = sample(),
    f = files.get("2026-12-28");
  f.published = "2027-01-01T04:30:00Z";
  assert.equal(historyFeatures("a", stamp, inputs, files).sources.length, 4);
  f.published = undefined;
  assert.equal(historyFeatures("a", stamp, inputs, files).sources.length, 3);
  assert.equal(model.name, "Residual");
  assert.equal(results.n, 7876);
  assert.deepEqual(results.lags, [4, 8, 12, 16]);
  assert.ok(results.gains.high.interval[0] > 0);
});
