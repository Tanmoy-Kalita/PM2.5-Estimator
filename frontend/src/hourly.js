import {
  ratioCheck,
  corrected,
  historyFeatures,
  offsets,
  earlier,
} from "./station.js";
import { getContext, gridAt, extended, detectPeak } from "./phase5.js";
import { getLand, landAt, coolSeason, getFires } from "./extreme.js";
import { fetchWeather, weatherAt } from "./weather.js";
import Papa from "papaparse";
import { get, score, unit } from "./inference.js";

export const signals = {
  pm10: "PM₁₀",
  nitrogen_dioxide: "NO₂",
  sulphur_dioxide: "SO₂",
  carbon_monoxide: "CO",
  ozone: "Ozone",
  aerosol_optical_depth: "Aerosol optical depth",
  dust: "Dust",
};
const keys = Object.keys(signals);
const fail = (s) => {
  throw Error(s);
};
const api = "https://air-quality-api.open-meteo.com/v1/air-quality?";
const archive = "https://openaq-data-archive.s3.amazonaws.com/";
const pad = (n) => String(n).padStart(2, "0");
export const istHour = (now = Date.now()) =>
  new Date(now + 19800000).toISOString().slice(0, 13) + ":00";
export const slotLabel = (hour) =>
  pad(hour) + ":00–" + pad((hour + 1) % 24) + ":00 IST";
export function nearby(monitors, point) {
  const rad = Math.PI / 180;
  return Object.entries(monitors)
    .map(([site, s]) => {
      const a =
        Math.sin(((point.lat - s.lat) * rad) / 2) ** 2 +
        Math.cos(point.lat * rad) *
          Math.cos(s.lat * rad) *
          Math.sin(((point.lon - s.lon) * rad) / 2) ** 2;
      return { ...s, site, km: 12742 * Math.asin(Math.sqrt(a)) };
    })
    .filter((x) => x.km <= 35)
    .sort((a, b) => a.km - b.km);
}

export function predictHour(model, stamp, x) {
  if (
    !/^\d{4}-\d\d-\d\dT\d\d:00$/.test(stamp) ||
    !Number.isFinite(Date.parse(stamp + "Z")) ||
    new Date(stamp + "Z").toISOString().slice(0, 16) !== stamp
  )
    fail("Invalid hour.");
  if (
    Object.keys(x).length !== keys.length ||
    model.required.join() !== keys.join() ||
    keys.some(
      (k) =>
        !Number.isFinite(x[k]) ||
        x[k] < 0 ||
        x[k] > (k === "aerosol_optical_depth" ? 20 : 100000),
    )
  )
    fail("Incomplete or invalid hourly inputs.");
  return score(model, hourVector(stamp, x), "hourly");
}
export function hourVector(stamp, x) {
  const h = (Number(stamp.slice(11, 13)) * Math.PI) / 12,
    m = ((Number(stamp.slice(5, 7)) - 1) * Math.PI) / 6;
  const round = (n) => +n.toFixed(8);
  return {
    ...x,
    hourSin: round(Math.sin(h)),
    hourCos: round(Math.cos(h)),
    monthSin: round(Math.sin(m)),
    monthCos: round(Math.cos(m)),
  };
}

async function forecasts(point, from, to, signal) {
  // Never request provider PM2.5. The benchmark is computed offline.
  const q = new URLSearchParams({
    latitude: point.lat,
    longitude: point.lon,
    domains: "cams_global",
    timezone: "Asia/Kolkata",
    hourly: keys.join(","),
    start_date: from,
    end_date: to,
  });
  const data = await (await get(api + q, signal)).json();
  const u = data.hourly_units,
    h = data.hourly;
  if (
    data.utc_offset_seconds !== 19800 ||
    !Array.isArray(h?.time) ||
    new Set(h.time).size !== h.time.length ||
    keys.some(
      (k) =>
        !Array.isArray(h[k]) ||
        h[k].length !== h.time.length ||
        (k === "aerosol_optical_depth"
          ? u?.[k] !== ""
          : ![unit, "μg/m³"].includes(u?.[k])),
    )
  )
    fail("Missing or invalid hourly inputs. Check the source and retry.");
  const out = new Map();
  h.time.forEach((stamp, i) => {
    if (
      typeof stamp !== "string" ||
      stamp.slice(0, 10) < from ||
      stamp.slice(0, 10) > to
    )
      return;
    const inputs = Object.fromEntries(keys.map((k) => [k, h[k][i]]));
    if (
      keys.every(
        (k) =>
          Number.isFinite(inputs[k]) &&
          inputs[k] >= 0 &&
          inputs[k] <= (k === "aerosol_optical_depth" ? 20 : 100000),
      )
    )
      out.set(stamp, {
        stamp,
        inputs,
      });
  });
  return out;
}

