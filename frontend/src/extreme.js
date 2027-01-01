const fields = ["built", "crop", "trees", "population"];
export function landAt(bytes, point) {
  const i = Math.floor((39 - point.lat) * 25),
    j = Math.floor((point.lon - 66) * 25);
  if (
    bytes?.length !== 825 * 825 * 4 ||
    !(i > 0 && i < 824 && j > 0 && j < 824)
  )
    return null;
  return Object.fromEntries(
    fields.map((k, c) => {
      let value = 0;
      for (let y = i - 1; y <= i + 1; y++)
        for (let x = j - 1; x <= j + 1; x++)
          value += bytes[(y * 825 + x) * 4 + c];
      return [k, value];
    }),
  );
}

let land;
export async function readLayer(url, hash) {
  const r = await fetch(url, { signal: AbortSignal.timeout(9000) });
  if (!r.ok) throw Error();
  const compressed = await r.arrayBuffer();
  const digest = Array.from(
    new Uint8Array(await crypto.subtle.digest("SHA-256", compressed)),
    (n) => n.toString(16).padStart(2, "0"),
  ).join("");
  if (digest !== hash) throw Error();
  const stream = new Blob([compressed])
    .stream()
    .pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}
export async function getLand(hash) {
  if (!hash) return null;
  land ??= readLayer("./land.bin.gz", hash).catch(() => {
    land = null;
    return null;
  });
  return land;
}
export function fireContext(data, point, now = Date.now()) {
  if (
    !Number.isInteger(data?.asOf) ||
    !Array.isArray(data.points) ||
    !data.points.length
  )
    return null;
  const age = now / 1000 - data.asOf;
  if (age < 0 || age > 12 * 3600) return null;
  let count = 0;
  const rad = Math.PI / 180;
  for (const row of data.points) {
    if (!Array.isArray(row) || row.length !== 3 || !row.every(Number.isFinite))
      return null;
    const [lat, lon, t] = row;
    if (
      t > data.asOf ||
      t <= data.asOf - 86400 ||
      lat < 4 ||
      lat > 40 ||
      lon < 65 ||
      lon > 101
    )
      return null;
    const a =
      Math.sin(((point.lat - lat) * rad) / 2) ** 2 +
      Math.cos(point.lat * rad) *
        Math.cos(lat * rad) *
        Math.sin(((point.lon - lon) * rad) / 2) ** 2;
    if (12742 * Math.asin(Math.sqrt(a)) <= 100) count++;
  }
  return { count, asOf: data.asOf };
}
export async function getFires(point) {
  try {
    const r = await fetch("./fire.json", {
      cache: "no-cache",
      signal: AbortSignal.timeout(4500),
    });
    return r.ok ? fireContext(await r.json(), point) : null;
  } catch {
    return null;
  }
}
export function comparisonLabel(current, previous) {
  const count = Number(current > 100) + Number(previous > 100);
  return [
    "Neither estimate exceeds 100",
    "Models disagree at 100",
    "Both estimates exceed 100",
  ][count];
}
export const coolSeason = (stamp) =>
  ["10", "11", "12", "01"].includes(stamp.slice(5, 7));
