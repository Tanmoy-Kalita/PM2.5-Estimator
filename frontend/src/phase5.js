import { leaf } from "./computation.js";
import { readLayer } from "./extreme.js";

let grid;
export async function getContext(hash) {
  if (!hash) return null;
  grid ??= readLayer("./context.bin.gz", hash).catch(() => {
    grid = null;
    return null;
  });
  return grid;
}
export function gridAt(bytes, point) {
  const i = Math.floor((39 - point.lat) * 10),
    j = Math.floor((point.lon - 66) * 10);
  if (
    bytes?.length !== 330 * 330 * 27 ||
    !(i >= 0 && i < 330 && j >= 0 && j < 330)
  )
    return null;
  const p = (330 * i + j) * 27;
  return bytes[p] > 0 ? Array.from(bytes.slice(p, p + 27)) : null;
}
export function extended(stamp, met, cell) {
  if (!cell || !met) return null;
  const t = Date.parse(stamp + "Z");
  const hours = Array.from({ length: 24 }, (_, i) =>
    met.get(new Date(t - i * 3600000).toISOString().slice(0, 16)),
  );
  if (hours.some((h) => !h)) return null;
  const sum = (k) => hours.reduce((s, h) => s + h[k], 0);
  const temps = hours.map((h) => h.temperature_2m);
  const m = Number(stamp.slice(5, 7));
  const x = {
    annualBackground: cell[0],
    monthBackground: cell[m],
    extremeFrequency: cell[m + 12],
    coalDistance: cell[25],
    coalIndex: cell[26],
    wind24: sum("wind_speed_10m") / 24,
    mixing24: sum("boundary_layer_height") / 24,
    calmHours: hours.filter((v) => v.wind_speed_10m < 6).length,
    invertedHours: hours.filter((v) => v.temperature_80m > v.temperature_2m)
      .length,
    rain24: sum("precipitation"),
    humidity24: sum("relative_humidity_2m") / 24,
    tempSwing: Math.max(...temps) - Math.min(...temps),
    pressureTrend: hours[0].surface_pressure - hours[12].surface_pressure,
  };
  if (!Object.values(x).every(Number.isFinite)) return null;
  return Object.fromEntries(
    Object.entries(x).map(([k, v]) => [k, +v.toFixed(4)]),
  );
}
export function detectPeak(m, x) {
  if (!m) return null;
  const values = m.order.map((k) => x[k]);
  if (!values.every(Number.isFinite)) return null;
  return m.trees.reduce((s, t) => s + leaf(t, values), m.bias) > m.cut;
}
