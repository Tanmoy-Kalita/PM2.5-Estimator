import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUpRight,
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
  RefreshCw,
  RotateCcw,
  SlidersHorizontal,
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
import "./public.css";
const github = "https://github.com/Tanmoy-Kalita/PM2.5-Estimator";
const labels = ["Typical", "Low", "Elevated", "Peak"];
const icons = [Wind, SunMedium, Droplets, Thermometer];
const names = {
  full: "All four inputs",
  particle: "PM₁₀ only",
  gas: "Without PM₁₀",
  grid: "Regional model",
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
function Live({ onRecord }) {
  const [site, setSite] = useState(study.samples[0].site),
    [kind, setKind] = useState("grid"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [data, setData] = useState(null);
  const ctrl = useRef();
  useEffect(() => () => ctrl.current?.abort(), []);
  function clear() {
    ctrl.current?.abort();
    setBusy(false);
    setError("");
    setData(null);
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
        setData({ ...d, now: new Date().toLocaleTimeString() });
        onRecord(d);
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
  return (
    <div className="feed">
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
          ? "Fetch yesterday’s regional air model for Pune. The estimator uses four modeled pollutants to approximate the daily reading at your station."
          : "Fetch this station’s latest complete day from the OpenAQ archive. Readings are published about three days after the day ends."}
      </p>
      <button className="primary" disabled={busy} onClick={load}>
        {busy ? <LoaderCircle className="spin" /> : <RefreshCw />}
        {busy
          ? "Fetching readings…"
          : data
            ? "Refresh data"
            : "Fetch & estimate"}
      </button>
      {error && <Alert>{error}</Alert>}
      {data && (
        <>
          <div className="source-line">
            <Clock3 />
            {datestr(data.date)} IST · fetched at {data.now} local
          </div>
          <div className="summarygrid">
            {Object.entries(data.inputs).map(([k, v]) => (
              <span key={k}>
                {fields[k][0]}
                <strong>
                  {fmt(v)} {fields[k][1]}
                </strong>
              </span>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
function Csv({ onRecord }) {
  const [file, setFile] = useState(null),
    [site, setSite] = useState(study.samples[0].site),
    [rows, setRows] = useState(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [page, setPage] = useState(0),
    [reveal, setReveal] = useState(false);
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
      const parsed = parseCsv(await f.text());
      if (token.current === n) setFile({ ...parsed, name: f.name });
    } catch (e) {
      if (token.current === n) setError(e.message);
    } finally {
      if (token.current === n) setBusy(false);
    }
  }
  const template = () =>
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
  function run() {
    reset();
    try {
      const result = batch(study, file, site);
      setRows(result);
      const first = result.find((r) => !r.error);
      if (first) onRecord(first);
      else setError("No rows could be estimated. See the reasons below.");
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
              fmt(r.lower, 3),
              fmt(r.upper, 3),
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
        Download example CSV
      </button>
      <p>
        Use daily means for a supported station. Include a date (YYYY-MM-DD) and
        PM₁₀, or ozone, humidity and temperature. PM₂.₅ is optional and hidden
        during prediction.
      </p>
      {file && (
        <>
          <div className="formgrid mappings">
            {Object.entries(file.map).map(([k, i]) => (
              <label key={k}>
                {k === "site"
                  ? "Station"
                  : k === "date"
                    ? "Date"
                    : k === "pm25"
                      ? "Measured PM₂.₅ · µg/m³"
                      : fields[k].slice(0, 2).join(" · ")}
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
                    {k === "site" ? "Choose one below" : "Unmapped"}
                  </option>
                  {file.header.map((h, j) => (
                    <option key={j} value={j}>
                      {h}
                    </option>
                  ))}
                </select>
              </label>
            ))}
            {file.map.site < 0 && (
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
              {valid.length} estimated · {rows.length - valid.length} skipped
            </b>
          </p>
          {!!refs.length && (
            <button className="text" onClick={() => setReveal(!reveal)}>
              {reveal ? <EyeOff /> : <Eye />}
              {reveal
                ? "Hide accuracy"
                : "Check against " + refs.length + " known readings"}
            </button>
          )}
          {reveal && (
            <p>
              File MAE{" "}
              <b>
                {fmt(
                  refs.reduce(
                    (a, b) => a + Math.abs(b.result.estimate - b.reference),
                    0,
                  ) / refs.length,
                  2,
                )}{" "}
                {mass}
              </b>
              . This personal check may overlap with training data before
              September 2026.
            </p>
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
              {rows.slice(page * 6, page * 6 + 6).map((r) => (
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
function Result({ row }) {
  const [show, setShow] = useState(false);
  const r = row?.result,
    level = r ? band(r.estimate) : 0;
  const known = row?.reference != null;
  if (!r)
    return (
      <div className="result empty">
        <Landscape level={0} />
        <Wind />
        <h2>Daily PM2.5 estimate</h2>
        <p>Results appear here once the required readings are available.</p>
      </div>
    );
  const studyResult = study.results[r.model];
  return (
    <div className={"result band" + level}>
      <div className="view">
        <Landscape level={level} />
        <div className="resulthead">
          <span>
            <Gauge />
            Daily PM2.5 estimate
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
          {study.stations[row.site]} · {datestr(row.date)}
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
        {!studyResult.bySite[row.site] && (
          <Alert>
            No test rows for this station with this input set. Results below are
            pooled across other stations.
          </Alert>
        )}
        {r.outside.length > 0 && (
          <Alert>
            Outside training range:{" "}
            {r.outside.map((k) => fields[k][0]).join(", ")}. Treat this estimate
            cautiously.
          </Alert>
        )}
        <div className="interval">
          <span>Estimated range</span>
          <b>
            {fmt(r.lower)} – {fmt(r.upper)} {unit}
          </b>
        </div>
        <p className="small">
          On {studyResult.interval.n} station-days, these ranges covered{" "}
          {fmt(studyResult.interval.coverage * 100)}% of readings. The model can
          underestimate pollution spikes.
        </p>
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
            · {modes[r.model]}
          </div>
        )}
      </div>
    </div>
  );
}
function Sensitivity({ row }) {
  const [pct, setPct] = useState(20);
  const r = row.result;
  const items = study.models[r.model].required.map((k) => {
    const start = +row.inputs[k],
      range = study.limits[k];
    const next = Math.min(
      range[1],
      Math.max(range[0], start * (1 + pct / 100)),
    );
    return {
      k,
      delta:
        estimate(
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
        Change one input at a time, within its allowed range. Bars show the
        change in {unit}. This describes the model, not causation.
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
        {modes[r.model]} · {study.models[r.model].name} model
      </small>
    </section>
  );
}
function Report({ model }) {
  const [key, setKey] = useState(model);
  const r = study.results[key],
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
        <p>Five expanding time folds · mean ± standard deviation · {unit}</p>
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
        <p>
          We chose between ridge regression and compact boosting by validation
          MAE. The highlighted model used {m.train.n.toLocaleString("en-IN")}{" "}
          training rows. The later test used {m.test.n} rows from 1 Sep to 20
          Dec 2026. On {r.high.n} days above 60 {unit}, MAE rose to{" "}
          {fmt(r.high.mae, 2)}.
        </p>
        <h3>When other sensors fail</h3>
        <p>
          Of {a.gaps} missing or incomplete station-days in the test period,
          only {a.patterns.full} retained all four inputs. Partial readings
          supported {a.patterns.gas + a.patterns.particle} more. The other{" "}
          {a.patterns.none} required a separate source. The regional model uses
          CAMS inputs from Open-Meteo.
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
                  <td data-name="Prior reading">{fmt(z.persistence.mae, 2)}</td>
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
            Four Pune-area sites, {study.labels.toLocaleString("en-IN")} usable
            daily PM₂.₅ labels, March 2025 to December 2026. Daily means require
            at least 18 covered hours. All stations on a date stay in the same
            fold. Model fitting uses earlier dates only. Error ranges use past
            validation residuals and can miss more often as conditions change.
          </p>
          <p>
            Local station data and regional atmospheric model data are different
            inputs. Results do not establish accuracy outside these stations.
            This is an experimental reconstruction, not an official AQI or a
            current health alert.
          </p>
          <a href={github + "/blob/main/research/STUDY.md"}>
            Read the research report ↗
          </a>
        </details>
      </section>
    </>
  );
}
function App() {
  const [mode, setMode] = useState(0),
    [manual, setManual] = useState(() => sample(0)),
    [external, setExternal] = useState(null);
  const [report, setReport] = useState(location.hash === "#study");
  useEffect(() => {
    const handle = () => {
      setReport(location.hash === "#study");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", handle);
    return () => window.removeEventListener("hashchange", handle);
  }, []);
  let row = external,
    error = "";
  if (!mode) {
    try {
      row = {
        ...manual,
        result: estimate(study, manual.site, manual.date, manual.inputs),
      };
    } catch (e) {
      error = e.message;
      row = null;
    }
  }
  const model = row?.result.model || "full";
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
            <a href={github} className="git" target="_blank" rel="noreferrer">
              GitHub <ArrowUpRight />
            </a>
          </nav>
        </div>
      </header>
      <main className="wrap">
        <div className="intro">
          <div className="eyebrow">
            <MapPin />
            Pune, India
          </div>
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
              ? "A time-based evaluation across four monitoring stations."
              : "Recover a missing daily reading from local sensors or regional air data."}
          </p>
        </div>
        <div hidden={report}>
          <div className="cols">
            <section className="card control">
              <div className="tabs">
                {[
                  [SlidersHorizontal, "Manual"],
                  [Radio, "Live data"],
                  [Upload, "Upload CSV"],
                ].map(([Icon, label], i) => (
                  <button
                    key={i}
                    aria-pressed={i === mode}
                    onClick={() => {
                      if (mode !== i) {
                        setMode(i);
                        setExternal(null);
                      }
                    }}
                  >
                    <Icon />
                    {label}
                  </button>
                ))}
              </div>
              {mode === 0 ? (
                <Manual record={manual} setRecord={setManual} error={error} />
              ) : mode === 1 ? (
                <Live onRecord={setExternal} />
              ) : (
                <Csv onRecord={setExternal} />
              )}
            </section>
            <Result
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
          </div>
          <div className="cols lower">
            {row && <Sensitivity row={row} />}
            <section className="card about">
              <h2>How it works</h2>
              <p>
                When a PM₂.₅ sensor goes offline, other instruments may still
                report. We use those readings to estimate the missing daily
                average for one of four Pune stations.
              </p>
              <div className="pipeline">
                {[
                  [Database, "Readings"],
                  [CircleCheck, "Unit checks"],
                  [Layers, "Model"],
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
              <a className="text" href="#study">
                Explore the five-fold study <ArrowRight />
              </a>
            </section>
          </div>
        </div>
        {report && <Report model={model} />}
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
          </a>
        </div>
      </footer>
    </>
  );
}
const root = createRoot(document.getElementById("root"));
root.render(<p className="loading">Loading the Pune models…</p>);
fetch("./study.json", { cache: "no-cache" })
  .then((r) => r.json())
  .then((s) => {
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
