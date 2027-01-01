import test from "node:test";
import assert from "node:assert/strict";
import { satelliteAt } from "../src/satellite.js";
const stamp = "2026-12-27T15:00";
const t = Date.parse(stamp + ":00+05:30") / 1000;
const point = { lat: 26.05, lon: 91.05 };
const i = 200 * 330 + 250;
const pass = [
  "key",
  t - 3600,
  t,
  [
    [i, 10, 0.2],
    [i + 1, 30, 0.6],
    [i + 4, 40, 3],
    [i, 4, 3],
    [i, 8, -1],
  ],
];
const read = (passes, now = t) =>
  satelliteAt({ asOf: t, passes }, point, stamp, now * 1000);
test("uses only the most recent local pass, weighted by good pixels", () => {
  assert.deepEqual(read([pass, ["old", t - 8200, t - 7000, [[i, 30, 2]]]]), {
    end: t - 3600,
    aod: 0.5,
    count: 40,
  });
});
test("future, stale, absent and malformed satellite records are withheld", () => {
  assert.equal(read([pass], t + 86400), null);
  assert.equal(read([pass], t - 1), null);
  assert.equal(read([null, {}, ["bad", t - 1, t + 1, pass[3]]]), null);
  assert.equal(read([]), null);
  assert.equal(
    satelliteAt(
      { asOf: t + 200, passes: [["late", t - 1, t + 1, pass[3]]] },
      point,
      stamp,
      (t + 200) * 1000,
    ),
    null,
  );
});
