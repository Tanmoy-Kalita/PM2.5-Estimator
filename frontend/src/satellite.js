// Match the start of the estimated IST hour, even when the page loads later.
export function satelliteAt(data, { lat, lon }, stamp, now = Date.now()) {
  const cutoff = Date.parse(stamp + ":00+05:30") / 1000;
  const { asOf, passes } = data ?? {};
  if (
    !Number.isFinite(cutoff) ||
    !Number.isInteger(asOf) ||
    asOf > now / 1000 ||
    !Array.isArray(passes) ||
    !Number.isFinite(lat) ||
    !Number.isFinite(lon)
  )
    return null;
  const nearby = [];
  for (const pass of passes) {
    if (!Array.isArray(pass)) continue;
    const [, end, published, cells] = pass;
    if (
      !Number.isInteger(end) ||
      !Number.isInteger(published) ||
      published < end ||
      published > Math.min(cutoff, asOf) ||
      now / 1000 - end > 86400 ||
      !Array.isArray(cells)
    )
      continue;
    for (const cell of cells) {
      if (!Array.isArray(cell)) continue;
      const [i, n, aod] = cell;
      if (
        !Number.isInteger(i) ||
        i < 0 ||
        i >= 105600 ||
        !Number.isInteger(n) ||
        n < 5 ||
        !Number.isFinite(aod) ||
        aod < 0 ||
        aod > 5
      )
        continue;
      const y = 6.05 + Math.floor(i / 330) / 10;
      const x = 66.05 + (i % 330) / 10;
      const km =
        111.2 *
        Math.hypot(y - lat, (x - lon) * Math.cos((lat * Math.PI) / 180));
      if (km <= 20) nearby.push({ end, n, aod });
    }
  }
  if (!nearby.length) return null;
  const end = Math.max(...nearby.map((x) => x.end));
  let count = 0,
    total = 0;
  for (const item of nearby)
    if (end - item.end <= 600) {
      count += item.n;
      total += item.aod * item.n;
    }
  return { end, count, aod: total / count };
}

export async function getSatellite(point, stamp) {
  try {
    const r = await fetch("./satellite.json", {
      cache: "no-cache",
      signal: AbortSignal.timeout(5000),
    });
    return r.ok ? satelliteAt(await r.json(), point, stamp) : null;
  } catch {
    return null;
  }
}
