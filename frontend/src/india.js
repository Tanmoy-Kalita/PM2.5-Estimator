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
const validUnit = (u) => u === unit || u === "μg/m³";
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
export function nearest(stations, point) {
  const rad = Math.PI / 180;
  return Object.entries(stations)
    .map(([site, s]) => {
      const a =
        Math.sin(((point.lat - s.lat) * rad) / 2) ** 2 +
        Math.cos(point.lat * rad) *
          Math.cos(s.lat * rad) *
          Math.sin(((point.lon - s.lon) * rad) / 2) ** 2;
      return { ...s, site, km: Math.round(12742 * Math.asin(Math.sqrt(a))) };
    })
    .filter((x) => x.km <= 35)
    .sort((a, b) => a.km - b.km)[0];
}
export async function regional(point, signal) {
  const params = new URLSearchParams({
    latitude: point.lat,
    longitude: point.lon,
    domains: "cams_global",
    timezone: "Asia/Kolkata",
    current: "pm2_5",
    hourly: "pm2_5",
    past_days: 1,
    forecast_days: 1,
  });
  const d = await (
    await get(
      "https://air-quality-api.open-meteo.com/v1/air-quality?" + params,
      signal,
    )
  ).json();
  const { current: c, hourly: h } = d;
  if (
    d.utc_offset_seconds !== 19800 ||
    !validUnit(d.current_units?.pm2_5) ||
    !finiteMass(c?.pm2_5) ||
    !/^\d{4}-\d\d-\d\dT\d\d:\d\d$/.test(c?.time)
  )
    fail("Missing or invalid regional data. Retry later.");
  const age = Date.now() - Date.parse(c.time + "+05:30");
  if (!Number.isFinite(age) || age > 3 * 3600000 || age < -3600000)
    fail("The regional update is stale. Check your clock or retry later.");
  const day = dayAgo(),
    values = h?.pm2_5?.slice(0, 24);
  const complete =
    validUnit(d.hourly_units?.pm2_5) &&
    values?.length === 24 &&
    values.every(
      (v, i) =>
        finiteMass(v) &&
        h.time?.[i] === day + "T" + String(i).padStart(2, "0") + ":00",
    );
  return {
    point,
    source: "regional",
    site: point.name,
    date: c.time.slice(0, 10),
    time: c.time.slice(11),
    now: c.pm2_5,
    day,
    values: complete ? values : null,
    mean: complete ? values.reduce((a, b) => a + b, 0) / 24 : null,
  };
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
// current target, another station or a later row. Fixed ridge penalty of 10.
function learner(size) {
  const means = new Float64Array(size + 1),
    cov = Array.from(means, () => new Float64Array(size + 1));
  const low = means.map(() => Infinity),
    high = means.map(() => -Infinity);
  let count = 0,
    loss = 0,
    baseline = 0;
  const predict = (x) => {
    const sd = means.map(
      (_, i) => Math.sqrt(Math.max(0, cov[i][i] / count)) || 1,
    );
    const matrix = Array.from(x, (_, i) =>
      Array.from(
        cov[i],
        (v, j) => v / (sd[i] * (j === size ? 1 : sd[j])) + (i === j ? 10 : 0),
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
    return Math.max(
      0,
      x.reduce(
        (a, v, i) => a + ((v - means[i]) / sd[i]) * matrix[i][size],
        means[size],
      ),
    );
  };
  return (row, keys) => {
    const x = [...keys.map((k) => row.inputs[k]), ...phase(row.date)];
    const y = row.reference,
      p = count >= 30 ? predict(x) : null;
    if (count < 60)
      row.error = "Needs 60 earlier labeled days (" + count + " available).";
    else if (loss >= baseline)
      row.error = "Local model did not beat this station’s historical mean.";
    else if (!finiteMass(p) || p > 1000)
      row.error = "Prediction outside numerical limits.";
    else {
      row.result = {
        model: "local",
        estimate: p,
        outside: keys.filter((k, i) => x[i] < low[i] || x[i] > high[i]),
        n: count,
        mae: loss / (count - 30),
        baseline: baseline / (count - 30),
        unit,
      };
      if (row.result.outside.length) row.note = "Outside earlier feature range";
    }
    if (y == null) return;
    if (p !== null) {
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
export function otherBatch(study, bundle, file, local = false) {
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
    const update = learner(keys.length + 2);
    group
      .sort((a, b) => a.date.localeCompare(b.date))
      .forEach((r) => update(r, keys));
  }
  return output;
}
