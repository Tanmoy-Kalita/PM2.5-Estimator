// Run with node from the project root after regenerating the daily caches.
import { readFileSync, writeFileSync } from "node:fs";
import { otherBatch, localColumns } from "../frontend/src/india.js";
import { parseCsv } from "../frontend/src/inference.js";
const read = (path) => readFileSync(path, "utf8");
const study = JSON.parse(read("frontend/public/study.json"));
const report = {};
for (const [name, path] of [
  ["development", ".chat-context/study/india.csv"],
  ["external", ".chat-context/study/external.csv"],
  ["pune", "research/daily.csv"],
]) {
  const { header, rows } = parseCsv(read(path));
  const get = (row, key) => row[header.indexOf(key)];
  const data = rows
    .filter((r) => name !== "development" || get(r, "held") === "0")
    .map((r) =>
      ["site", "date", "pm10", "pm25"].map((k) => get(r, k)).join(","),
    );
  const file = localColumns(
    parseCsv(["site,date,pm10,pm25", ...data].join("\n")),
  );
  const [a, b] = [false, true].map((adaptive) =>
    otherBatch(study, null, file, true, adaptive),
  );
  const days = a
    .map((r, i) => i)
    .filter((i) => a[i].result && b[i].result && a[i].reference != null);
  function stats(rows, ids) {
    if (!ids.length) return { n: 0 };
    const avg = (f) =>
      ids.reduce((s, i) => s + f(rows[i].result, rows[i].reference), 0) /
      ids.length;
    return {
      n: ids.length,
      mae: avg((r, y) => Math.abs(r.estimate - y)),
      rmse: Math.sqrt(avg((r, y) => (r.estimate - y) ** 2)),
      bias: avg((r, y) => r.estimate - y),
      coverage: avg((r, y) => Number(r.lower <= y && y <= r.upper)),
      width: avg((r) => r.upper - r.lower),
    };
  }
  report[name] = {
    stations: [...new Set(days.map((i) => a[i].site))],
    results: [a, b].map((rows) => ({
      eligible: rows.filter((r) => r.result && r.reference != null).length,
      all: stats(rows, days),
      high: stats(
        rows,
        days.filter((i) => a[i].reference > 60),
      ),
    })),
  };
  console.log(
    name,
    report[name].results.map((r) => [
      r.eligible,
      r.all.n,
      r.all.mae,
      r.high.mae,
      r.all.coverage,
    ]),
  );
}
writeFileSync(
  "research/file_results.json",
  JSON.stringify(report, null, 2) + "\n",
);
