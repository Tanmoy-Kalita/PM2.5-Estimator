import PhaseStudy from "./PhaseStudy";
import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowLeft,
  ArrowRight,
  ArrowDownToLine,
  CircleAlert,
  CircleCheck,
  Clock3,
  Database,
  Droplets,
  Eye,
  EyeOff,
  FileSpreadsheet,
  Gauge,
  Info,
  Layers,
  LoaderCircle,
  MapPin,
  Radio,
  RotateCcw,
  SunMedium,
  Thermometer,
  Upload,
  Wind,
} from "lucide-react";
import "@fontsource/dm-sans/latin-400.css";
import "@fontsource/dm-sans/latin-500.css";
import "@fontsource/dm-sans/latin-600.css";
import "@fontsource/dm-sans/latin-700.css";
import "@fontsource/manrope/latin-700.css";
import "@fontsource/manrope/latin-800.css";
import {
  estimate,
  fields,
  band,
  bands,
  modes,
  unit,
  fmt,
  datestr,
  dayAgo,
  liveGrid,
  liveStation,
  batch,
  download,
  parseCsv,
} from "./inference";
import Landscape from "./Landscape";
import IndiaLive, { RegionalResult, StationHistory } from "./IndiaLive";
import { LiveHistory, FileHistory } from "./History";
import { additional, localColumns, otherBatch, transfer } from "./india";
let national, hourly, monitors;
import "./public.css";
import { ModelRun, EditButton, EditFields, Predict } from "./ModelRun";
import { timing } from "./computation";
const github = "https://github.com/Tanmoy-Kalita/PM2.5-Estimator";
const labels = ["Typical", "Low", "Elevated", "Peak"];
const icons = [Wind, SunMedium, Droplets, Thermometer];
const names = {
  full: "All four inputs",
  particle: "PM₁₀ only",
  gas: "Without PM₁₀",
  grid: "Regional model",
  india: "India · daily PM₁₀",
  hourly: "India · live hourly ML",
};
const mass = "µg/m³";
let study;
const sample = (i) => {
  const { site, date, pm25, ...inputs } = study.samples[i];
  return { site, date, inputs, reference: pm25, preset: i, source: "manual" };
};
function Alert({ children }) {
  return (
    <p className="alert" role="alert">
      <CircleAlert />
      {children}
    </p>
  );
}
function Station({ value, onChange }) {
  return (
    <label>
      Station
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {Object.entries(study.stations).map(([id, name]) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </select>
    </label>
  );
}
function Manual({ record, setRecord, error }) {
  const change = (values) =>
    setRecord({ ...record, ...values, preset: null, reference: null });
  return (
    <>
      <div className="presets">
        <span>Examples</span>
        {labels.map((label, i) => (
          <button
            key={i}
            aria-pressed={record.preset === i}
            onClick={() => setRecord(sample(i))}
          >
            {label}
          </button>
        ))}
        <button
          className="reset"
          aria-label="Reset inputs"
          title="Reset inputs"
          onClick={() => setRecord(sample(0))}
        >
          <RotateCcw />
        </button>
      </div>
      <div className="formgrid">
        <Station value={record.site} onChange={(site) => change({ site })} />
        <label>
          Reading date
          <input
            type="date"
            value={record.date}
            max={dayAgo()}
            onChange={(e) => change({ date: e.target.value })}
          />
        </label>
        {study.keys.map((k, i) => {
          const [name, u, max] = fields[k],
            Icon = icons[i],
            v = record.inputs[k],
            [lo, hi] = study.limits[k];
          const update = (e) =>
            change({ inputs: { ...record.inputs, [k]: e.target.value } });
          const bound = Math.min(hi, Math.max(max, Number(v) || 0));
          return (
            <div className="reading" key={k}>
              <label>
                <span>
                  <Icon />
                  {name}
                </span>
                <span className="field">
                  <input
                    id={k}
                    aria-label={name}
                    placeholder="Missing"
                    type="number"
                    min={lo}
                    max={hi}
                    step="any"
                    value={v}
                    onChange={update}
                  />
                  <small>{u}</small>
                </span>
              </label>
              <input
                type="range"
                aria-label={name + " slider"}
                min={lo}
                max={bound}
                step=".1"
                value={v === "" ? lo : v}
                onChange={update}
                style={{
                  "--pct":
                    (100 * (Math.min(bound, Math.max(lo, +v)) - lo)) /
                      (bound - lo) +
                    "%",
                }}
              />
            </div>
          );
        })}
      </div>
      {error ? (
        <Alert>{error}</Alert>
      ) : (
        <p className="hint">
          <Info />
          Daily averages only. Clear a field to simulate a missing sensor.
        </p>
      )}
    </>
  );
}
function Live({ onRecord, onReady }) {
  const [site, setSite] = useState(study.samples[0].site),
    [kind, setKind] = useState("grid"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [data, setData] = useState(null),
    [draft, setDraft] = useState(null);
  const ctrl = useRef();
  useEffect(() => () => ctrl.current?.abort(), []);
  function clear() {
    ctrl.current?.abort();
    setBusy(false);
    setError("");
    setData(null);
    setDraft(null);
    onReady(false);
    onRecord(null);
  }
  async function load() {
    clear();
    const c = new AbortController();
    ctrl.current = c;
    setBusy(true);
    const timeout = setTimeout(() => c.abort("timeout"), 25000);
    try {
      const d = await (kind === "grid" ? liveGrid : liveStation)(
        study,
        site,
        c.signal,
      );
      if (!c.signal.aborted) {
        setData(d);
        onReady(true);
      }
    } catch (e) {
      if (c.signal.reason === "timeout")
        setError("The feed timed out. Try again or upload a file.");
      else if (!c.signal.aborted)
        setError(
          e instanceof TypeError
            ? "Could not reach the feed. Retry or use a file."
            : e.message,
        );
    } finally {
      clearTimeout(timeout);
      if (c === ctrl.current) setBusy(false);
    }
  }
  function revise(record) {
    setError("");
    onRecord(null);
    onReady(!!(record || data));
    setDraft(record);
  }
  function predict() {
    const current = draft ?? data;
    setError("");
    try {
      const { site, date, inputs, source } = current;
      const result = estimate(
        study,
        site,
        date,
        inputs,
        source === "grid" ? "grid" : "station",
      );
      onRecord({ ...current, result, scenario: !!draft });
    } catch (e) {
      onRecord(null);
      setError(e.message);
    }
  }
  return (
    <div className="feed">
      {!draft && (
        <>
          <div className="formgrid">
            <Station
              value={site}
              onChange={(v) => {
                clear();
                setSite(v);
              }}
            />
            <label>
              Data source
              <select
                value={kind}
                onChange={(e) => {
                  clear();
                  setKind(e.target.value);
                }}
              >
                <option value="grid">Open-Meteo · CAMS</option>
                <option value="archive">OpenAQ · station</option>
              </select>
            </label>
          </div>
          <p>
            {kind === "grid"
              ? "Use yesterday’s regional estimates for four pollutants to calculate daily PM₂.₅ at this station."
              : "Use the latest full day of readings from this station. OpenAQ usually publishes them about three days later."}
          </p>
          <button
            className={"primary fetch" + (data ? " fetched" : "")}
            disabled={busy}
            onClick={load}
          >
            {busy ? <LoaderCircle className="spin" /> : <ArrowDownToLine />}
            {busy ? "Fetching readings…" : "Fetch Live Data"}
          </button>
        </>
      )}
      {data && (!draft || draft.source === "grid") && (
        <div className="source-line">
          <Clock3 />
          {study.stations[data.site]} · {datestr(data.date)} IST
        </div>
      )}
      <div className="editLine">
        <b>
          {draft ? "Manual inputs" : data ? "Daily averages" : "Model inputs"}
        </b>
        <EditButton
          editing={!!draft}
          disabled={busy}
          loaded={!!data}
          onClick={() =>
            revise(
              draft ? null : data ? { ...data, reference: null } : sample(0),
            )
          }
        />
      </div>
      {draft ? (
        draft.source === "grid" ? (
          <>
            <EditFields
              labels={Object.fromEntries(
                study.gridKeys.map((k) => [k, fields[k][0]]),
              )}
              values={draft.inputs}
              units={(k) => fields[k][1]}
              onChange={(inputs) => revise({ ...draft, inputs })}
            />
            <p>
              Manual scenario using daily regional readings. All four inputs are
              required.
            </p>
          </>
        ) : (
          <Manual record={draft} setRecord={revise} />
        )
      ) : data ? (
        <div className="summarygrid">
          {Object.entries(data.inputs).map(([k, v]) => (
            <span key={k}>
              {fields[k][0]}
              <strong>
                {v} {fields[k][1]}
              </strong>
            </span>
          ))}
        </div>
      ) : (
        <p className="context">
          Fetch a complete day of readings or enter daily averages manually.
        </p>
      )}
      {error && <Alert>{error}</Alert>}
      <Predict onClick={predict} disabled={busy || (!data && !draft)} />
    </div>
  );
}
function FileAccuracy({ rows, local }) {
  const high = rows.filter((r) => r.reference > 60);
  const mean = (sample, fn) =>
    sample.reduce((sum, r) => sum + fn(r.result, r.reference), 0) /
    sample.length;
  const miss = (r, y) => Math.abs(r.estimate - y);
  const bias = mean(rows, (r, y) => r.estimate - y);
  const intervals = rows.filter((r) => r.result.lower != null);
  return (
    <section className="fileAccuracy" aria-label="File accuracy">
      <div className="scoreCells">
        <span>
          File MAE
          <b>
            {fmt(mean(rows, miss), 2)} {mass}
          </b>
        </span>
        <span>
          RMSE
          <b>
            {fmt(Math.sqrt(mean(rows, (r, y) => miss(r, y) ** 2)), 2)} {mass}
          </b>
        </span>
        <span>
          Average bias
          <b>
            {bias > 0 ? "+" : ""}
            {fmt(bias, 2)} {mass}
          </b>
        </span>
        <span>
          MAE above 60 · {high.length} days
          <b>
            {high.length
              ? fmt(mean(high, miss), 2) + " " + mass
              : "No examples"}
          </b>
        </span>
      </div>
      <p>
        Based on {rows.length} measured station-days with estimates.{" "}
        {bias < 0
          ? "On average, estimates were low."
          : bias > 0
            ? "On average, estimates were high."
            : ""}{" "}
        {intervals.length > 0 && (
          <>
            The ranges included{" "}
            {fmt(
              100 *
                mean(intervals, (r, y) => Number(r.lower <= y && y <= r.upper)),
              1,
            )}
            % of {intervals.length} measurements.{" "}
          </>
        )}
        {local
          ? "Each comparison uses earlier observations only."
          : "Some dates and sites may overlap training. Treat this as a file check."}
      </p>
    </section>
  );
}
function Csv({ onRecord, onSeries }) {
  const [duration, setDuration] = useState(null);
  const [route, setRoute] = useState("india");
  const [explicit, setExplicit] = useState(false);
  const local = route === "local";
  const [file, setFile] = useState(null),
    [site, setSite] = useState(study.samples[0].site),
    [rows, setRows] = useState(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [page, setPage] = useState(0),
    [reveal, setReveal] = useState(false);
  useEffect(() => {
    onSeries(rows ? { rows, reveal, pune: route === "pune" } : null);
    return () => onSeries(null);
  }, [rows, reveal, route, onSeries]);
  const ref = useRef(),
    token = useRef(0);
  useEffect(
    () => () => {
      token.current++;
    },
    [],
  );
  const reset = () => {
    setRows(null);
    setReveal(false);
    setPage(0);
    setError("");
    onRecord(null);
  };
  async function choose(f) {
    if (!f) return;
    const n = ++token.current;
    reset();
    setBusy(true);
    setFile(null);
    try {
      if (!f.name.toLowerCase().endsWith(".csv"))
        throw Error("Choose a .csv file.");
      if (f.size > 10 * 1024 * 1024) throw Error("File exceeds 10 MB.");
      const parsed = localColumns(parseCsv(await f.text()));
      if (token.current !== n) return;
      if (!explicit) {
        const supported = Object.entries(study.stations)
          .flat()
          .map((s) => s.toLowerCase());
        const pune =
          parsed.map.site >= 0 &&
          parsed.rows.every((r) =>
            supported.includes(r[parsed.map.site].trim().toLowerCase()),
          );
        setRoute(
          pune
            ? "pune"
            : parsed.map.pm10 < 0 && parsed.map.pm25 >= 0
              ? "local"
              : "india",
        );
      }
      setFile({ ...parsed, name: f.name });
    } catch (e) {
      if (token.current === n) setError(e.message);
    } finally {
      if (token.current === n) setBusy(false);
    }
  }
  function template() {
    if (local) {
      // Generated only as a workflow demonstration. Never used in study results.
      const rows = Array.from({ length: 80 }, (_, i) => {
        const pm10 = 30 + ((i * 31) % 140);
        return [
          "Example station",
          dayAgo(80 - i),
          pm10,
          i >= 76 ? "" : Number((pm10 * 0.45 + Math.sin(i) * 4).toFixed(2)),
        ];
      });
      download("synthetic-history.csv", [
        ["station", "date", "pm10", "pm25"],
        ...rows,
      ]);
      return;
    }
    download("pune-example.csv", [
      [
        "station",
        "date",
        "pm10",
        "o3",
        "relativehumidity",
        "temperature",
        "pm25",
      ],
      ...study.samples.map((s, i) => [
        study.stations[s.site],
        s.date,
        ...study.keys.map((k) => s[k]),
        i === 1 ? "" : s.pm25,
      ]),
    ]);
  }
  function run() {
    reset();
    try {
      const map = Object.fromEntries(
        Object.entries(file.map)
          .filter(([k]) => local || !Object.hasOwn(additional, k))
          .map(([k, i]) => [
            k,
            route === "india" && study.keys.slice(1).includes(k) ? -1 : i,
          ]),
      );
      const mapped = { ...file, map };
      const started = performance.now();
      const result =
        route === "pune"
          ? batch(study, mapped, site)
          : otherBatch(study, national, mapped, local);
      setDuration(performance.now() - started);
      setRows(result);
      const first =
        (route !== "pune" &&
          result.find((r) => !r.error && r.reference == null)) ||
        result.find((r) => !r.error);
      if (first) onRecord(first);
      else
        setError(
          local
            ? "No estimates yet. Use 60 earlier labeled days per station, or switch to India with PM₁₀. See row details."
            : "No rows could be estimated. See the reasons below.",
        );
    } catch (e) {
      setError(e.message);
    }
  }
  const valid = rows?.filter((r) => !r.error) || [],
    refs = valid.filter((r) => r.reference != null);
  function exportRows() {
    const header = [
      ...file.header,
      "estimate_ug_m3",
      "lower_ug_m3",
      "upper_ug_m3",
      "model",
      "status",
      "reason",
    ];
    download("airrecover-results.csv", [
      header,
      ...rows.map(({ i, error, result: r, note, reference }) => [
        ...file.rows[i],
        ...(error
          ? ["", "", "", "", "skipped", error]
          : [
              fmt(r.estimate, 3),
              r.lower == null ? "" : fmt(r.lower, 3),
              r.upper == null ? "" : fmt(r.upper, 3),
              r.model,
              reference == null ? "estimated" : "compared",
              note,
            ]),
      ]),
    ]);
  }
  return (
    <div className="upload">
      <input
        ref={ref}
        type="file"
        hidden
        accept=".csv,text/csv"
        onChange={(e) => {
          choose(e.target.files[0]);
          e.target.value = "";
        }}
      />
      <button
        className="drop"
        onClick={() => ref.current.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          choose(e.dataTransfer.files[0]);
        }}
      >
        <FileSpreadsheet />
        {busy
          ? "Reading…"
          : file
            ? file.name +
              " · " +
              file.rows.length +
              (file.rows.length === 1 ? " row" : " rows")
            : "Choose or drop a CSV file"}
        <small>Up to 10 MB · 10,000 rows · processed on this device</small>
      </button>
      <button className="text" onClick={template}>
        <ArrowDownToLine />
        {local ? "Download synthetic training example" : "Download example CSV"}
      </button>
      <label className="route">
        Estimation method
        <select
          value={route}
          onChange={(e) => {
            reset();
            setExplicit(true);
            setRoute(e.target.value);
          }}
        >
          <option value="india">India · daily PM₁₀</option>
          <option value="local">Learn from my station history</option>
          <option value="pune">Pune · four studied stations</option>
        </select>
      </label>
      <p>
        {route === "india"
          ? "Use any Indian station with daily PM₁₀ in µg/m³. Include PM₂.₅ to check accuracy."
          : local
            ? "Include PM₂.₅ for at least 60 earlier days and one or more measured inputs. Leave PM₂.₅ blank on days to fill. Unmap predictors with missing values."
            : "For Pune, supply PM₁₀ or ozone, humidity and temperature. PM₂.₅ is optional."}{" "}
        Use YYYY-MM-DD dates and one row per station per day.{" "}
        {local ? "Add a station column for multiple sites." : ""}
      </p>
      {local && (
        <details>
          <summary>How local training works</summary>
          <p>
            For each date, ridge regression uses earlier labeled days from the
            same station. We compare two levels of regularization on past
            predictions and use the weaker penalty only if it lowers average
            absolute error by more than 2%. We show estimates once this approach
            beats the station’s historical mean. Your file stays on this device.
            Use independent sensor measurements, never AQI or values derived
            from PM₂.₅.
          </p>
        </details>
      )}
      {file && (
        <>
          <div className="formgrid mappings">
            {Object.entries(file.map)
              .filter(
                ([k]) =>
                  local ||
                  (route === "india"
                    ? ["date", "site", "pm10", "pm25"].includes(k)
                    : !Object.hasOwn(additional, k)),
              )
              .map(([k, i]) => (
                <label key={k}>
                  {k === "site"
                    ? "Station"
                    : k === "date"
                      ? "Date"
                      : k === "pm25"
                        ? "Measured PM₂.₅ · µg/m³"
                        : (fields[k] || additional[k]).slice(0, 2).join(" · ")}
                  <select
                    value={i}
                    onChange={(e) => {
                      reset();
                      setFile({
                        ...file,
                        map: { ...file.map, [k]: +e.target.value },
                      });
                    }}
                  >
                    <option value={-1}>
                      {k === "site"
                        ? route === "pune"
                          ? "Choose one below"
                          : "Single station"
                        : "Unmapped"}
                    </option>
                    {file.header.map((h, j) => (
                      <option key={j} value={j}>
                        {h}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            {route === "pune" && file.map.site < 0 && (
              <Station
                value={site}
                onChange={(s) => {
                  reset();
                  setSite(s);
                }}
              />
            )}
          </div>
          <button className="primary" onClick={run}>
            Estimate rows
            <ArrowRight />
          </button>
        </>
      )}
      {error && <Alert>{error}</Alert>}
      {rows && (
        <>
          <p>
            <b>
              {valid.length} estimated · {rows.length - valid.length}{" "}
              {local ? "without estimates" : "skipped"}
            </b>
          </p>
          <div className="runMeta">
            Batch processing · {timing(duration)} · Includes validation and
            scoring
          </div>
          {!!refs.length && (
            <button className="text" onClick={() => setReveal(!reveal)}>
              {reveal ? <EyeOff /> : <Eye />}
              {reveal
                ? "Hide accuracy"
                : "Check against " +
                  refs.length +
                  (refs.length === 1 ? " known reading" : " known readings")}
            </button>
          )}
          {reveal && refs.length > 0 && (
            <FileAccuracy rows={refs} local={local} />
          )}
          <table>
            <thead>
              <tr>
                <th>Row</th>
                <th>Estimate · µg/m³</th>
                {reveal && <th>Measured</th>}
              </tr>
            </thead>
            <tbody>
              {(local
                ? [
                    ...valid.filter((r) => r.reference == null),
                    ...refs,
                    ...rows.filter((r) => r.error),
                  ]
                : rows
              )
                .slice(page * 6, page * 6 + 6)
                .map((r) => (
                  <tr key={r.i}>
                    <td>{r.i + 2}</td>
                    <td>
                      {r.error || (
                        <button
                          className="text"
                          onClick={() => {
                            onRecord(r);
                            document
                              .querySelector(".result")
                              ?.scrollIntoView({ block: "nearest" });
                          }}
                        >
                          {fmt(r.result.estimate)} · {r.note || datestr(r.date)}
                        </button>
                      )}
                    </td>
                    {reveal && <td>{r.reference ?? "—"}</td>}
                  </tr>
                ))}
            </tbody>
          </table>
          {rows.length > 6 && (
            <div className="between">
              <button disabled={!page} onClick={() => setPage(page - 1)}>
                Previous
              </button>
              <button
                disabled={(page + 1) * 6 >= rows.length}
                onClick={() => setPage(page + 1)}
              >
                Next
              </button>
            </div>
          )}
          <button className="text" onClick={exportRows}>
            <ArrowDownToLine />
            Export results
          </button>
        </>
      )}
    </div>
  );
}
const impacts = [
  "Minimal impact expected.",
  "Sensitive people may notice breathing discomfort.",
  "People with lung or heart conditions may feel discomfort.",
  "Breathing discomfort is possible with prolonged exposure.",
  "Prolonged exposure may cause respiratory illness.",
  "Even healthy people may experience respiratory effects.",
];
function Result({ row, regional, ready, mode }) {
  const [show, setShow] = useState(false);
  const r = row?.result,
    level = r ? band(r.estimate) : 0;
  const known = row?.reference != null;
  if (!r)
    return (
      <div className="result empty">
        <Landscape level={0} />
        <Wind />
        <h2>
          {mode === 2
            ? "Your daily estimates"
            : ready
              ? "Ready to predict"
              : regional
                ? "What’s in the air?"
                : "Your daily PM₂.₅ estimate"}
        </h2>
        <p>
          {mode === 2
            ? "Choose a CSV file and run the model. You’ll be able to review each estimate here and download the results."
            : ready
              ? "Check the readings, then choose Predict PM2.5 to see your estimate."
              : regional
                ? "Pick a place, fetch the latest data, then choose Predict PM2.5 for this hour’s estimate."
                : "Fetch a day of readings or try a manual example to see your estimate."}
        </p>
        {mode === 1 && (
          <span className="emptyModel">
            <Layers />{" "}
            {regional
              ? "CatBoost · regional air and weather"
              : "Gradient boosting · " +
                study.models.full.trees.length +
                " trees"}
          </span>
        )}
      </div>
    );
  const studyResult = study.results[r.model];
  const transferModel = r.model === "india";
  const personal = r.model === "local";
  return (
    <div className={"result band" + level}>
      <div className="view">
        <Landscape level={level} />
        <div className="resulthead">
          <span>
            <Gauge />
            {row.scenario ? "Manual daily estimate" : "Daily PM2.5 estimate"}
          </span>
          <span className="tag">
            <i />
            {bands[level]}
          </span>
        </div>
        <div className="value" aria-live="polite">
          <strong>{fmt(r.estimate)}</strong> {unit}
        </div>
        <div className="location">
          <MapPin />
          {studyResult ? study.stations[row.site] : row.site} ·{" "}
          {datestr(row.date)}
        </div>
      </div>
      <div className="details">
        <div className="scale">
          {bands.map((b, i) => (
            <span
              title={
                b +
                " · " +
                ["0–30", "31–60", "61–90", "91–120", "121–250", "251+"][i] +
                " " +
                unit
              }
              key={b}
              className={level === i ? "selected" : ""}
            />
          ))}
        </div>
        <div className="between endlabels">
          <span>Good</span>
          <span>India · PM₂.₅ band</span>
          <span>Severe</span>
        </div>
        <p className="impact">
          {impacts[level]}{" "}
          <a
            href="https://airquality.cpcb.gov.in/ccr_docs/About_AQI.pdf"
            target="_blank"
            rel="noreferrer"
          >
            CPCB guide ↗
          </a>
        </p>
        {studyResult && !studyResult.bySite[row.site] && (
          <Alert>
            No test rows for this station with this input set. Results below are
            pooled across other stations.
          </Alert>
        )}
        {r.outside.length > 0 && (
          <Alert>
            Outside training range:{" "}
            {r.outside.map((k) => (fields[k] || additional[k])[0]).join(", ")}.
            Treat this estimate cautiously.
          </Alert>
        )}
        {personal && r.linked.length > 0 && (
          <p className="ratioNote">
            Check the source of{" "}
            {r.linked.map((k) => (fields[k] || additional[k])[0]).join(", ")}.
            Earlier readings match PM₂.₅ almost perfectly after a linear
            adjustment. If one was calculated from the other, the error figures
            can be misleading.
          </p>
        )}
        {personal ? (
          <>
            <div className="interval">
              <span>Local ridge regression · λ {r.penalty}</span>
              <b>{r.n} earlier days</b>
            </div>
            <p className="small">
              Over {r.n - 30} prior checks, MAE was {fmt(r.mae, 2)} {unit}{" "}
              versus {fmt(r.baseline, 2)} for the historical mean.
            </p>
            <div className="interval">
              <span>Estimated range</span>
              <b>
                {fmt(r.lower)} – {fmt(r.upper)} {unit}
              </b>
            </div>
            <p className="small">
              Based on earlier prediction errors at this station. The range
              targets 90% coverage and can miss sudden spikes.
            </p>
          </>
        ) : (
          <>
            <div className="interval">
              <span>Estimated range</span>
              <b>
                {fmt(r.lower)} – {fmt(r.upper)} {unit}
              </b>
            </div>
            {transferModel ? (
              <p className="small">
                India PM₁₀ model · Across {national.results.external.n}{" "}
                observations in{" "}
                {Object.keys(national.results.external.byCity).length}{" "}
                additional cities, MAE was{" "}
                {fmt(national.results.external.mae, 2)} {unit} and intervals
                covered {fmt(national.results.external.coverage * 100)}%. Your
                station may differ. On days above 60 {unit}, MAE rose to{" "}
                {fmt(national.results.external.high.mae, 2)} {unit}.
              </p>
            ) : (
              <p className="small">
                On {studyResult.interval.n} station-days, these ranges covered{" "}
                {fmt(studyResult.interval.coverage * 100)}% of readings. The
                model can underestimate pollution spikes.
              </p>
            )}
          </>
        )}
        <ModelRun result={r} />
        {known && (
          <button className="reveal" onClick={() => setShow(!show)}>
            {show ? <EyeOff /> : <Eye />}
            {show
              ? (row.source === "grid" ? "CAMS estimate " : "Measured ") +
                fmt(row.reference) +
                " " +
                unit +
                " · " +
                (row.source === "grid" ? "difference " : "error ") +
                fmt(Math.abs(r.estimate - row.reference))
              : row.source === "grid"
                ? "Compare with CAMS"
                : "Reveal measured value"}
          </button>
        )}
        {!known && (
          <div className="small">
            <Info />{" "}
            {row.source === "archive"
              ? "No usable PM₂.₅ observation"
              : "Model estimate"}{" "}
            · {modes[r.model] || (personal ? "Local ridge" : "India PM₁₀")}
          </div>
        )}
      </div>
    </div>
  );
}
function Sensitivity({ row }) {
  const [pct, setPct] = useState(20);
  const r = row.result;
  const model = r.model === "india" ? national.model : study.models[r.model];
  const items = model.required.map((k) => {
    const start = +row.inputs[k],
      range = study.limits[k];
    const next = Math.min(
      range[1],
      Math.max(range[0], start * (1 + pct / 100)),
    );
    return {
      k,
      delta:
        r.model === "india"
          ? transfer(national, row.date, next).estimate - r.estimate
          : estimate(
              study,
              row.site,
              row.date,
              { ...row.inputs, [k]: next },
              r.model === "grid" ? "grid" : "station",
            ).estimate - r.estimate,
      next,
    };
  });
  const bound = Math.max(1, ...items.map((i) => Math.abs(i.delta)));
  return (
    <section className="sensitivity card">
      <div className="between">
        <h2>What changes the estimate?</h2>
        <select
          aria-label="Sensitivity change"
          value={pct}
          onChange={(e) => setPct(+e.target.value)}
        >
          {[10, 20, -10, -20].map((x) => (
            <option key={x} value={x}>
              {x > 0 ? "+" : ""}
              {x}%
            </option>
          ))}
        </select>
      </div>
      <p>
        Each bar shows how much the estimate changes in {unit} when you adjust
        just that reading within its allowed range. This shows how the model
        responds and can’t tell us what causes pollution.
      </p>
      {items.map(({ k, delta, next }) => (
        <div
          key={k}
          className="bars"
          title={fields[k][0] + " → " + fmt(next) + " " + fields[k][1]}
        >
          <span>{fields[k][0]}</span>
          <div>
            <i
              style={{
                width: (Math.abs(delta) * 50) / bound + "%",
                [delta >= 0 ? "left" : "right"]: "50%",
                background: delta > 0 ? "#d17546" : "#07806c",
              }}
            />
          </div>
          <b>
            {delta > 0 ? "+" : ""}
            {fmt(delta, 2)}
          </b>
        </div>
      ))}
      <small>
        {modes[r.model] || "India · PM₁₀"} · {model.name} model
      </small>
    </section>
  );
}
function Report({ model }) {
  const [key, setKey] = useState(model);
  const r =
      key === "hourly"
        ? hourly.extreme.results
        : key === "india"
          ? national.results
          : study.results[key],
    m = r.stats[r.chosen],
    a = study.outages;
  const cv = (x) => x.map((n) => fmt(n, 2)).join(" ± ");
  return (
    <>
      <section className="card report">
        <div className="between">
          <h2>Model performance</h2>
          <select
            aria-label="Evaluation model"
            value={key}
            onChange={(e) => setKey(e.target.value)}
          >
            {Object.entries(names).map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </div>
        {key === "hourly" && <PhaseStudy study={hourly.extreme.phase5} />}
        <p>
          Five expanding time folds
          {["india", "hourly"].includes(key) ? " with unseen cities" : ""} ·
          mean ± standard deviation · {unit}
        </p>
        <div className="summarygrid">
          <span>
            Mean absolute error<strong>{cv(m.mae)}</strong>
          </span>
          <span>
            Root mean squared error<strong>{cv(m.rmse)}</strong>
          </span>
        </div>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Method</th>
                <th>CV MAE</th>
                <th>CV RMSE</th>
                <th>Test MAE</th>
                <th>Test RMSE</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(r.stats).map(([name, v]) => (
                <tr key={name} className={name === r.chosen ? "best" : ""}>
                  <td>{name}</td>
                  <td data-name="CV MAE">{cv(v.mae)}</td>
                  <td data-name="CV RMSE">{cv(v.rmse)}</td>
                  <td data-name="Test MAE">{fmt(v.test.mae, 2)}</td>
                  <td data-name="Test RMSE">{fmt(v.test.rmse, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {key === "hourly" ? (
          <>
            <p>
              The expanded model trained on {r.train.n.toLocaleString("en-IN")}{" "}
              hours across {r.cities.length} cities. The test covers{" "}
              {m.test.n.toLocaleString("en-IN")} hours in{" "}
              {Object.keys(r.byCity).length} different cities from{" "}
              {datestr(r.start)} to {datestr(r.end)}. Neither model saw station
              readings from those locations. The highlighted row shows the live
              October–January estimator. The earlier model is used in other
              months. This ten-day December test cannot establish year-round
              performance.
            </p>
            <h3>How well did it catch peaks?</h3>
            <p>
              Across {r.high.n.toLocaleString("en-IN")} hours above 60 {unit},
              the previous model missed by {fmt(r.previous.high.mae, 2)} {unit}{" "}
              on average and the expanded model by{" "}
              {fmt(r.candidate.high.mae, 2)} {unit}. The figures below describe
              the selected estimator. These hourly thresholds are for evaluation
              only.
            </p>
            <div className="scoreCells studyScores">
              <span>
                Peak MAE · five folds
                <b>
                  {cv(m.peak)} {unit}
                </b>
              </span>
              <span>
                Peak range coverage<b>{fmt(100 * r.peakCoverage, 1)}%</b>
              </span>
              <span>
                Peaks detected · above 60
                <b>
                  {r.high.hits} of {r.high.n.toLocaleString("en-IN")}
                </b>
              </span>
              <span>
                Peaks detected · above 100
                <b>
                  {r.severe.hits} of {r.severe.n}
                </b>
              </span>
            </div>
            <p>
              Above 100 {unit}, the previous model caught{" "}
              {r.previous.severe.hits} hours with{" "}
              {r.previous.severe.falseAlarms} false alarms. The expanded model
              caught {r.candidate.severe.hits} with{" "}
              {r.candidate.severe.falseAlarms} false alarms.
            </p>
            <details>
              <summary>Did this hold up in 30 more cities?</summary>
              <p>
                On 3,824 additional hours over the same December dates, average
                error fell from 24.18 to 23.39 {unit}. Of 239 hours above 100{" "}
                {unit}, the winter model caught 38 and the earlier model caught
                37. False alarms fell from 290 to 118. The December tests give
                mixed evidence for detecting extreme hours, so you can compare
                both models on each winter prediction.
              </p>
            </details>
            <h3>Can a classifier catch more spikes?</h3>
            <p>
              The classifier flagged {r.detector.hits} of {r.detector.n} high
              hours with {r.detector.falseAlarms} false alarms. Precision was{" "}
              {fmt(100 * r.detector.precision)}% and recall was{" "}
              {fmt(100 * r.detector.recall)}%.{" "}
              {r.approved.risk
                ? "This experimental signal appears alongside the concentration estimate."
                : "It missed our release criteria, so we kept it out of live predictions."}
            </p>
            <a
              className="text"
              href={github + "/blob/main/research/EXTREMES.md"}
            >
              Read the validation report and data credits ↗
            </a>
            <details>
              <summary>
                Earlier station study with the previous regional model
              </summary>
              <StationStudy details={hourly.station.results} />
            </details>
            <h3>Regional model · hourly error in unseen cities</h3>
            <p>
              Lower MAE means a smaller average miss in {unit}. Performance
              varies by city and season.
            </p>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>City</th>
                    <th>Station hours</th>
                    <th>Winter MAE</th>
                    <th>Previous MAE</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(r.byCity).map(([city, v]) => (
                    <tr key={city}>
                      <td>{city}</td>
                      <td>{v.n}</td>
                      <td>{fmt(v.mae, 2)}</td>
                      <td>{fmt(v.previous, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <a href={github + "/blob/main/research/HOURLY.md"}>
              Read the original hourly study ↗
            </a>
          </>
        ) : key === "india" ? (
          <>
            <p>
              We compared ridge and boosting by validation MAE using measured
              PM₁₀ and calendar month. {r.train.n} training days came from{" "}
              {r.cities.length} cities. The first test used {m.test.n} days in
              five other cities. The ratio baseline had slightly lower
              validation MAE.
            </p>
            <h3>Additional cities held out of training</h3>
            <p>
              After reviewing the data quality rule, the frozen model was
              checked on {r.external.n} days in{" "}
              {Object.keys(r.external.byCity).length} more cities. MAE was{" "}
              {fmt(r.external.mae, 2)} and RMSE was {fmt(r.external.rmse, 2)}{" "}
              {unit}. These results apply to the daily PM₁₀ model. Live
              estimates use a separate hourly model.
            </p>
            <table>
              <thead>
                <tr>
                  <th>City</th>
                  <th>Days</th>
                  <th>MAE</th>
                  <th>RMSE</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(r.external.byCity).map(([city, v]) => (
                  <tr key={city}>
                    <td>{city}</td>
                    <td>{v.n}</td>
                    <td>{fmt(v.mae, 2)}</td>
                    <td>{fmt(v.rmse, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <a href={github + "/blob/main/research/INDIA.md"}>
              Read the India study ↗
            </a>
          </>
        ) : (
          <>
            <p>
              We chose between ridge regression and compact boosting by
              validation MAE. The highlighted model used{" "}
              {m.train.n.toLocaleString("en-IN")} training rows. The later test
              used {m.test.n} rows from 1 Sep to 20 Dec 2026. On {r.high.n} days
              above 60 {unit}, MAE rose to {fmt(r.high.mae, 2)}.
            </p>
            <h3>When other sensors fail</h3>
            <p>
              Of {a.gaps} missing or incomplete station-days in the test period,
              only {a.patterns.full} retained all four inputs. Partial readings
              supported {a.patterns.gas + a.patterns.particle} more. The other{" "}
              {a.patterns.none} required a separate source. The regional model
              uses CAMS inputs from Open-Meteo.
            </p>
            <p>
              On the same {a.replay.n} known station-days, MAE was{" "}
              {fmt(a.matched.full.mae, 2)} with complete inputs and{" "}
              {fmt(a.replay.mae, 2)} when we simulated gaps using observed
              missing-input patterns. True gaps have no answer to score.
            </p>
            <details>
              <summary>1, 3 and 7-day simulated outages</summary>
              <table>
                <thead>
                  <tr>
                    <th>Days</th>
                    <th>Rows</th>
                    <th>Model MAE</th>
                    <th>Prior day*</th>
                    <th>Peers</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(a.blocks).map(([k, z]) => (
                    <tr key={k}>
                      <td>
                        {k} {k === "1" ? "day" : "days"}
                      </td>
                      <td data-name="Rows">{z.adaptive.n}</td>
                      <td data-name="Model MAE">{fmt(z.adaptive.mae, 2)}</td>
                      <td data-name="Prior reading">
                        {fmt(z.persistence.mae, 2)}
                      </td>
                      <td data-name="Peer median">{fmt(z.peer.mae, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p>
                *Last observation before each outage. Only complete blocks with
                comparable readings qualify, so the dates differ by length.
              </p>
            </details>
            <details>
              <summary>Study scope and reproducibility</summary>
              <p>
                Four Pune-area sites, {study.labels.toLocaleString("en-IN")}{" "}
                usable daily PM₂.₅ labels, March 2025 to December 2026. Daily
                means require at least 18 covered hours. All stations on a date
                stay in the same fold. Model fitting uses earlier dates only.
                Error ranges use past validation residuals and can miss more
                often as conditions change.
              </p>
              <p>
                Local station data and regional atmospheric model data are
                different inputs. Results do not establish accuracy outside
                these stations. This is an experimental reconstruction, not an
                official AQI or a current health alert.
              </p>
              <a href={github + "/blob/main/research/STUDY.md"}>
                Read the research report ↗
              </a>
            </details>
          </>
        )}
      </section>
    </>
  );
}
function App() {
  const [match, setMatch] = useState(null),
    [series, setSeries] = useState(null);
  const [area, setArea] = useState("india");
  const liveTab = useRef(null);
  const [mode, setMode] = useState(1),
    [ready, setReady] = useState(false),
    [row, setExternal] = useState(null);
  function resetMode() {
    setReady(false);
    setExternal(null);
    setMatch(null);
    setSeries(null);
  }
  const [report, setReport] = useState(location.hash === "#study");
  useEffect(() => {
    const handle = () => {
      setReport(location.hash === "#study");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", handle);
    return () => window.removeEventListener("hashchange", handle);
  }, []);
  useEffect(() => {
    if (row && mode === 1 && window.matchMedia("(max-width: 840px)").matches)
      document.querySelector(".result")?.scrollIntoView({ block: "start" });
  }, [row, mode]);
  const model = row?.result?.model;
  const regional = mode === 1 && area === "india";
  const local = model === "local";
  return (
    <>
      <header>
        <div className="wrap top">
          <a className="logo" href="#estimate">
            <img src="./favicon.svg" alt="" />
            AirRecover
          </a>
          <nav>
            <a href="#estimate" className={report ? "" : "active"}>
              Estimator
            </a>
            <a href="#study" className={report ? "active" : ""}>
              Model study
            </a>
          </nav>
        </div>
      </header>
      <main className="wrap">
        <div className="intro">
          <h1>
            {report ? (
              "How the model performs"
            ) : (
              <>
                PM<sub>2.5</sub> Estimator
              </>
            )}
          </h1>
          <p>
            {report
              ? "See how the models performed on later dates and in cities outside the training data."
              : regional
                ? "Check fine particle levels anywhere in India and compare past estimates with nearby station readings."
                : mode === 2
                  ? "Fill gaps in your daily PM₂.₅ readings without changing any measurements you already have."
                  : "Fill in a missing day of PM₂.₅ data at one of four monitoring stations in Pune."}
          </p>
        </div>
        <div hidden={report}>
          <div
            className={
              mode === 2 ? "cols estimatorRow fileMode" : "cols estimatorRow"
            }
          >
            <section className="card control">
              <div className="tabs">
                {[
                  [Radio, "Live Data"],
                  [Upload, "Upload CSV"],
                ].map(([Icon, label], i) => (
                  <button
                    key={i}
                    ref={i === 0 ? liveTab : null}
                    aria-pressed={i + 1 === mode}
                    onClick={() => {
                      if (mode !== i + 1) {
                        resetMode();
                        setArea("india");
                        setMode(i + 1);
                      }
                    }}
                  >
                    <Icon />
                    {label}
                  </button>
                ))}
              </div>
              {mode === 1 ? (
                <>
                  {!regional && (
                    <button
                      className="text back"
                      onClick={() => {
                        resetMode();
                        setArea("india");
                        liveTab.current?.focus({ preventScroll: true });
                      }}
                    >
                      <ArrowLeft /> Anywhere in India
                    </button>
                  )}
                  {regional ? (
                    <IndiaLive
                      hourly={hourly}
                      monitors={monitors}
                      onRecord={setExternal}
                      onReady={setReady}
                    />
                  ) : (
                    <Live onRecord={setExternal} onReady={setReady} />
                  )}
                </>
              ) : (
                <Csv onRecord={setExternal} onSeries={setSeries} />
              )}
            </section>
            {regional && row ? (
              <RegionalResult
                comparison={match?.row === row ? match.check : null}
                hourly={hourly}
                row={row}
                key={row.site + row.time}
              />
            ) : (
              <Result
                regional={regional}
                ready={ready}
                mode={mode}
                key={
                  mode +
                  "-" +
                  row?.date +
                  "-" +
                  row?.site +
                  "-" +
                  row?.preset +
                  "-" +
                  row?.i
                }
                row={row}
              />
            )}
          </div>
          {regional && row && !row.scenario && (
            <div
              className={
                row.candidates.length
                  ? "cols comparisons"
                  : "cols comparisons noMonitor"
              }
            >
              <StationHistory
                key={row.site + row.time}
                row={row}
                model={hourly.model}
                local={hourly.station?.model}
                onMatch={setMatch}
              />
              <LiveHistory row={row} match={match} />
            </div>
          )}
          {mode === 2 && series && (
            <FileHistory series={series} study={study} />
          )}
          <div className="cols lower">
            {!regional && row && !local && <Sensitivity row={row} />}
            <section className="card about">
              <h2>How it works</h2>
              <p>
                {regional
                  ? "We use weather, terrain and changes in air pollution over the past 24 hours to estimate PM₂.₅, even without a nearby monitor. When a station has enough earlier readings, you’ll also see a separate estimate for that station."
                  : mode === 2
                    ? "Choose a model based on the readings in your file. Use daily PM₁₀ for stations across India, use a station’s own history, or select a Pune model for one of the four study sites."
                    : "If a PM₂.₅ sensor goes offline, other instruments may still be working. Use a full day of their readings to estimate the missing value, or try one of the examples."}
              </p>
              <div className="pipeline">
                {[
                  [Database, regional ? "Location" : "Readings"],
                  [CircleCheck, regional ? "Air & weather" : "Unit checks"],
                  [Layers, regional ? "ML model" : "Model"],
                  [Gauge, "PM₂.₅"],
                ].map(([I, title], i) => (
                  <React.Fragment key={title}>
                    {i > 0 && <ArrowRight />}
                    <span>
                      <I />
                      {title}
                    </span>
                  </React.Fragment>
                ))}
              </div>
              <div className="studyLinks">
                <a className="text" href="#study">
                  Explore the five-fold study <ArrowRight />
                </a>
                {regional && (
                  <button
                    className="text"
                    onClick={() => {
                      resetMode();
                      setArea("pune");
                      liveTab.current?.focus({ preventScroll: true });
                      window.scrollTo(0, 0);
                    }}
                  >
                    Try a daily example from Pune <ArrowRight />
                  </button>
                )}
              </div>
            </section>
          </div>
        </div>
        {report && (
          <Report
            model={
              regional
                ? "hourly"
                : model === "india" || local
                  ? "india"
                  : model || "full"
            }
          />
        )}
      </main>
      <footer className="wrap">
        <div>
          Experimental estimates · Not an official AQI ·{" "}
          <a href={github}>GitHub ↗</a>
        </div>
        <div>
          <a href="https://openaq.org/">OpenAQ</a> · CPCB / MPCB / IITM ·{" "}
          <a href="https://open-meteo.com/en/docs/air-quality-api">
            CAMS via Open-Meteo
          </a>{" "}
          ·{" "}
          <a href="https://open-meteo.com/en/docs/gfs-api">
            NOAA GFS via Open-Meteo
          </a>
        </div>
      </footer>
    </>
  );
}
function StationStudy({ details: r }) {
  return (
    <>
      <h3>Does station history help?</h3>
      <p>
        In a separate test on {r.n.toLocaleString("en-IN")} hours at{" "}
        {r.gains.all.cities} new cities, the model adjusted older station levels
        using current regional conditions. Test dates ran from{" "}
        {datestr(r.testStart)} to {datestr(r.testEnd)}. The regional estimate
        filled {(r.n - r.eligible).toLocaleString("en-IN")} hours without enough
        history.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Measured PM₂.₅ ({unit})</th>
              <th>Hours</th>
              <th>Regional MAE</th>
              <th>With history MAE</th>
            </tr>
          </thead>
          <tbody>
            {[
              ["all", "All readings"],
              ["ordinary", "Up to 60"],
              ["high", "Above 60"],
              ["severe", "Above 100"],
            ].map(([k, v]) => (
              <tr key={k}>
                <td>{v}</td>
                <td>{r.gains[k].n.toLocaleString("en-IN")}</td>
                <td>{fmt(r.test.Regional[k].mae, 2)}</td>
                <td>{fmt(r.test.Station[k].mae, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        MAE fell in {r.gains.all.better} of {r.gains.all.cities} cities. On
        hours above 100 {unit}, estimates were low by{" "}
        {fmt(-r.test.Station.severe.bias, 1)} {unit} on average. These are
        retrospective comparisons with delayed observations.
      </p>
      <a href={github + "/blob/main/research/PEAKS.md"}>
        View station study and five-fold results ↗
      </a>
    </>
  );
}
const root = createRoot(document.getElementById("root"));
root.render(<p className="loading">Loading the models…</p>);
Promise.all(
  [
    "study",
    "india",
    "hourly",
    "monitors",
    "station",
    "weather",
    "extreme",
    "phase5",
  ].map((k) =>
    fetch("./" + k + ".json", { cache: "no-cache" }).then((r) => {
      if (!r.ok) throw Error();
      return r.json();
    }),
  ),
)
  .then(([s, india, live, stations, station, weather, extreme, phase5]) => {
    extreme.phase5 = phase5;
    if (live.schema !== 1 || !live.model || !stations.stations) throw Error();
    if (!weather?.model || weather.schema !== 1) throw Error();
    hourly = {
      ...live,
      station,
      weather,
      extreme,
      model: { ...live.model, enhanced: weather.model, extreme },
    };
    monitors = stations;
    if (!india.model || !india.results?.external) throw Error();
    national = india;
    if (s.schema !== 1 || !s.models || !s.samples?.length) throw Error();
    study = s;
    root.render(<App />);
  })
  .catch(() =>
    root.render(
      <p className="loading">
        Model unavailable. <a href="./">Retry loading</a>
      </p>,
    ),
  );
