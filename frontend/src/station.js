import { score } from "./inference.js";

// Only a report from one of these exact days may supply local history.
export const offsets = [4, 8, 12, 16];
export const earlier = (day, n) =>
  new Date(Date.parse(day + "T00:00Z") - n * 86400000)
    .toISOString()
    .slice(0, 10);

function median(values) {
  const a = [...values].sort((a, b) => a - b);
  const i = a.length >> 1;
  return a.length % 2 ? a[i] : (a[i - 1] + a[i]) / 2;
}

// Display-only diagnostic. A tight ratio does not prove how either value was produced.
export function ratioCheck(rows, site, day) {
  const pairs = new Map();
  for (const r of rows) {
    const v = Number(r.value);
    if (
      r.location_id !== site ||
      !r.datetime?.startsWith(day + "T") ||
      !r.datetime.endsWith("+05:30") ||
      r.units !== "µg/m³" ||
      !["pm10", "pm25"].includes(r.parameter) ||
      !(v > 0 && v <= 1000)
    )
      continue;
    if (!pairs.has(r.datetime)) pairs.set(r.datetime, {});
    pairs.get(r.datetime)[r.parameter] = v;
  }
  const ratios = [...pairs.values()]
    .filter((p) => p.pm25 && p.pm10)
    .map((p) => p.pm25 / p.pm10);
  if (ratios.length < 12) return null;
  const center = median(ratios);
  const near = ratios.filter((y) => Math.abs(y - center) <= 0.001).length;
  return near >= 0.95 * ratios.length
    ? { near, n: ratios.length, ratio: center }
    : null;
}

export function historyFeatures(site, stamp, x, archive) {
  const day = stamp.slice(0, 10);
  const h = Number(stamp.slice(11, 13));
  const start = Date.parse(stamp + ":00+05:30");
  const sources = [];
  const days = [];
  for (const n of offsets) {
    const date = earlier(day, n);
    const file = archive.get(date);
    if (!file || file.site !== site || !(Date.parse(file.published) <= start))
      continue;
    const seen = new Set();
    const rows = file.rows.filter((r) => {
      if (
        r.stamp.slice(0, 10) !== date ||
        seen.has(r.stamp) ||
        ![r.actual, r.pm10, r.co].every((v) => Number.isFinite(v) && v >= 0) ||
        r.actual > 1000
      )
        return false;
      seen.add(r.stamp);
      return true;
    });
    if (rows.length < 12) continue;
    sources.push(date);
    days.push(rows);
  }
  if (days.length < 2) return null;
  const local = days.map((day) => {
    const near = day.filter(
      (r) => (Number(r.stamp.slice(11, 13)) - h + 26) % 24 <= 4,
    );
    return near.length >= 2 ? near : day;
  });
  const mid = (groups, k) =>
    median(groups.map((rows) => median(rows.map((r) => r[k]))));
  return {
    sources,
    values: {
      typical: mid(days, "actual"),
      profile: mid(local, "actual"),
      pmChange: (x.pm10 + 15) / (mid(local, "pm10") + 15),
      coChange: (x.carbon_monoxide + 100) / (mid(local, "co") + 100),
    },
  };
}

// 96 shallow trees estimate the correction relative to the historical profile.
export function corrected(model, features, history) {
  if (
    model.name !== "Residual" ||
    !history ||
    model.order.some((k) => !Number.isFinite(history.values[k] ?? features[k]))
  )
    throw Error("Missing station predictors.");
  const x = { ...features, ...history.values };
  const prediction = score(
    { ...model, bias: model.bias + x.profile },
    x,
    "station",
  );
  return Object.assign(prediction, {
    sources: history.sources,
    profile: x.profile,
  });
}
