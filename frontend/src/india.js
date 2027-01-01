import { remember } from "./computation.js";
import {
  dayAgo,
  get,
  number,
  score,
  unit,
  normalized,
  validateMappings,
} from "./inference.js";
const fail = (s) => {
  throw Error(s);
};
const finiteMass = (v) => Number.isFinite(v) && v >= 0 && v <= 2000;
export async function places(query, signal) {
  const q = query.trim();
  if (q.length < 2) fail("Enter an Indian city, town or latitude, longitude.");
  if (/^[+\-\d.,\s]+$/.test(q) && q.includes(",")) {
    const nums = q.split(",").map(number);
    if (
      nums.length !== 2 ||
      nums[0] < 6 ||
      nums[0] > 38 ||
      nums[1] < 68 ||
      nums[1] > 98
    )
      fail(
        "Enter latitude, longitude in the India region. For example, 26.18, 91.74.",
      );
    return [
      {
        name: nums.map((n) => n.toFixed(4) + "°").join(", "),
        lat: nums[0],
        lon: nums[1],
      },
    ];
  }
  const params = new URLSearchParams({
    name: q,
    countryCode: "IN",
    language: "en",
    count: 8,
    format: "json",
  });
  const data = await (
    await get(
      "https://geocoding-api.open-meteo.com/v1/search?" + params,
      signal,
    )
  ).json();
  const rows = (data.results || [])
    .filter(
      (p) =>
        p.country_code === "IN" &&
        p.name &&
        Number.isFinite(p.latitude) &&
        Number.isFinite(p.longitude),
    )
    .map((p) => ({
      name: [p.name, p.admin1].filter(Boolean).join(", "),
      lat: p.latitude,
      lon: p.longitude,
    }));
  if (!rows.length)
    fail("No matches in India. Try the nearest town or latitude, longitude.");
  return rows;
}
export const additional = {
  no2: ["NO₂", unit, 2000],
  so2: ["SO₂", unit, 5000],
  co: ["CO", unit, 100000],
  wind: ["Wind", "km/h", 400],
};
export function localColumns(file) {
  const map = { ...file.map };
  for (const k of Object.keys(additional))
    map[k] = file.header.findIndex((h) =>
      [
        k,
        k + "ugm3",
        ...(k === "wind" ? ["windspeed", "windspeedkmh"] : []),
      ].includes(normalized(h)),
    );
  return { ...file, map };
}
function phase(day) {
  const angle = ((+day.slice(5, 7) - 1) * Math.PI) / 6;
  return [Math.sin(angle), Math.cos(angle)];
}
export function transfer(bundle, date, pm10) {
  const [sine, cosine] = phase(date);
  return score(bundle.model, { pm10, sine, cosine }, "india");
}