async function regionalInputs(point, from, to, signal, enhanced) {
  if (!enhanced) return forecasts(point, from, to, signal);
  const start = earlier(from, 1);
  const [air, weather, bytes, past] = await Promise.all([
    forecasts(point, start, to, signal),
    fetchWeather(point, start, to, signal),
    getLand(enhanced?.landHash),
    getContext(enhanced?.phase5?.contextHash),
  ]);
  const context = landAt(bytes, point),
    cell = gridAt(past, point);
  if (weather)
    for (const [stamp, record] of air) {
      if (stamp.slice(0, 10) >= from)
        record.weather = weatherAt(point, stamp, air, weather);
      if (record.weather && context) Object.assign(record.weather, context);
      if (record.weather && cell) {
        record.profile = cell;
        record.extended = extended(stamp, weather, cell);
      }
    }
  return air;
}
export async function fetchRegional(point, signal, monitors, enhanced = false) {
  const stamp = istHour(),
    date = stamp.slice(0, 10),
    day = earlier(date, 1);
  const [hours, fires] = await Promise.all([
    regionalInputs(point, day, date, signal, enhanced),
    enhanced?.landHash ? getFires(point) : null,
  ]);
  const current = hours.get(stamp);
  if (!current)
    fail("Inputs for the current hour are unavailable. Try again later.");
  const yesterday = Array.from({ length: 24 }, (_, i) =>
    hours.get(day + "T" + pad(i) + ":00"),
  );
  return {
    ...current,
    fires,
    point,
    site: point.name,
    date,
    time: stamp.slice(11),
    source: "regional",
    candidates: nearby(monitors, point),
    day,
    yesterday,
  };
}
export function scoreSnapshot(model, record) {
  if (!record.weather || !model.enhanced)
    return predictHour(model, record.stamp, record.inputs);
  const x = { ...record.weather, ...hourVector(record.stamp, record.inputs) };
  const update =
    coolSeason(record.stamp) &&
    model.extreme?.model?.order.every((k) => Number.isFinite(x[k]))
      ? model.extreme
      : null;
  const next = update && record.extended ? update.phase5 : null;
  if (next) Object.assign(x, record.extended);
  const selected = next?.model || update?.model || model.enhanced;
  if (!selected.order.every((k) => Number.isFinite(x[k])))
    throw Error("Incomplete weather inputs.");
  const result = score(selected, x, "weather");
  if (update) {
    result.updated = !!update.model;
    result.phase5 = !!next?.model;
    result.peakFlag = detectPeak(next?.flag, x);
    result.reference = score(model.enhanced, x, "weather").estimate;
  }
  return result;
}
export function predictRegional(model, snapshot, scenario = null) {
  const { yesterday, ...base } = snapshot;
  const inputs = scenario ?? base.inputs;
  const result = scenario
    ? predictHour(model, base.stamp, inputs)
    : scoreSnapshot(model, base);
  const values =
    !scenario && yesterday?.every(Boolean)
      ? yesterday.map((h) => scoreSnapshot(model, h).estimate)
      : null;
  return {
    ...base,
    inputs,
    result,
    scenario: !!scenario,
    candidates: scenario ? [] : base.candidates,
    values,
    mean: values ? values.reduce((a, b) => a + b, 0) / 24 : null,
  };
}

export function observedHours(rows, site, date) {
  const slots = new Map();
  let point;
  for (const r of rows) {
    if (
      r.location_id !== site ||
      r.parameter !== "pm25" ||
      r.units !== unit ||
      !r.value?.trim() ||
      !r.lat?.trim() ||
      !r.lon?.trim() ||
      !r.datetime?.startsWith(date + "T") ||
      !/^\d{4}-\d\d-\d\dT(?:[01]\d|2[0-3]):(?:00|15|30|45):00\+05:30$/.test(
        r.datetime,
      )
    )
      continue;
    const v = Number(r.value),
      lat = Number(r.lat),
      lon = Number(r.lon);
    if (
      !Number.isFinite(v) ||
      v < 0 ||
      v > 1000 ||
      !(lat >= 6 && lat <= 38 && lon >= 68 && lon <= 98)
    )
      continue;
    const minutes =
      Number(r.datetime.slice(11, 13)) * 60 + Number(r.datetime.slice(14, 16));
    if (!minutes) continue;
    if (!point) point = { lat, lon };
    if (Math.abs(point.lat - lat) > 0.001 || Math.abs(point.lon - lon) > 0.001)
      fail("Ambiguous station coordinates.");
    slots.set(minutes, v);
  }
  const observations = [];
  if (new Set(slots.values()).size >= 3) {
    for (let hour = 0; hour < 24; hour++) {
      const a = [15, 30, 45, 60]
        .map((m) => slots.get(hour * 60 + m))
        .filter(Number.isFinite);
      if (a.length >= 3)
        observations.push({
          stamp: date + "T" + pad(hour) + ":00",
          count: a.length,
          actual: a.reduce((s, x) => s + x, 0) / a.length,
        });
    }
  }
  return { observations, point };
}

export function compareHours(observations, outputs) {
  const pairs = observations
    .filter((o) => outputs.has(o.stamp))
    .map((o) => {
      const predicted = outputs.get(o.stamp).result.estimate;
      return { ...o, predicted, error: Math.abs(predicted - o.actual) };
    });
  if (!pairs.length) return null;
  return {
    pairs,
    mae: pairs.reduce((sum, p) => sum + p.error, 0) / pairs.length,
  };
}

