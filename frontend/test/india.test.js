import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseCsv } from "../src/inference.js";
import { otherBatch, localColumns, places } from "../src/india.js";
import { nearby, fetchRegional } from "../src/hourly.js";
const data = (name) =>
  JSON.parse(
    readFileSync(new URL("../public/" + name + ".json", import.meta.url)),
  );
const s = data("study"),
  i = data("india");
const batch = (csv, local = false) =>
  otherBatch(s, i, localColumns(parseCsv(csv)), local);
test("unseen site, no PM2.5 target and range checks", () => {
  const a = "station,date,pm10,pm25\nChuru,2026-10-01,99,";
  const r = batch(a)[0].result;
  assert.equal(r.model, "india");
  assert.deepEqual(batch(a + "156")[0].result, r);
  assert.ok(r.lower <= r.estimate && r.estimate <= r.upper);
  for (const v of ["-1", "501", "NaN", "Inf", ""])
    assert.ok(batch("date,pm10\n2025-03-01," + v)[0].error);
  assert.ok(batch("date,pm10\n2025-02-29,44")[0].error);
  const m = localColumns(
    parseCsv("date,PM2.5 measured,pm25\n2026-02-01,30,90"),
  );
  m.map.pm10 = 1;
  assert.throws(() => otherBatch(s, i, m, true), /AQI/);
  assert.equal(i.model.sites.length, 0);
  for (const fold of i.results.folds) {
    assert.ok(fold.trainEnd < fold.start && fold.end < i.results.cutoff);
    assert.ok(
      !fold.cities.some(
        (c) => i.results.byCity[c] || i.results.external.byCity[c],
      ),
    );
  }
});
const header = "site,date,no2,pm25\n";
const rows = Array.from({ length: 100 }, (_, j) => {
  const v = 10 + ((j * 7) % 80);
  return (
    "Test," +
    new Date(Date.UTC(2026, 0, j + 1)).toISOString().slice(0, 10) +
    "," +
    v +
    "," +
    2 * v
  );
});
test("private predictions use strictly prior dates at one station", () => {
  const run = (rs) => batch(header + rs.join("\n"), true);
  const base = run(rows);
  assert.ok(base[59].error);
  assert.equal(base[60].result.model, "local");
  assert.equal(base[60].result.n, 60);
  const target = base[70].result;
  const changed = rows.map((r, j) => (j < 70 ? r : r.replace(/,\d+$/, ",999")));
  assert.deepEqual(run(changed)[70].result, target);
  assert.deepEqual(run([...rows].reverse())[29].result, target);
  assert.deepEqual(
    run(rows.concat(rows.map((r) => r.replace("Test", "Neighbour"))))[70]
      .result,
    target,
  );
  assert.equal(
    run(rows.concat(rows[75])).at(-1).error,
    "Duplicate station and date.",
  );
  assert.ok(run(rows.map((r) => r.replace(/,\d+$/, ",50")))[90].error);
  assert.ok(run(rows.map((r) => r.replace(/,\d+$/, ",")))[90].error);
});
test("India coordinate and feed checks", async (t) => {
  assert.deepEqual((await places("19.08,72.88"))[0].lat, 19.08);
  await assert.rejects(places("0,0"));
  assert.equal(
    nearby(i.stations, { lat: 26.18, lon: 91.74 })[0].city,
    "Guwahati",
  );
  assert.equal(nearby(i.stations, { lat: 10, lon: 92 })[0], undefined);
  t.mock.method(globalThis, "fetch", async () => ({
    ok: true,
    json: async () => ({
      utc_offset_seconds: 19800,
      current_units: { pm2_5: "µg/m³" },
      current: { time: "2020-02-20T01:30", pm2_5: 60 },
    }),
  }));
  await assert.rejects(fetchRegional({ lat: 26, lon: 91 }), /invalid/);
});

test("private intervals use strictly prior residuals and reject an exact target alias", () => {
  const prev = batch(header + rows.join("\n"), true);
  for (const { result: r } of prev.slice(60)) {
    assert.ok(r.lower <= r.estimate && r.estimate <= r.upper);
    assert.ok([1, 10].includes(r.penalty));
    assert.deepEqual(r.linked, ["no2"]);
  }
  const copies = rows.map((x) => {
    const v = x.split(",");
    v[2] = v[3];
    return v.join(",");
  });
  assert.match(
    batch(header + copies.join("\n"), true)[60].error,
    /duplicate column/,
  );
});
