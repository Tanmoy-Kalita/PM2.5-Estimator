import Papa from "papaparse";
export const fields = {
  pm10: ["PM₁₀", "µg/m³", 300],
  o3: ["Ozone", "µg/m³", 110],
  relativehumidity: ["Humidity", "%", 100],
  temperature: ["Temperature", "°C", 42],
  grid_pm10: ["PM₁₀", "µg/m³"],
  grid_nitrogen_dioxide: ["NO₂", "µg/m³"],
  grid_carbon_monoxide: ["CO", "µg/m³"],
  grid_ozone: ["Ozone", "µg/m³"],
};
export const modes = {
  full: "Four station readings",
  particle: "PM₁₀ only",
  gas: "Ozone, humidity & temperature",
  grid: "Regional CAMS inputs",
};
export const unit = "µg/m³";
export const fmt = (n, places = 1) => Number(n).toFixed(places);
export const datestr = (d) =>
  new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
export const dayAgo = (days = 1) =>
  new Date(Date.now() + 19800000 - days * 86400000).toISOString().slice(0, 10);
export const bands = [
  "Good",
  "Satisfactory",
  "Moderately polluted",
  "Poor",
  "Very poor",
  "Severe",
];
export const band = (value) =>
  [30, 60, 90, 120, 250, Infinity].findIndex((hi) => Math.round(value) <= hi);
const fail = (message) => {
  throw Error(message);
};
export const number = (value) => {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (
    typeof value === "string" &&
    /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(value.trim()) &&
    Number.isFinite(+value)
  )
    return +value;
  fail("Enter a finite number.");
};
export function estimate(study, site, date, inputs, source = "station") {
  if (!Object.hasOwn(study.stations, site))
    fail("Select a supported Pune station.");
  if (
    !/^\d{4}-\d{2}-\d{2}$/.test(date) ||
    date.startsWith("0000") ||
    !Number.isFinite(Date.parse(date)) ||
    new Date(date).toISOString().slice(0, 10) !== date
  )
    fail("Use a valid date in YYYY-MM-DD format.");
  if (date > dayAgo()) fail("Choose a completed day in India.");
  const keys = source === "grid" ? study.gridKeys : study.keys;
  const v = {};
  for (const [k, n] of Object.entries(inputs)) {
    if (!keys.includes(k)) fail("Unsupported column: " + k);
    if (n === "" || n == null) continue;
    const [lo, hi] = study.limits[k];
    const val = number(n);
    if (val < lo || val > hi)
      fail(
        fields[k][0] +
          " must be " +
          lo +
          " to " +
          hi +
          " " +
          fields[k][1] +
          ".",
      );
    v[k] = val;
  }
  const name = (
    source === "grid" ? ["grid"] : ["full", "particle", "gas"]
  ).find((k) => study.models[k].required.every((f) => Object.hasOwn(v, f)));
  if (!name) fail("Provide PM₁₀ or all three other readings.");
  const m = study.models[name];
  const phase = ((Number(date.slice(5, 7)) - 1) * Math.PI) / 6;
  v.sine = Math.sin(phase);
  v.cosine = Math.cos(phase);
  for (const s of m.sites) v["site_" + s] = Number(String(site) === s);
  return score(m, v, name);
}
export function score(m, v, name) {
  const x = m.order.map((k) => v[k]);
  let y = m.bias;
  if (m.type === "ridge") m.weights.forEach((w, i) => (y += w * x[i]));
  else
    for (let t of m.trees) {
      while (Array.isArray(t)) t = t[Math.fround(x[t[0]]) <= t[1] ? 2 : 3];
      y += t;
    }
  y = Math.max(0, y);
  const radius = m.radius * (y + 15);
  if (!Number.isFinite(y + radius)) fail("Could not score these inputs.");
  return {
    outside: m.required.filter(
      (k) => v[k] < m.domain[k][0] || v[k] > m.domain[k][1],
    ),
    estimate: y,
    model: name,
    lower: Math.max(0, y - radius),
    upper: y + radius,
    unit,
  };
}