async function listing(site, month, signal) {
  const prefix =
    "records/csv.gz/locationid=" +
    site +
    "/year=" +
    month.slice(0, 4) +
    "/month=" +
    month.slice(5) +
    "/";
  const xml = await (
    await get(archive + "?list-type=2&prefix=" + prefix, signal)
  ).text();
  const files = [];
  const doc = new DOMParser().parseFromString(xml, "application/xml");
  if (doc.querySelector("parsererror")) fail("Invalid archive listing.");
  for (const item of doc.querySelectorAll("Contents")) {
    const path = item.querySelector("Key")?.textContent ?? "";
    const published = item.querySelector("LastModified")?.textContent;
    const code = path.slice(-15, -7);
    if (
      !/^\d{8}$/.test(code) ||
      path !== prefix + "location-" + site + "-" + code + ".csv.gz"
    )
      continue;
    const date =
      code.slice(0, 4) + "-" + code.slice(4, 6) + "-" + code.slice(6);
    if (date.slice(0, 7) === month) files.push([date, { path, published }]);
  }
  return files;
}
async function readDay(station, date, file, signal) {
  const stream = (await get(archive + file.path, signal)).body.pipeThrough(
    new DecompressionStream("gzip"),
  );
  const text = await new Response(stream).text();
  const rows = Papa.parse(text.replace(/\r+\n/g, "\n"), {
    header: true,
    skipEmptyLines: true,
  }).data;
  const { point, observations } = observedHours(rows, station.site, date);
  if (
    !observations.length ||
    Math.abs(point.lat - station.lat) > 0.03 ||
    Math.abs(point.lon - station.lon) > 0.03
  )
    return null;
  return {
    point,
    observations,
    published: file.published,
    site: station.site,
    quality: ratioCheck(rows, station.site, date),
  };
}

export function estimateAtStation(m, site, grid, history) {
  if (!grid || !m) return null;
  const context = historyFeatures(site, grid.stamp, grid.inputs, history);
  return context
    ? corrected(m, hourVector(grid.stamp, grid.inputs), context)
    : null;
}

export async function stationCheck(
  model,
  station,
  signal,
  local,
  stamp = istHour(),
) {
  const { site } = station;
  const today = stamp.slice(0, 10);
  const months = [
    ...new Set([1, 14, 16, 30].map((n) => earlier(today, n).slice(0, 7))),
  ];
  const files = new Map(
    (
      await Promise.all(
        months.map(async (month) => {
          try {
            return await listing(site, month, signal);
          } catch (e) {
            if (signal.aborted || month === months[0]) throw e;
            return [];
          }
        }),
      )
    ).flat(),
  );
  const cache = new Map();
  const read = (date) => {
    if (!cache.has(date) && files.has(date))
      cache.set(date, readDay(station, date, files.get(date), signal));
    return cache.get(date);
  };
  const dates = [...files.keys()]
    .filter((d) => d >= earlier(today, 14) && d < today)
    .sort()
    .reverse();
  for (const date of dates) {
    const measured = await read(date);
    if (!measured) continue;
    const { observations, point } = measured;
    // The target for the comparison hour is held out of its predictors.
    const needed = [
      ...new Set(
        [date, today].flatMap((d) => offsets.map((n) => earlier(d, n))),
      ),
    ];
    const grid = await regionalInputs(
      point,
      earlier(date, 16),
      today,
      signal,
      model.extreme || !!model.enhanced,
    );
    const history = new Map();
    if (local)
      await Promise.all(
        needed.map(async (d) => {
          try {
            const file = await read(d);
            if (
              !file ||
              Math.abs(file.point.lat - point.lat) > 0.001 ||
              Math.abs(file.point.lon - point.lon) > 0.001
            )
              return;
            const rows = file.observations.flatMap((r) => {
              const inputs = grid.get(r.stamp)?.inputs;
              return inputs
                ? [
                    {
                      stamp: r.stamp,
                      actual: r.actual,
                      pm10: inputs.pm10,
                      co: inputs.carbon_monoxide,
                    },
                  ]
                : [];
            });
            history.set(d, { site, published: file.published, rows });
          } catch (e) {
            if (signal.aborted) throw e;
          }
        }),
      );
    const output = new Map();
    // Run before comparing to any measured values for this date.
    for (const [time, base] of grid) {
      if (!time.startsWith(date + "T")) continue;
      const prediction = estimateAtStation(local, site, base, history);
      const regional = scoreSnapshot(model, base);
      output.set(time, {
        result: prediction ?? regional,
        regional: regional.estimate,
      });
    }
    const result = compareHours(observations, output);
    if (result) {
      const current = estimateAtStation(local, site, grid.get(stamp), history);
      const pairs = result.pairs.map((p) => ({
        ...p,
        regional: output.get(p.stamp).regional,
        sources: output.get(p.stamp).result.sources ?? [],
      }));
      return {
        ...result,
        pairs,
        date,
        station,
        point,
        current,
        stamp,
        quality: measured.quality,
      };
    }
  }
  return null;
}
