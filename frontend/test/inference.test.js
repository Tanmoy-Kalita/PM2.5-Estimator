import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  estimate,
  parseCsv,
  batch,
  fromArchive,
  band,
} from "../src/inference.js";
const study = JSON.parse(
  readFileSync(new URL("../public/study.json", import.meta.url)),
);
const s = study.samples[0];
const fields = Object.fromEntries(study.keys.map((k) => [k, s[k]]));
const run = (inputs) => estimate(study, s.site, s.date, inputs);
test("portable bundle and region", () => {
  assert.equal(study.schema, 1);
  assert.ok(Math.abs(run(fields).estimate - 39.678891109538945) < 1e-8);
  assert.equal(run({ pm10: 0 }).model, "particle");
  assert.equal(run({ ...fields, pm10: "" }).model, "gas");
  assert.deepEqual(run({ pm10: 0 }).outside, ["pm10"]);
  for (const invalid of [
    null,
    undefined,
    "",
    NaN,
    Infinity,
    -1,
    501,
    true,
    "0xff",
    "1e880",
  ])
    assert.throws(() => run({ pm10: invalid }));
  for (const date of ["2025-02-29", "2026-13-01", "2026/02/02", "2099-01-01"])
    assert.throws(() => estimate(study, s.site, date, fields));
  assert.throws(() => estimate(study, "Delhi", s.date, fields));
  assert.throws(() => run({ ...fields, pm25: 1 }));
  assert.deepEqual(
    [0, 30.49, 30.5, 61, 91, 121, 251].map(band),
    [0, 0, 1, 2, 3, 4, 5],
  );
});
test("CSV does not learn from the answer", () => {
  const predict = (t) => batch(study, parseCsv(t), s.site);
  const csv = "pm10,date\n123,2026-01-05";
  for (const x of ["", "0", "123", "NaN"]) {
    const a = predict("pm25,date,PM10 (µg/m³)\n" + x + ",2026-01-05,123")[0];
    assert.deepEqual(a.result, predict(csv)[0].result);
  }
  const rows = predict(csv + "\n-1,2026-02-05\n56,2026-01-05");
  assert.ok(rows[0].result && rows[1].error && rows[2].error);
  for (const text of [
    "date,pm10,PM10\na,b,c",
    "bad",
    "a,b\n1",
    "pm10,date\n" + "10,2026-01-01\n".repeat(10001),
  ])
    assert.throws(() => predict(text));
  for (const name of ["pm25", "AQI", "PM10 (mg/m³)"]) {
    const data = parseCsv("Date," + name + "\n2026-01-01,45");
    data.map.pm25 = -1;
    data.map.pm10 = 1;
    assert.throws(() => batch(study, data, s.site));
  }
});
test("use distinct hours and reject wrong units and stuck values", () => {
  const rows = Array.from({ length: 18 }, (_, i) => ({
    location_id: s.site,
    datetime: s.date + "T" + String(i).padStart(2, "0") + ":15:00+05:30",
    parameter: "pm10",
    units: "µg/m³",
    value: String(i + 1),
  }));
  const daily = (r) => fromArchive(r, s.site, s.date);
  assert.deepEqual(daily([...rows, ...rows]), { pm10: 9.5 });
  assert.deepEqual(daily(rows.slice(1)), {});
  assert.deepEqual(daily(rows.map((r) => ({ ...r, units: "ppb" }))), {});
  assert.deepEqual(daily(rows.map((r) => ({ ...r, value: "10" }))), {});
});
