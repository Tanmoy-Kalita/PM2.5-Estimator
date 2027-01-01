import { test } from "node:test";
import assert from "node:assert/strict";
import { parseWeather, weatherFields, weatherAt } from "../src/weather.js";

const stamp = "2026-10-06T03:00";
const point = { lat: 23, lon: 88 };
const times = Array.from({ length: 27 }, (_, i) =>
  new Date(Date.parse(stamp + "Z") + (i - 24) * 3600000)
    .toISOString()
    .slice(0, 16),
);
const data = {
  utc_offset_seconds: 19800,
  elevation: 210,
  hourly_units: Object.fromEntries(
    Object.entries(weatherFields).map(([k, v]) => [k, v[1]]),
  ),
  hourly: {
    time: times,
    ...Object.fromEntries(
      Object.keys(weatherFields).map((k, i) => [
        k,
        times.map(() => [400, 18, 90, 60, 19, 1, 1000, 21][i]),
      ]),
    ),
  },
};
const atmosphere = () =>
  new Map(
    times.map((t, i) => [
      t,
      { inputs: { pm10: i + 1, carbon_monoxide: 300 + i, dust: 2 } },
    ]),
  );
test("station-free features use trailing hours across midnight and exclude future values", () => {
  const air = atmosphere(),
    met = parseWeather(data);
  const x = weatherAt(point, stamp, air, met);
  assert.equal(x.inversion, 2);
  assert.equal(x.windEast, -18);
  assert.equal(x.ventilation, 2000);
  assert.equal(x.rain6, 6);
  assert.equal(x.pmMean24, 13.5);
  assert.equal(x.pmTrend6, 6);
  assert.equal(x.pmTrend24, 24);
  assert.equal(x.dustAdjusted, 23);
  air.get(times[25]).inputs.pm10 = 999;
  met.get(times[25]).precipitation = 100;
  assert.deepEqual(weatherAt(point, stamp, air, met), x);
  air.delete(times[0]);
  assert.equal(weatherAt(point, stamp, air, met), null);
});
test("weather rejects shifted time zones, duplicates, invalid units and silent zeros", () => {
  assert.throws(() => parseWeather({ ...data, utc_offset_seconds: 0 }));
  assert.throws(() =>
    parseWeather({
      ...data,
      hourly_units: { ...data.hourly_units, temperature_2m: "K" },
    }),
  );
  const v = structuredClone(data);
  v.hourly.time[0] = times[1];
  assert.throws(() => parseWeather(v));
  for (const key of Object.keys(weatherFields)) {
    const bad = structuredClone(data);
    bad.hourly[key][24] = null;
    assert.equal(
      weatherAt(point, stamp, atmosphere(), parseWeather(bad)),
      null,
    );
  }
});