export async function get(url, signal) {
  const r = await fetch(url, { signal, cache: "no-store" });
  if (!r.ok) fail("Source unavailable (" + r.status + "). Retry or use a CSV.");
  return r;
}
export async function liveGrid(study, site, signal) {
  const date = dayAgo();
  const q = new URLSearchParams({
    latitude: 18.52,
    longitude: 73.85,
    timezone: "Asia/Kolkata",
    start_date: date,
    end_date: date,
    domains: "cams_global",
    hourly: "pm10,nitrogen_dioxide,ozone,carbon_monoxide,pm2_5",
  });
  const data = await (
    await get(
      "https://air-quality-api.open-meteo.com/v1/air-quality?" + q,
      signal,
    )
  ).json();
  const h = data.hourly,
    u = data.hourly_units;
  if (
    data.utc_offset_seconds !== 19800 ||
    h?.time?.length !== 24 ||
    h.time.some((t, i) => t !== date + "T" + String(i).padStart(2, "0") + ":00")
  )
    fail("No complete local day was returned. Try the station archive.");
  function mean(k) {
    if (
      !["μg/m³", "µg/m³"].includes(u?.[k]) ||
      h[k]?.length !== 24 ||
      h[k].some((n) => !Number.isFinite(n) || n < 0)
    )
      fail("Missing values or unexpected units in the regional feed.");
    return +fmt(h[k].reduce((a, b) => a + b, 0) / 24, 3);
  }
  const inputs = Object.fromEntries(
    study.gridKeys.map((k) => [k, mean(k.slice(5))]),
  );
  const result = estimate(study, site, date, inputs, "grid");
  return {
    result,
    inputs,
    date,
    site,
    reference:
      h.pm2_5?.every((n) => Number.isFinite(n) && n >= 0) &&
      h.pm2_5.length === 24
        ? mean("pm2_5")
        : null,
    source: "grid",
  };
}
export function fromArchive(rows, site, date) {
  const specs = {
    pm10: ["µg/m³", 0, 1500],
    pm25: ["µg/m³", 0, 1000],
    temperature: ["c", -5, 55],
    relativehumidity: ["%", 0, 100],
    o3: ["µg/m³", 0, 600],
  };
  const output = {};
  for (const [k, [unit, lo, hi]] of Object.entries(specs)) {
    const slots = new Map(),
      hours = new Map();
    for (const r of rows) {
      const t = r.datetime;
      if (
        r.location_id !== site ||
        r.parameter !== k ||
        r.units !== unit ||
        !t?.startsWith(date + "T") ||
        !t.endsWith("+05:30") ||
        !r.value?.trim()
      )
        continue;
      const v = +r.value;
      if (v >= lo && v <= hi) slots.set(t, v);
    }
    for (const [t, v] of slots) {
      const h = t.slice(11, 13);
      if (!hours.has(h)) hours.set(h, []);
      hours.get(h).push(v);
    }
    const mean = (a) => a.reduce((a, b) => a + b, 0) / a.length;
    if (hours.size >= 18 && new Set(slots.values()).size >= 3)
      output[k] = +fmt(mean([...hours.values()].map(mean)), 3);
  }
  return output;
}
export async function liveStation(study, site, signal, nearby = null) {
  const root = "https://openaq-data-archive.s3.amazonaws.com/";
  const months = new Set([dayAgo().slice(0, 7), dayAgo(14).slice(0, 7)]);
  for (const month of months) {
    const prefix =
      "records/csv.gz/locationid=" +
      site +
      "/year=" +
      month.slice(0, 4) +
      "/month=" +
      month.slice(5) +
      "/";
    const xml = await (
      await get(root + "?list-type=2&prefix=" + prefix, signal)
    ).text();
    const keys = [
      ...new DOMParser()
        .parseFromString(xml, "application/xml")
        .querySelectorAll("Key"),
    ]
      .map((e) => e.textContent)
      .sort()
      .reverse();
    for (const key of keys) {
      const code = key.slice(-15, -7),
        date = code.slice(0, 4) + "-" + code.slice(4, 6) + "-" + code.slice(6);
      if (
        date < dayAgo(14) ||
        date > dayAgo() ||
        key !== prefix + "location-" + site + "-" + code + ".csv.gz"
      )
        continue;
      const stream = (await get(root + key, signal)).body.pipeThrough(
        new DecompressionStream("gzip"),
      );
      const rows = Papa.parse(
        (await new Response(stream).text()).replace(/\r+\n/g, "\n"),
        { header: true, skipEmptyLines: true },
      ).data;
      const { pm25, ...inputs } = fromArchive(rows, site, date);
      if (nearby) {
        const pm10 = inputs.pm10 <= study.limits.pm10[1] ? inputs.pm10 : null;
        if (pm25 !== undefined || pm10 != null)
          return { ...nearby, date, pm25, pm10 };
        continue;
      }
      if (
        inputs.pm10 == null &&
        !["o3", "temperature", "relativehumidity"].every((k) => k in inputs)
      )
        continue;
      const result = estimate(study, site, date, inputs);
      return { result, site, date, inputs, reference: pm25, source: "archive" };
    }
  }
  fail(
    "No usable day in the last 14 days. Try the regional feed or a different station.",
  );
}
export const columns = {
  site: ["station", "site", "stationid", "stationname", "location", "city"],
  date: ["date", "day"],
  pm10: ["pm10", "pm10ugm3"],
  o3: ["o3", "ozone", "o3ugm3"],
  relativehumidity: ["relativehumidity", "humidity", "rh", "rhpercent"],
  temperature: ["temperature", "temperaturec", "temp", "tempcc", "tempc"],
  pm25: ["pm25", "pm25ugm3", "actualpm25"],
};
export const normalized = (s) =>
  s
    .trim()
    .toLowerCase()
    .normalize("NFKC")
    .replaceAll("μ", "u")
    .replace(/[^a-z0-9]/g, "");
