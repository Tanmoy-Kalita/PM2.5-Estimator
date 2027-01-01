import React, { useMemo, useState } from "react";
import {
  Cpu,
  Timer,
  ChevronLeft,
  ChevronRight,
  SlidersHorizontal,
  Activity,
} from "lucide-react";
import {
  runFor,
  benchmark,
  timing,
  breakdown,
  inspectTree,
} from "./computation";
import { unit, fields } from "./inference";
import { signals } from "./hourly";
import { additional } from "./india";
import { weatherLabels } from "./weather";
import "./run.css";

const labels = {
  sine: "Month (sine)",
  cosine: "Month (cosine)",
  hourSin: "Hour (sine)",
  hourCos: "Hour (cosine)",
  monthSin: "Month (sine)",
  monthCos: "Month (cosine)",
  typical: "Past daily level",
  profile: "Past hourly level",
  pmChange: "PM₁₀ ratio",
  coChange: "CO ratio",
};
const feature = (k) =>
  labels[k] ||
  signals[k] ||
  weatherLabels[k] ||
  fields[k]?.[0] ||
  additional[k]?.[0] ||
  (k.startsWith("site_") ? "Station " + k.slice(5) : k);
const sign = (n) => (n >= 0 ? "+" : "−") + Math.abs(n).toFixed(3);
const short = (n) => String(Number(n.toPrecision(6)));
export function ModelRun({ result }) {
  const run = runFor(result);
  const bench = useMemo(() => benchmark(run), [run]);
  if (!run) return null;
  const forest = run.model?.trees,
    station = result.model === "station";
  const name = station
    ? "Residual gradient boosting"
    : result.model === "weather"
      ? result.updated
        ? "CatBoost · winter regional model"
        : "CatBoost · weather and air trends"
      : forest
        ? "Gradient boosting regressor"
        : "Ridge regression";
  return (
    <div className="modelRun">
      <div className="runTitle">
        <span>
          <Cpu />
          {name}
        </span>
        <span className="runTime">
          <Timer /> Model time ·{" "}
          {bench?.mean ? timing(bench.mean) + " avg" : timing(run.elapsed)}
        </span>
      </div>
      <div className="runMeta">
        {forest ? forest.length + " trees" : result.n + " earlier days"} ·{" "}
        {bench?.mean
          ? "Mean of " + bench.count + " local runs"
          : forest
            ? "Single local run"
            : "Local fit and prediction"}
      </div>
      <details className="explain">
        <summary>How this prediction was calculated</summary>
        <Steps run={run} result={result} />
        <p className="timingNote">
          Single run · {timing(run.elapsed)}.{" "}
          {bench?.mean
            ? "The browser clock could not resolve one run. The displayed time is the mean of 512 repeat evaluations with the same inputs. "
            : ""}
          {forest
            ? "Timing covers model scoring on this device."
            : "Timing covers the ridge fit and prediction for this row."}{" "}
          Downloads, charts and rendering are excluded.
        </p>
      </details>
    </div>
  );
}

function Steps({ run, result }) {
  const [cursor, set] = useState(0);
  const forest = run.model?.trees;
  const { start, change } = breakdown(run);
  const station = result.model === "station";
  const i = forest ? Math.min(cursor, forest.length - 1) : 0;
  const path = forest ? inspectTree(run, i) : null;
  const base = station ? result.profile : start;
  const adjustment = station ? start - result.profile + change : change;
  return (
    <div className="math">
      <dl>
        <div>
          <dt>
            {station
              ? "Historical profile"
              : forest
                ? "Model starting value"
                : "Earlier mean"}
          </dt>
          <dd>{base.toFixed(3)}</dd>
        </div>
        <div>
          <dt>
            {station
              ? "Learned correction"
              : forest
                ? "Combined tree adjustments"
                : "Weighted inputs"}
          </dt>
          <dd>{sign(adjustment)}</dd>
        </div>
        {start + change < 0 && (
          <div>
            <dt>Floor at zero</dt>
            <dd>{sign(-(start + change))}</dd>
          </div>
        )}
        <div>
          <dt>Predicted PM₂.₅</dt>
          <dd>
            {result.estimate.toFixed(3)} {unit}
          </dd>
        </div>
      </dl>
      {forest ? (
        <>
          <p>
            {station
              ? "The model starts with older reports for this time of day. The correction includes a bias of " +
                (start - result.profile).toFixed(3) +
                " and the sum of the tree outputs. "
              : ""}
            Each tree follows a series of input checks and adds one adjustment.
            The model adds them all to the starting value. Figures are rounded.
          </p>
          <div className="treeHead">
            <label>
              Tree{" "}
              <select
                aria-label="Inspect decision tree"
                value={i}
                onChange={(e) => set(+e.target.value)}
              >
                {forest.map((_, n) => (
                  <option key={n} value={n}>
                    {n + 1} of {forest.length}
                  </option>
                ))}
              </select>
            </label>
            <div>
              <button
                aria-label="Previous tree"
                disabled={!i}
                onClick={() => set(i - 1)}
              >
                <ChevronLeft />
              </button>
              <button
                aria-label="Next tree"
                disabled={i === forest.length - 1}
                onClick={() => set(i + 1)}
              >
                <ChevronRight />
              </button>
            </div>
          </div>
          <ol>
            {path.steps.map((s, j) => (
              <li key={j}>
                {feature(run.model.order[s.i])}{" "}
                <b>
                  {!s.left && short(s.value) === short(s.threshold)
                    ? s.value
                    : short(s.value)}
                </b>{" "}
                {s.left ? "≤" : ">"}{" "}
                {!s.left && short(s.value) === short(s.threshold)
                  ? s.threshold
                  : short(s.threshold)}
              </li>
            ))}
          </ol>
          <div className="leaf">
            Tree {i + 1} adjustment{" "}
            <b>
              {sign(path.change)} {unit}
            </b>
          </div>
        </>
      ) : (
        <>
          <p>
            Using earlier days at this station, the model standardizes each
            input and multiplies it by its fitted weight. Here is each term in{" "}
            {unit}.
          </p>
          <dl>
            {run.keys.map((k, i) => (
              <div key={k}>
                <dt>{feature(k)}</dt>
                <dd>{sign(run.terms[i])}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </div>
  );
}

export function Predict({ onClick, disabled }) {
  return (
    <button
      type="button"
      className="primary predict"
      disabled={disabled}
      onClick={onClick}
    >
      <Activity />
      Predict PM2.5
    </button>
  );
}
export function EditButton({ onClick, editing, disabled, loaded }) {
  return (
    <button
      type="button"
      className="manualEdit"
      aria-pressed={editing}
      onClick={onClick}
      disabled={disabled}
    >
      <SlidersHorizontal />
      {editing
        ? loaded
          ? "Restore fetched values"
          : "Back to live data"
        : loaded
          ? "Edit manually"
          : "Manual entry"}
    </button>
  );
}
export function EditFields({ values, onChange, labels, units }) {
  return (
    <div className="editFields">
      {Object.entries(labels).map(([k, label]) => (
        <label key={k}>
          {label}
          <span className="field">
            <input
              type="number"
              aria-label={label}
              step="any"
              value={values[k] ?? ""}
              onChange={(e) => onChange({ ...values, [k]: e.target.value })}
            />
            <small>{units(k)}</small>
          </span>
        </label>
      ))}
    </div>
  );
}
