import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  predictHour,
  istHour,
  fetchRegional,
  predictRegional,
  observedHours,
  compareHours,
  nearby,
  signals,
} from "../src/hourly.js";
const file = (k) =>
  JSON.parse(
    readFileSync(new URL("../public/" + k + ".json", import.meta.url)),
  );
const { model, results } = file("hourly");
const stations = file("monitors").stations;
const keys = Object.keys(signals);
const x = Object.fromEntries(
  keys.map((k, i) => [k, [120, 18, 12, 400, 43, 0.58, 15][i]]),
);
const when = "2026-09-15T13:00";
test("hourly model held out dates, cities and target channels", () => {
  assert.deepEqual(model.required, keys);
  assert.deepEqual(model.order, [
    ...keys,
    "hourSin",
    "hourCos",
    "monthSin",
    "monthCos",
  ]);
  assert.equal(results.folds.length, 5);
  for (const f of results.folds) {
    assert.ok(f.trainEnd < f.start && f.end < results.cutoff);
    assert.ok(!f.cities.some((c) => results.byCity[c]));
  }
  assert.ok(!results.cities.some((c) => results.byCity[c]));
  assert.equal(istHour(Date.parse("2026-11-11T18:30:00Z")), "2026-11-12T00:00");
  assert.ok(predictHour(model, when, x).estimate >= 0);
  assert.throws(() => predictHour(model, when, { ...x, pm25: 9 }));
  for (const pm10 of [undefined, null, NaN, Infinity, -1, 1e308])
    assert.throws(() => predictHour(model, when, { ...x, pm10 }));
  assert.throws(() => predictHour(model, "2026-02-30T13:00", x));
  assert.throws(() => predictHour(model, "2026-09-15T13:30", x));
  assert.ok(nearby(stations, { lat: 26.18, lon: 91.74 }).length > 1);
  assert.equal(nearby(stations, { lat: 34.16, lon: 77.58 }).length, 0);
});
test("provider PM2.5 cannot affect predictions, and missing signals never become zero", async (t) => {
  const stamp = istHour();
  const h = {
    time: [stamp],
    ...Object.fromEntries(keys.map((k) => [k, [x[k]]])),
  };
  const u = Object.fromEntries(
    keys.map((k) => [k, k === "aerosol_optical_depth" ? "" : "μg/m³"]),
  );
  let source;
  t.mock.method(globalThis, "fetch", async (url) => {
    source = url;
    return {
      ok: true,
      json: async () => ({
        utc_offset_seconds: 19800,
        hourly: h,
        hourly_units: u,
      }),
    };
  });
  const run = async () => {
    const input = await fetchRegional(
      { lat: 15, lon: 76, name: "Point" },
      undefined,
      stations,
    );
    assert.equal(input.result, undefined);
    return predictRegional(model, input);
  };
  const a = await run();
  assert.equal(a.mean, null);
  assert.deepEqual(new URL(source).searchParams.get("hourly").split(","), keys);
  assert.ok(!source.includes("pm2_5"));
  h.pm2_5 = [7000];
  assert.deepEqual((await run()).result, a.result);
  h.pm10 = [null];
  await assert.rejects(run, /unavailable/);
  h.pm10 = [90];
  u.pm10 = "mg/m³";
  await assert.rejects(run, /invalid/);
  u.pm10 = "µg/m³";
  h.time = ["2001-01-01T02:00"];
  await assert.rejects(run, /unavailable/);
});
test("exclusive end timestamps, units, coordinates, duplicates and missing-hour alignment", () => {
  const day = when.slice(0, 10);
  const samples = [
    "00:00",
    "13:15",
    "13:30",
    "13:45",
    "14:00",
    "14:15",
    "14:30",
  ].map((t, i) => ({
    datetime: day + "T" + t + ":00+05:30",
    parameter: "pm25",
    location_id: "123",
    lat: "26",
    lon: "84",
    units: "µg/m³",
    value: String(i * 10),
  }));
  const observed = (r) => observedHours(r, "123", day).observations;
  const ref = observed(samples);
  assert.deepEqual(ref, [{ stamp: when, count: 4, actual: 25 }]);
  assert.deepEqual(observed([...samples, ...samples]), ref);
  assert.equal(observed(samples.slice(0, 3)).length, 0);
  for (const v of [
    { units: "ppm" },
    { location_id: "12" },
    { parameter: "pm10" },
    { value: "7" },
    { value: "NaN" },
  ])
    assert.equal(observed(samples.map((r) => ({ ...r, ...v }))).length, 0);
  assert.equal(compareHours(ref, new Map()), null);
  const check = compareHours(
    ref,
    new Map([[when, { result: { estimate: 15 } }]]),
  );
  assert.equal(check.mae, 10);
  assert.equal(check.pairs[0].error, 10);
});

test("release metrics and chronology agree with independent geographic audit", () => {
  assert.equal(results.stats[results.chosen].peakTest, results.high.mae);
  assert.equal(results.stats[results.chosen].test.n, 5759);
  assert.ok(model.radius > 0);
  assert.ok(results.peakCoverage < results.coverage);
  for (const f of results.folds)
    assert.ok(f.lastRelease.slice(0, 10) < f.start);
});