export function parseCsv(text) {
  const parsed = Papa.parse(text, {
    skipEmptyLines: "greedy",
    delimitersToGuess: [",", ";", "\t"],
  });
  const [header, ...rows] = parsed.data;
  if (
    !header ||
    header.length < 2 ||
    !rows.length ||
    parsed.errors.some((e) => e.type === "Quotes")
  )
    fail("Provide a CSV header and at least one valid data row.");
  if (rows.length > 10000 || header.length > 100)
    fail("Use at most 10,000 rows and 100 columns.");
  if (rows.some((row) => row.length !== header.length))
    fail("Each row must have the same column count as its header.");
  if (
    header.some((h) => !h.trim()) ||
    new Set(header.map(normalized)).size !== header.length
  )
    fail("Column names must be unique and nonempty.");
  const map = Object.fromEntries(
    Object.entries(columns).map(([k, names]) => [
      k,
      header.findIndex((h) => names.includes(normalized(h))),
    ]),
  );
  return { header, rows, map };
}
export function batch(study, { header, rows, map }, site) {
  validateMappings(study, header, map);
  return stationRows(study, header, rows, map, site);
}
export function validateMappings(study, header, map, local = false) {
  const fields = Object.values(map).filter((i) => i >= 0);
  if (new Set(fields).size !== fields.length)
    fail("Assign each column only once.");
  if (
    map.date < 0 ||
    (!local && map.pm10 < 0 && study.keys.slice(1).some((k) => map[k] < 0))
  )
    fail("Map Date and either PM₁₀ or the three other readings.");
  for (const [key, index] of Object.entries(map)) {
    if (index < 0) continue;
    const h = header[index];
    if (
      key === "pm25" &&
      /aqi|estimate|predicted|^pm10|lowerugm3|upperugm3/.test(normalized(h))
    )
      fail("Map the measured PM₂.₅ concentration as the reference.");
    if (
      ["pm10", "o3", "pm25", "so2", "no2", "co"].includes(key) &&
      /(?:mg|ng)\s*[\/_·]?\s*m|\b(?:mg|ng|pp[bm])\b/i.test(h)
    )
      fail("Convert pollutant readings to µg/m³ before upload.");
    if (key === "temperature" && /(?:°\s*F|fahrenheit)/i.test(h))
      fail("Convert temperatures to °C before upload.");
    if (
      !["site", "date", "pm25"].includes(key) &&
      /(?:pm25|aqi|dominantpollutant|estimateugm3|lowerugm3|upperugm3)/.test(
        normalized(h),
      )
    )
      fail("Do not map a PM2.5 or AQI column as a predictor.");
  }
}
function stationRows(study, header, rows, map, site) {
  const seen = new Set();
  return rows.map((row, i) => {
    try {
      if (row.length !== header.length)
        fail("Row length differs from the header.");
      const read = (k) => row[map[k]]?.trim() || "";
      const raw = map.site < 0 ? site : read("site");
      const id = Object.keys(study.stations).find(
        (k) =>
          k === raw || study.stations[k].toLowerCase() === raw.toLowerCase(),
      );
      if (!id) fail("Unsupported station.");
      const date = read("date");
      const inputs = Object.fromEntries(study.keys.map((k) => [k, read(k)]));
      const result = estimate(study, id, date, inputs);
      if (seen.has(id + date)) fail("Duplicate station and date.");
      seen.add(id + date);
      let reference = null,
        note = result.outside.length
          ? "Outside training range: " + result.outside.join(", ")
          : "";
      if (read("pm25") !== "") {
        try {
          reference = number(read("pm25"));
          if (reference < 0 || reference > 1000) throw Error();
        } catch {
          reference = null;
          note = "Invalid reference ignored";
        }
      }
      return {
        result,
        date,
        inputs,
        site: id,
        reference,
        source: "file",
        i,
        note,
      };
    } catch (e) {
      return { error: e.message, i };
    }
  });
}
export function download(name, rows) {
  const blob = new Blob([Papa.unparse(rows, { escapeFormulae: true })], {
    type: "text/csv;charset=utf-8",
  });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
