import test from "node:test";
import assert from "node:assert/strict";
import { gridAt, extended, detectPeak } from "../src/phase5.js";
test("Geographic priors require an in-bounds populated cell", () => {
  const a = new Uint8Array(330 * 330 * 27);
  assert.equal(gridAt(a, { lat: 22, lon: 82 }), null);
  a.fill(1);
  assert.equal(gridAt(a, { lat: 22, lon: 82 }).length, 27);
  assert.equal(gridAt(a, { lat: 22, lon: 99 }), null);
  assert.equal(gridAt(null, { lat: 22, lon: 82 }), null);
});
test("No future weather in 24-hour exposure or monthly lookup", () => {
  const m = new Map();
  const cell = Array.from({ length: 27 }, (_, i) => i);
  for (let i = 0; i < 24; i++)
    m.set("2026-12-01T" + String(i).padStart(2, "0") + ":00", {
      temperature_2m: i,
      temperature_80m: 10,
      wind_speed_10m: 3,
      precipitation: 1,
      surface_pressure: 900 + i,
      boundary_layer_height: 100,
      relative_humidity_2m: 70,
    });
  const stamp = "2026-12-01T23:00",
    x = extended(stamp, m, cell);
  assert.equal(x.invertedHours, 10);
  assert.equal(x.rain24, 24);
  assert.equal(x.tempSwing, 23);
  assert.equal(x.pressureTrend, 12);
  assert.equal(x.extremeFrequency, 24);
  assert.equal(x.monthBackground, 12);
  m.set("2026-12-02T00:00", { temperature_2m: 80 });
  assert.deepEqual(extended(stamp, m, cell), x);
  m.delete("2026-12-01T00:00");
  assert.equal(extended(stamp, m, cell), null);
});
test("Detector uses signed scores and strict threshold", () => {
  const model = { order: ["a"], bias: -1, trees: [[0, 1, -1, 2]], cut: -2 };
  assert.equal(detectPeak(model, { a: 1 }), false);
  assert.equal(detectPeak(model, { a: 2 }), true);
  assert.equal(detectPeak(model, {}), null);
  assert.equal(detectPeak(null, {}), null);
});
