import { get } from "./inference.js";

export const weatherFields = {
  boundary_layer_height: ["Mixing height", "m", 0, 20000],
  wind_speed_10m: ["Wind speed", "km/h", 0, 500],
  wind_direction_10m: ["Wind from", "°", 0, 360],
  relative_humidity_2m: ["Relative humidity", "%", 0, 100],
  temperature_2m: ["Temperature at 2 m", "°C", -100, 70],
  precipitation: ["Hourly precipitation", "mm", 0, 1000],
  surface_pressure: ["Surface pressure", "hPa", 100, 1150],
  temperature_80m: ["Temperature at 80 m", "°C", -100, 70],
};
export const weatherLabels = {
  annualBackground: "Historical annual mean",
  monthBackground: "Historical monthly mean",
  extremeFrequency: "Historical share above 100",
  coalDistance: "Nearest mapped coal plant",
  coalIndex: "Coal capacity index",
  wind24: "Mean wind over 24 h",
  mixing24: "Mean mixing height over 24 h",
  calmHours: "Low-wind hours",
  invertedHours: "Inversion hours",
  rain24: "Rain over 24 h",
  humidity24: "Mean humidity over 24 h",
  tempSwing: "Temperature span over 24 h",
  pressureTrend: "Pressure change over 12 h",
  built: "Built-up cover index",
  crop: "Cropland index",
  trees: "Tree cover index",
  population: "Population index",
  ...Object.fromEntries(
    Object.entries(weatherFields).map(([k, [s]]) => [k, s]),
  ),
  windEast: "Eastward wind",
  windNorth: "Northward wind",
  inversion: "Temperature difference (80 m − 2 m)",
  ventilation: "Ventilation index",
  rain6: "Rain over 6 h",
  pmMean6: "Mean PM₁₀ over 6 h",
  pmMean24: "Mean PM₁₀ over 24 h",
  coMean24: "Mean CO over 24 h",
  pmTrend6: "PM₁₀ change in 6 h",
  pmTrend24: "PM₁₀ change in 24 h",
  coTrend6: "CO change in 6 h",
  dustAdjusted: "PM₁₀ minus dust",
  latitude: "Latitude",
  longitude: "Longitude",
  elevation: "Elevation",
};
const fields = Object.keys(weatherFields);
const bounded = (x, lo, hi) => Number.isFinite(x) && x >= lo && x <= hi;
export function parseWeather(data) {
  const h = data?.hourly,
    t = h?.time;
  if (
    data?.utc_offset_seconds !== 19800 ||
    !bounded(data.elevation, -500, 9000) ||
    !Array.isArray(t) ||
    new Set(t).size !== t.length ||
    fields.some(
      (k) =>
        data.hourly_units?.[k] !== weatherFields[k][1] ||
        !Array.isArray(h[k]) ||
        h[k].length !== t.length,
    )
  )
    throw Error("Unexpected weather data or units.");
  const result = new Map();
  t.forEach((stamp, i) => {
    if (fields.every((k) => bounded(h[k][i], ...weatherFields[k].slice(2))))
      result.set(stamp, {
        ...Object.fromEntries(fields.map((k) => [k, h[k][i]])),
        elevation: data.elevation,
      });
  });
  return result;
}
export async function fetchWeather(point, from, to, signal) {
  const q = new URLSearchParams({
    latitude: point.lat,
    longitude: point.lon,
    models: "gfs_global",
    timezone: "Asia/Kolkata",
    hourly: fields.join(","),
    start_date: from,
    end_date: to,
  });
  const c = new AbortController(),
    cancel = () => c.abort();
  if (signal?.aborted) return null;
  signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(cancel, 8500);
  try {
    const response = await get(
      "https://api.open-meteo.com/v1/forecast?" + q,
      c.signal,
    );
    return parseWeather(await response.json());
  } catch {
    // Absence triggers the labeled seven-field fallback. Never substitute zero.
    return null;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}
export function weatherAt(point, stamp, air, met) {
  const w = met?.get(stamp);
  if (!w) return null;
  const time = Date.parse(stamp + "Z");
  const prior = (n) => new Date(time - 3600000 * n).toISOString().slice(0, 16);
  const history = Array.from(
    { length: 25 },
    (_, n) => air.get(prior(n))?.inputs,
  );
  const rain = history
    .slice(0, 6)
    .map((_, n) => met.get(prior(n))?.precipitation);
  if (history.some((v) => !v) || !rain.every(Number.isFinite)) return null;
  const current = history[0],
    angle = (w.wind_direction_10m * Math.PI) / 180;
  const mean = (k, n) =>
    history.slice(0, n).reduce((sum, v) => sum + v[k], 0) / n;
  const values = {
    ...w,
    latitude: point.lat,
    longitude: point.lon,
    windEast: -Math.sin(angle) * w.wind_speed_10m,
    windNorth: -Math.cos(angle) * w.wind_speed_10m,
    inversion: w.temperature_80m - w.temperature_2m,
    ventilation: (w.wind_speed_10m * w.boundary_layer_height) / 3.6,
    rain6: rain.reduce((s, v) => s + v, 0),
    pmMean6: mean("pm10", 6),
    pmMean24: mean("pm10", 24),
    coMean24: mean("carbon_monoxide", 24),
    pmTrend6: current.pm10 - history[6].pm10,
    pmTrend24: current.pm10 - history[24].pm10,
    coTrend6: current.carbon_monoxide - history[6].carbon_monoxide,
    dustAdjusted: Math.max(0, current.pm10 - current.dust),
  };
  if (!Object.values(values).every(Number.isFinite)) return null;
  return Object.fromEntries(
    Object.entries(values).map(([k, v]) => [k, +v.toFixed(6)]),
  );
}