// Expanding sufficient statistics per station. Never fit a transform using the
// current target, another station or a later row. Compare penalties prequentially.
function learner(size, adaptive) {
  const errors = [],
    copied = Array(size - 2).fill(true);
  let strongLoss = 0,
    weakLoss = 0;
  // Only absolute residuals from earlier predictions enter the empirical range.
  function insertError(value) {
    let lo = 0,
      hi = errors.length;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (errors[mid] < value) lo = mid + 1;
      else hi = mid;
    }
    errors.splice(lo, 0, value);
  }
  const means = new Float64Array(size + 1),
    cov = Array.from(means, () => new Float64Array(size + 1));
  const low = means.map(() => Infinity),
    high = means.map(() => -Infinity);
  let count = 0,
    loss = 0,
    baseline = 0;
  const predict = (x, penalty) => {
    const sd = means.map(
      (_, i) => Math.sqrt(Math.max(0, cov[i][i] / count)) || 1,
    );
    const matrix = Array.from(x, (_, i) =>
      Array.from(
        cov[i],
        (v, j) =>
          v / (sd[i] * (j === size ? 1 : sd[j])) + (i === j ? penalty : 0),
      ),
    );
    // Positive definite standardized normal equations.
    for (let i = 0; i < size; i++) {
      const diag = matrix[i][i];
      for (let k = i; k <= size; k++) matrix[i][k] /= diag;
      for (let j = 0; j < size; j++)
        if (i !== j) {
          const scale = matrix[j][i];
          for (let k = i; k <= size; k++) matrix[j][k] -= scale * matrix[i][k];
        }
    }
    const terms = x.map((v, i) => ((v - means[i]) / sd[i]) * matrix[i][size]);
    const start = means[size];
    return {
      estimate: Math.max(
        0,
        terms.reduce((a, v) => a + v, start),
      ),
      terms,
      start,
    };
  };
  return (row, keys) => {
    const x = [...keys.map((k) => row.inputs[k]), ...phase(row.date)];
    const y = row.reference,
      begin = performance.now(),
      strong = count >= 30 ? predict(x, 10) : null,
      weak = adaptive && strong ? predict(x, 1) : null,
      useWeak = weak && weakLoss < strongLoss * 0.98,
      run = useWeak ? weak : strong,
      elapsed = performance.now() - begin,
      p = run?.estimate ?? null;
    if (count < 60)
      row.error = "Needs 60 earlier labeled days (" + count + " available).";
    else if (copied.some(Boolean))
      row.error =
        "A predictor matches all earlier PM₂.₅ labels. Remove the duplicate column.";
    else if (loss >= baseline)
      row.error = "Local model did not beat this station’s historical mean.";
    else if (!finiteMass(p) || p > 1000)
      row.error = "Prediction outside numerical limits.";
    else {
      const width = errors[Math.ceil(0.9 * (errors.length + 1)) - 1] * (p + 15);
      row.result = {
        model: "local",
        penalty: useWeak ? 1 : 10,
        linked: keys.filter(
          (_, i) =>
            cov[i][i] > 0 &&
            cov[size][size] > 0 &&
            cov[i][size] ** 2 >= 0.9999 * cov[i][i] * cov[size][size],
        ),
        lower: Math.max(0, p - width),
        upper: p + width,
        estimate: p,
        outside: keys.filter((k, i) => x[i] < low[i] || x[i] > high[i]),
        n: count,
        mae: loss / (count - 30),
        baseline: baseline / (count - 30),
        unit,
      };
      remember(row.result, {
        ...run,
        elapsed,
        keys: [...keys, "sine", "cosine"],
      });
      row.note = [
        row.result.outside.length ? "Outside earlier feature range" : "",
        row.result.linked.length
          ? "Check possible target proxy: " + row.result.linked.join(", ")
          : "",
      ]
        .filter(Boolean)
        .join(". ");
    }
    if (y == null) return;
    keys.forEach((_, i) => {
      if (x[i] !== y) copied[i] = false;
    });
    if (p !== null) {
      insertError(Math.abs(p - y) / (p + 15));
      strongLoss += Math.abs(strong.estimate - y);
      if (weak) weakLoss += Math.abs(weak.estimate - y);
      loss += Math.abs(p - y);
      baseline += Math.abs(means[size] - y);
    }
    count++;
    const obs = [...x, y],
      delta = obs.map((v, i) => v - means[i]);
    obs.forEach((v, i) => {
      low[i] = Math.min(low[i], v);
      high[i] = Math.max(high[i], v);
      means[i] += delta[i] / count;
    });
    for (let i = 0; i <= size; i++)
      for (let j = 0; j <= size; j++)
        cov[i][j] += delta[i] * (obs[j] - means[j]);
  };
}
export function otherBatch(
  study,
  bundle,
  file,
  local = false,
  adaptive = true,
) {
  const { header, rows, map } = file;
  validateMappings(study, header, map, true);
  if (local && map.pm25 < 0)
    fail("Map measured PM₂.₅ for local training or choose the India model.");
  if (!local && map.pm10 < 0) fail("Map Date and PM₁₀ for the India model.");
  if (local && map.wind >= 0 && /m\/s|mph|m s-1/i.test(header[map.wind]))
    fail("Convert wind speed to km/h.");
  const keys = local
    ? [...study.keys, ...Object.keys(additional)].filter((k) => map[k] >= 0)
    : ["pm10"];
  if (!keys.length) fail("Map a measured predictor such as PM₁₀ or ozone.");
  const groups = new Map(),
    seen = new Set();
  const output = rows.map((cells, i) => {
    try {
      const read = (k) => cells[map[k]]?.trim() || "";
      const date = read("date"),
        site = map.site >= 0 ? read("site") : "My station";
      if (!site || site.length > 120) fail("Check station name.");
      if (
        !/^\d{4}-\d\d-\d\d$/.test(date) ||
        date.startsWith("0000") ||
        !Number.isFinite(Date.parse(date)) ||
        new Date(date).toISOString().slice(0, 10) !== date ||
        date > dayAgo()
      )
        fail("Use a completed date in YYYY-MM-DD.");
      const inputs = {};
      for (const k of keys) {
        if (!read(k)) fail("Missing " + k + ".");
        const v = number(read(k)),
          [lo, hi] = study.limits[k] || [0, additional[k][2]];
        if (v < lo || v > hi) fail(k + " outside " + lo + " to " + hi + ".");
        inputs[k] = v;
      }
      const reference = read("pm25") ? number(read("pm25")) : null;
      if (reference !== null && (reference < 0 || reference > 1000))
        fail("Invalid measured PM₂.₅.");
      const id = site.toLowerCase();
      if (seen.has(id + date)) fail("Duplicate station and date.");
      seen.add(id + date);
      const row = { i, site, date, inputs, reference, source: "file" };
      if (local) {
        if (!groups.has(id)) groups.set(id, []);
        groups.get(id).push(row);
      } else {
        row.result = transfer(bundle, date, inputs.pm10);
        if (row.result.outside.length) row.note = "Outside training range";
      }
      return row;
    } catch (e) {
      return { error: e.message, i };
    }
  });
  for (const group of groups.values()) {
    const update = learner(keys.length + 2, adaptive);
    group
      .sort((a, b) => a.date.localeCompare(b.date))
      .forEach((r) => update(r, keys));
  }
  return output;
}
