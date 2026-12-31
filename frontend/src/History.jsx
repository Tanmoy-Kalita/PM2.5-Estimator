import React, { useMemo, useState } from "react";
import { ArrowLeft, ArrowRight, ChartSpline } from "lucide-react";
import { datestr, fmt, unit } from "./inference";
import "./history.css";

const finite = Number.isFinite;
const label = (n) => (finite(n) ? fmt(n) : "—");
const segments = (points, key, top, x) => {
  // Break lines where a date, measurement or estimate is absent.
  let path = "",
    prev = -Infinity;
  const dots = [];
  for (const row of points) {
    if (!finite(row[key])) {
      prev = -Infinity;
      continue;
    }
    const pos = x(row.at),
      y = 100 - (100 * row[key]) / top;
    const join = row.at === prev + 1;
    path += (join ? "L" : "M") + pos.toFixed(3) + "," + y.toFixed(3);
    if (!join || points.length < 100) dots.push([pos, y]);
    prev = row.at;
  }
  return { key, path, dots };
};
function Plot({ points, hourly, errors }) {
  const [cursor, move] = useState(points.length - 1);
  const selected = Math.min(cursor, points.length - 1),
    row = points[selected];
  const chart = useMemo(() => {
    const keys = errors
      ? ["error"]
      : points.some((r) => finite(r.actual))
        ? ["predicted", "actual"]
        : ["predicted"];
    const first = hourly ? 0 : points[0].at,
      last = hourly ? 23 : points.at(-1).at;
    const x = (at) =>
      last === first ? 50 : (100 * (at - first)) / (last - first);
    const peak = points.reduce(
      (acc, p) => Math.max(acc, ...keys.map((k) => p[k] ?? 0)),
      0,
    );
    const step = peak > 200 ? 100 : peak > 80 ? 25 : peak > 20 ? 10 : 5;
    const top = Math.max(step, Math.ceil(peak / step) * step);
    const ticks = hourly
      ? [0, 6, 12, 18, 23]
      : Array.from(new Set([first, Math.round((last + first) / 2), last]));
    const paths = keys.map((k) => segments(points, k, top, x));
    return { keys, paths, first, last, x, top, ticks };
  }, [points, hourly, errors]);
  const { x, top, keys, paths, ticks, first, last } = chart;
  const seek = (e) => {
    const rect = e.currentTarget.getBoundingClientRect(),
      at = first + ((last - first) * (e.clientX - rect.left)) / rect.width;
    let a = 0,
      b = points.length - 1;
    while (a < b) {
      const m = (a + b) >> 1;
      if (points[m].at < at) a = m + 1;
      else b = m;
    }
    move(
      a > 0 && Math.abs(points[a - 1].at - at) < Math.abs(points[a].at - at)
        ? a - 1
        : a,
    );
  };
  const text =
    row.label +
    ", predicted " +
    label(row.predicted) +
    ", measured " +
    label(row.actual) +
    ", absolute error " +
    label(row.error);
  return (
    <>
      <div className="chartInfo">
        <div className="stepper">
          <button
            type="button"
            aria-label="Previous reading"
            disabled={!selected}
            onClick={() => move(selected - 1)}
          >
            <ArrowLeft />
          </button>
          <b>{row.label}</b>
          <button
            type="button"
            aria-label="Next reading"
            disabled={selected === points.length - 1}
            onClick={() => move(selected + 1)}
          >
            <ArrowRight />
          </button>
        </div>
        <div className="legend">
          {keys.map((k) => (
            <span key={k} className={k}>
              <i />
              {k === "predicted"
                ? "Predicted"
                : k === "actual"
                  ? "Measured"
                  : "Absolute error"}{" "}
              <b>{label(row[k])}</b>
            </span>
          ))}
          <small>{unit}</small>
        </div>
      </div>
      <div className="series">
        <div
          className="plot"
          aria-label="Inspect timeline"
          role="slider"
          tabIndex={0}
          aria-valuemin={1}
          aria-valuemax={points.length}
          aria-valuenow={selected + 1}
          aria-valuetext={text}
          onPointerMove={seek}
          onPointerDown={seek}
          onKeyDown={(e) => {
            const index = {
              ArrowLeft: selected - 1,
              ArrowDown: selected - 1,
              ArrowRight: selected + 1,
              ArrowUp: selected + 1,
              Home: 0,
              End: points.length - 1,
            }[e.key];
            if (index != null) {
              e.preventDefault();
              move(Math.max(0, Math.min(points.length - 1, index)));
            }
          }}
        >
          {[0, 0.25, 0.5, 0.75, 1].map((t) => (
            <div key={t} className="rule" style={{ bottom: t * 100 + "%" }}>
              <small>{+(t * top).toFixed(1)}</small>
            </div>
          ))}
          {ticks.map((t) => (
            <span className="tick" key={t} style={{ left: x(t) + "%" }}>
              {hourly
                ? String(t).padStart(2, "0") + ":00"
                : new Date(t * 86400000).toLocaleDateString("en-GB", {
                    day: "numeric",
                    month: "short",
                    year: "2-digit",
                    timeZone: "UTC",
                  })}
            </span>
          ))}
          <svg
            className="lines"
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            {paths.map(({ key, path, dots }) => (
              <g key={key} className={key}>
                <path d={path} vectorEffect="non-scaling-stroke" />
                <path
                  d={dots
                    .map(([a, b]) => "M" + a + "," + b + "h0.001")
                    .join("")}
                  className="dots"
                  vectorEffect="non-scaling-stroke"
                />
              </g>
            ))}
          </svg>
          <div className="guide" style={{ left: x(row.at) + "%" }}>
            {keys.map(
              (k) =>
                finite(row[k]) && (
                  <i
                    key={k}
                    className={k}
                    style={{ bottom: (100 * row[k]) / top + "%" }}
                  />
                ),
            )}
          </div>
        </div>
      </div>
      <small>
        Hover, tap or use the arrow keys to inspect a reading. Breaks indicate
        missing data.
      </small>
    </>
  );
}
function Timeline({ points, title, subtitle, children, hourly = false }) {
  const [errors, toggle] = useState(false);
  const comparisons = points.filter((p) => finite(p.error));
  if (!points.length) return null;
  const show = !!comparisons.length && errors;
  return (
    <section className="card timeline">
      <div className="between timelineTitle">
        <div>
          <h2>
            <ChartSpline />
            {title}
          </h2>
          <p>{subtitle}</p>
        </div>
        <div className="chartControls">
          {children}
          {!!comparisons.length && (
            <div className="pillSwitch">
              <button aria-pressed={!show} onClick={() => toggle(false)}>
                PM₂.₅
              </button>
              <button aria-pressed={show} onClick={() => toggle(true)}>
                Absolute error
              </button>
            </div>
          )}
        </div>
      </div>
      <Plot key={String(show)} points={points} hourly={hourly} errors={show} />
    </section>
  );
}
export function LiveHistory({ row, match }) {
  const [period, setPeriod] = useState("station");
  const valid = match?.row === row ? match.check : null;
  const station = valid && (period === "station" || !row.values);
  const points = useMemo(() => {
    const p = station
      ? valid.pairs.map((o) => ({ ...o, at: +o.stamp.slice(11, 13) }))
      : (row.values || []).map((predicted, at) => ({ predicted, at }));
    return p.map((r) => ({
      ...r,
      label: String(r.at).padStart(2, "0") + ":00 IST",
    }));
  }, [station, valid, row]);
  if (!points.length) return null;
  return (
    <Timeline
      key={station ? valid.station.site : "point"}
      points={points}
      title={station ? "Prediction vs measurement" : "Yesterday’s predictions"}
      hourly
      subtitle={
        station
          ? valid.station.name +
            " · " +
            datestr(valid.date) +
            " · " +
            points.length +
            " matched hours · MAE " +
            fmt(valid.mae, 2) +
            " " +
            unit
          : row.point.name +
            " · " +
            datestr(row.day) +
            " · Daily mean " +
            fmt(row.mean) +
            " " +
            unit
      }
    >
      {valid && row.values && (
        <select
          aria-label="Hourly profile"
          value={period}
          onChange={(e) => setPeriod(e.target.value)}
        >
          <option value="station">Station check</option>
          <option value="point">Your location</option>
        </select>
      )}
    </Timeline>
  );
}
export function FileHistory({ series, study }) {
  const [selection, select] = useState("");
  const groups = useMemo(() => {
    const map = new Map();
    for (const r of series.rows) {
      if (!r.result) continue;
      const key = r.site;
      if (!map.has(key)) map.set(key, []);
      const error =
        series.reveal && finite(r.reference)
          ? Math.abs(r.result.estimate - r.reference)
          : null;
      map
        .get(key)
        .push({
          at: Date.parse(r.date) / 86400000,
          label: datestr(r.date),
          predicted: r.result.estimate,
          actual: series.reveal ? r.reference : null,
          error,
        });
    }
    for (const points of map.values()) points.sort((a, b) => a.at - b.at);
    return map;
  }, [series]);
  if (!groups.size) return null;
  const site = groups.has(selection) ? selection : groups.keys().next().value;
  const points = groups.get(site);
  const name = (id) => (series.pune ? study.stations[id] : id);
  const matched = points.filter((p) => finite(p.error));
  if (points.length < 2 && groups.size === 1) return null;
  return (
    <Timeline
      key={site + "-" + series.reveal}
      title="Your station history"
      points={points}
      subtitle={
        name(site) +
        " · " +
        points.length +
        " estimated days" +
        (matched.length
          ? " · " +
            matched.length +
            " matched · MAE " +
            fmt(
              matched.reduce((sum, r) => sum + r.error, 0) / matched.length,
              2,
            ) +
            " " +
            unit
          : "")
      }
    >
      {groups.size > 1 && (
        <select
          aria-label="Chart station"
          value={site}
          onChange={(e) => select(e.target.value)}
        >
          {Array.from(groups.keys()).map((k) => (
            <option value={k} key={k}>
              {name(k)}
            </option>
          ))}
        </select>
      )}
    </Timeline>
  );
}
