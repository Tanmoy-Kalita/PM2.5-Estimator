import test from "node:test";
import assert from "node:assert/strict";
import {
  fireContext,
  coolSeason,
  comparisonLabel,
  landAt,
} from "../src/extreme.js";
test("Only show fresh, past thermal observations within the search radius", () => {
  const data = {
      asOf: 100000,
      points: [
        [27, 78, 99999],
        [12, 78, 99980],
      ],
    },
    point = { lat: 27, lon: 78 };
  assert.equal(fireContext(data, point, 100000000).count, 1);
  assert.equal(fireContext(data, point, 150000000), null);
  assert.equal(fireContext(data, point, 99998000), null);
  assert.equal(fireContext(null, point), null);
  assert.equal(
    fireContext({ ...data, points: [[27, 78, 100001]] }, point, 100000000),
    null,
  );
});
test("Location sampling respects bounds and takes nine cells", () => {
  const a = new Uint8Array(825 * 825 * 4).fill(2);
  assert.equal(landAt(a, { lat: 25, lon: 90 }).population, 18);
  assert.equal(landAt(a, { lat: 39, lon: 90 }), null);
  assert.equal(landAt(null, {}), null);
});
test("Only use seasonal models within the tested months", () => {
  for (let m = 1; m <= 12; m++)
    assert.equal(
      coolSeason("2026-" + String(m).padStart(2, "0") + "-01"),
      [10, 11, 12, 1].includes(m),
    );
});
test("Model agreement uses unrounded estimates and a strict threshold", () => {
  assert.equal(comparisonLabel(100, 99), "Neither estimate exceeds 100");
  assert.equal(comparisonLabel(101, 99), "Models disagree at 100");
  assert.equal(comparisonLabel(90, 100.01), "Models disagree at 100");
  assert.equal(comparisonLabel(101, 106), "Both estimates exceed 100");
});
