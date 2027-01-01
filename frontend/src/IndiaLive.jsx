import { SeasonProfile } from "./SeasonProfile";
import { comparisonLabel } from "./extreme.js";
import React, { useState, useRef, useEffect } from "react";
import {
  Download,
  MapPin,
  RefreshCw,
  Radio,
  Clock3,
  LoaderCircle,
} from "lucide-react";
import { places } from "./india";
import {
  fetchRegional,
  predictRegional,
  istHour,
  stationCheck,
  signals,
  slotLabel,
} from "./hourly";
import { datestr, fmt, unit, number } from "./inference";
import { ModelRun, Predict, EditButton, EditFields } from "./ModelRun";
import Landscape from "./Landscape";
import { weatherFields, weatherLabels } from "./weather";

import { getSatellite } from "./satellite.js";

function Satellite({ point, stamp }) {
  const [reading, setReading] = useState(undefined);
  useEffect(() => {
    let active = true;
    getSatellite(point, stamp).then((value) => {
      if (active) setReading(value);
    });
    return () => {
      active = false;
    };
  }, [point, stamp]);
  return (
    <details className="weatherPanel satellite">
      <summary>
        Satellite view
        <small aria-live="polite">
          {reading === undefined
            ? "Checking the last pass…"
            : reading
              ? "Aerosol optical depth · " + reading.aod.toFixed(2)
              : "No recent reading nearby"}
        </small>
      </summary>
      <p className="context">
        {reading ? (
          <>
            NOAA-20 VIIRS ·{" "}
            {new Date(reading.end * 1000).toLocaleString("en-IN", {
              timeZone: "Asia/Kolkata",
              dateStyle: "medium",
              timeStyle: "short",
            })}{" "}
            IST. Average of {reading.count.toLocaleString("en-IN")} high-quality
            pixels in grid cells centered within 20 km.{" "}
          </>
        ) : (
          "We look for a daylight pass from the last 24 hours. Clouds or reporting delays can leave gaps. "
        )}
        Aerosol optical depth at 550 nm measures how much particles block light
        through the whole atmosphere. It has no units. Higher values can mean
        more haze aloft. This observation is shown for context and does not
        change your estimate or alerts.{" "}
        <a href="https://registry.opendata.aws/noaa-jpss/">NOAA data ↗</a>
      </p>
    </details>
  );
}

function WeatherReadings({ values: w }) {
  if (!w)
    return (
      <p className="context">
        Weather or recent history is unavailable. We’ll use the seven-input
        regional model.
      </p>
    );
  return (
    <details className="weatherPanel">
      <summary>
        Local weather and air trends
        <small>
          {fmt(w.temperature_2m)} °C · Wind {fmt(w.wind_speed_10m)} km/h ·
          Mixing height {fmt(w.boundary_layer_height, 0)} m
        </small>
      </summary>
      <dl>
        {Object.entries(weatherFields).map(([k, [label, u]]) => (
          <div key={k}>
            <dt>{label}</dt>
            <dd>
              {w[k]} {u}
            </dd>
          </div>
        ))}
        <div>
          <dt>Inversion indicator</dt>
          <dd>
            {w.inversion > 0 ? "+" : ""}
            {fmt(w.inversion)} °C
          </dd>
        </div>
        <div>
          <dt>PM₁₀ change · 6 h</dt>
          <dd>
            {w.pmTrend6 > 0 ? "+" : ""}
            {fmt(w.pmTrend6)} {unit}
          </dd>
        </div>
      </dl>
      <p className="context">
        The inversion indicator compares air at 80 m and 2 m. A positive value
        suggests warmer air above the surface, which can limit mixing. These are
        GFS model values.
        {Number.isFinite(w.built) && (
          <>
            {" "}
            The surrounding area is roughly {fmt(w.built / 9, 0)}% built up,{" "}
            {fmt(w.crop / 9, 0)}% cropland and {fmt(w.trees / 9, 0)}% tree
            cover. These are sample estimates across about 12 km from{" "}
            <a href="https://esa-worldcover.org/en/data-access">
              ESA WorldCover 2021
            </a>
            . Land cover is shown for context.
          </>
        )}
      </p>
    </details>
  );
}

const units = (k) => (k === "aerosol_optical_depth" ? "" : unit);
export default function IndiaLive({ hourly, monitors, onRecord, onReady }) {
  const [query, setQuery] = useState("Guwahati"),
    [options, setOptions] = useState([]),
    [active, setActive] = useState(null),
    [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [loaded, setLoaded] = useState(null),
    [draft, setDraft] = useState(null);
  const current = useRef();
  useEffect(() => () => current.current?.abort(), []);
  function clear() {
    current.current?.abort();
    setError("");
    setLoaded(null);
    setDraft(null);
    setBusy("");
    onReady(false);
    onRecord(null);
  }
  async function load(text, selected = null) {
    clear();
    const c = new AbortController();
    current.current = c;
    const t = setTimeout(() => c.abort("timeout"), 24000);
    setBusy(selected ? "Fetching model inputs…" : "Finding locations…");
    try {
      let point = selected;
      if (!point) {
        const results = await places(text, c.signal);
        if (c.signal.aborted) return;
        setOptions(results);
        const exact = results.filter(
          (p) =>
            p.name.split(",")[0].toLowerCase() === text.trim().toLowerCase(),
        );
        if (results.length > 1 && exact.length !== 1) return;
        point = exact[0] ?? results[0];
      }
      setActive(point);
      setBusy("Fetching model inputs…");
      const data = await fetchRegional(
        point,
        c.signal,
        monitors.stations,
        hourly.extreme || !!hourly.model.enhanced,
      );
      if (!c.signal.aborted) {
        setLoaded(data);
        onReady(true);
      }
    } catch (e) {
      if (current.current !== c) return;
      if (c.signal.reason === "timeout")
        setError("Request timed out. Try again.");
      else if (!c.signal.aborted)
        setError(
          e instanceof TypeError
            ? "Unable to reach the provider. Try again."
            : e.message,
        );
    } finally {
      clearTimeout(t);
      if (current.current === c) setBusy("");
    }
  }
  function edit(q) {
    clear();
    setOptions([]);
    setActive(null);
    setQuery(q);
  }
  function revise(inputs) {
    setDraft(inputs);
    setError("");
    onRecord(null);
    onReady(!!(inputs || loaded));
  }
  function predict() {
    setError("");
    try {
      let inputs = null;
      if (draft) {
        inputs = {};
        for (const [k, name] of Object.entries(signals)) {
          const limit = k === "aerosol_optical_depth" ? 20 : 100000;
          let n;
          try {
            n = number(draft[k]);
          } catch {
            throw Error("Enter a number for " + name + ".");
          }
          if (n < 0 || n > limit)
            throw Error(
              name +
                " must be between 0 and " +
                limit +
                (units(k) ? " " + units(k) : "") +
                ".",
            );
          inputs[k] = n;
        }
      }
      const stamp = istHour(),
        point = { name: "Manual scenario" };
      const snapshot = loaded ?? {
        point,
        site: point.name,
        stamp,
        time: stamp.slice(11),
        date: stamp.slice(0, 10),
        source: "regional",
      };
      onRecord(predictRegional(hourly.model, snapshot, inputs));
    } catch (e) {
      setError(e.message);
      onRecord(null);
    }
  }
  return (
    <div className="finder">
      {!draft && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            load(query, active);
          }}
        >
          <label>
            City, town or coordinates
            <input
              type="search"
              placeholder="Search India or enter 26.18, 91.74"
              value={query}
              onChange={(e) => edit(e.target.value)}
              maxLength={110}
            />
          </label>
          {!options.length && (
            <div className="quick">
              {["Guwahati", "Delhi", "Bengaluru", "Pune"].map((city) => (
                <button
                  type="button"
                  key={city}
                  aria-pressed={query === city}
                  onClick={() => edit(city)}
                >
                  {city}
                </button>
              ))}
            </div>
          )}
          {options.length > 1 && !active && (
            <div className="matches">
              {!active && (
                <small>Choose a location to fetch its readings.</small>
              )}
              {options.map((p, i) => (
                <button
                  type="button"
                  key={i}
                  aria-pressed={active === p}
                  onClick={() => load(query, p)}
                >
                  <MapPin />
                  {p.name}
                  <small>
                    {fmt(p.lat, 2)}°, {fmt(p.lon, 2)}°
                  </small>
                </button>
              ))}
            </div>
          )}
          <div className="runActions">
            <button
              className={"primary fetch" + (loaded ? " fetched" : "")}
              disabled={!!busy || query.trim().length < 2}
            >
              {busy ? <LoaderCircle className="spin" /> : <Download />}
              {busy || "Fetch Live Data"}
            </button>
            <Predict disabled={!!busy || !loaded} onClick={predict} />
          </div>
        </form>
      )}
      {loaded && (
        <div className="source-line">
          <Clock3 />
          {loaded.point.name} · {datestr(loaded.date)} · {loaded.time} IST
        </div>
      )}
      <div className="editLine">
        <b>
          {draft
            ? "Manual inputs"
            : loaded
              ? "CAMS Global"
              : "Have your own readings?"}
        </b>
        <EditButton
          editing={!!draft}
          disabled={!!busy}
          loaded={!!loaded}
          onClick={() => revise(draft ? null : { ...loaded?.inputs })}
        />
      </div>
      {draft ? (
        <>
          <EditFields
            labels={signals}
            values={draft}
            units={units}
            onChange={revise}
          />
          <p className="context">
            Use regional concentrations for{" "}
            {loaded ? loaded.time + " IST" : "the current hour in India"}.
            Aerosol optical depth has no unit. Manual scenarios use the
            seven-input model without weather or station comparisons.
          </p>
        </>
      ) : loaded ? (
        <div className="features">
          <div>
            {Object.entries(signals).map(([k, name]) => (
              <span key={k}>
                {name}
                <b>
                  {loaded.inputs[k]} {units(k)}
                </b>
              </span>
            ))}
          </div>
          <small>
            Coordinates · {fmt(loaded.point.lat, 4)}° N,{" "}
            {fmt(loaded.point.lon, 4)}° E<br />
            The model excludes provider PM₂.₅.
          </small>
          <WeatherReadings values={loaded.weather} />
          <Satellite
            key={loaded.point.lat + "," + loaded.point.lon + loaded.stamp}
            point={loaded.point}
            stamp={loaded.stamp}
          />
          <SeasonProfile
            key={loaded.point.lat + "," + loaded.point.lon + loaded.stamp}
            snapshot={loaded}
          />
          {loaded.fires && (
            <details className="weatherPanel firePanel">
              <summary>
                Nearby thermal hotspots{" "}
                <small>{loaded.fires.count} detections within 100 km</small>
              </summary>
              <p className="context">
                NOAA-20 VIIRS · 24 hours ending{" "}
                {new Date(loaded.fires.asOf * 1000).toLocaleString("en-IN", {
                  timeZone: "Asia/Kolkata",
                  dateStyle: "medium",
                  timeStyle: "short",
                })}{" "}
                IST. These satellite detections can include industrial heat and
                repeat observations. Smoke may travel in other directions. The
                model does not use this count.{" "}
                <a href="https://firms.modaps.eosdis.nasa.gov/">NASA FIRMS ↗</a>
              </p>
            </details>
          )}
        </div>
      ) : (
        <p className="context">
          Enter all seven values yourself or edit the ones we fetch.
        </p>
      )}
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {draft && <Predict disabled={!!busy} onClick={predict} />}
    </div>
  );
}

export function StationHistory({ row, model, local, onMatch }) {
  const [index, setIndex] = useState(-1),
    [attempt, setAttempt] = useState(0),
    [check, setCheck] = useState(null),
    [error, setError] = useState("");
  const stations = row.candidates;
  useEffect(() => {
    onMatch(check ? { row, check } : null);
    return () => onMatch(null);
  }, [check, row, onMatch]);
  useEffect(() => {
    if (!stations.length) return;
    const c = new AbortController(),
      timer = setTimeout(() => c.abort("timeout"), 28000);
    let active = true;
    setCheck(null);
    setError("");
    async function verify() {
      let failed = false;
      for (const station of index < 0
        ? stations.slice(0, 3)
        : [stations[index]]) {
        try {
          const result = await stationCheck(
            model,
            station,
            c.signal,
            local,
            row.stamp,
          );
          if (active && result) {
            setCheck(result);
            return;
          }
        } catch {
          failed = true;
        }
        if (!active || c.signal.aborted) break;
      }
      if (active)
        setError(
          failed
            ? "Couldn't complete the station check. The hourly estimate is still available."
            : "No matching station hours in the past 14 days.",
        );
    }
    verify().finally(() => clearTimeout(timer));
    return () => {
      active = false;
      clearTimeout(timer);
      c.abort();
    };
  }, [index, attempt, row, model, local]);
  const latest = check?.pairs.at(-1);
  return (
    <div className="card stationHistory" id="stationDetails" tabIndex={-1}>
      <div className="between">
        <h2>Nearby monitor</h2>
        <small>OpenAQ archive</small>
      </div>
      {!stations.length ? (
        <p>
          No listed monitor within 35 km. We can estimate PM₂.₅ here, but we
          have no nearby measurements to compare it with.
        </p>
      ) : (
        <>
          {stations.length > 1 && (
            <select
              aria-label="Comparison station"
              value={index}
              onChange={(e) => {
                setCheck(null);
                setError("");
                setIndex(+e.target.value);
              }}
            >
              <option value={-1}>Nearest reporting station</option>
              {stations.map((s, i) => (
                <option key={s.site} value={i}>
                  {s.name} · {fmt(s.km)} km
                </option>
              ))}
            </select>
          )}
          <div role="status">
            {error ? (
              <>
                <p>{error}</p>
                <button
                  className="text"
                  onClick={() => setAttempt(attempt + 1)}
                >
                  Retry station check <RefreshCw />
                </button>
              </>
            ) : !check ? (
              <p className="checking">
                Matching a recent observation with the model…
              </p>
            ) : (
              <>
                <p className="stationName">
                  <a
                    href={
                      "https://explore.openaq.org/locations/" +
                      check.station.site
                    }
                    target="_blank"
                    rel="noreferrer"
                  >
                    {check.station.name} ↗
                  </a>{" "}
                  · {fmt(check.station.km)} km away
                </p>
                {check.current ? (
                  <div className="stationNow">
                    <div className="between">
                      <b>Station estimate · {row.time} IST</b>
                      <strong>
                        {fmt(check.current.estimate)} {unit}
                      </strong>
                    </div>
                    <small>
                      Range {fmt(check.current.lower)}–
                      {fmt(check.current.upper)} {unit} · Uses{" "}
                      {check.current.sources.length} earlier reports. Local
                      spikes may still be missed.
                    </small>
                    <ModelRun result={check.current} />
                    <details className="sourceDates">
                      <summary>How this estimate works</summary>
                      <p>
                        The model adjusts this monitor’s typical level for the
                        time of day using regional conditions. It uses only
                        reports available by the start of the hour.
                      </p>
                      <p>
                        History used ·{" "}
                        {check.current.sources.map(datestr).join(" · ")}
                      </p>
                    </details>
                  </div>
                ) : (
                  <p className="small">
                    Insufficient history or inputs for a current station
                    estimate. The regional estimate is still available.
                  </p>
                )}
                <div className="pastCheck">
                  Earlier comparison ·{" "}
                  {latest.sources.length ? "Station model" : "Regional model"}
                </div>
                <span className="matchedTime">
                  {datestr(check.date)} ·{" "}
                  {slotLabel(+latest.stamp.slice(11, 13))}
                </span>
                <div className="matchedValues">
                  <span>
                    Predicted<strong>{fmt(latest.predicted)}</strong>
                  </span>
                  <span>
                    Reported<strong>{fmt(latest.actual)}</strong>
                  </span>
                  <span>
                    Abs. error<strong>{fmt(latest.error)}</strong>
                  </span>
                </div>
                <small>
                  All values in {unit}.{" "}
                  {latest.sources.length > 0 && (
                    <>
                      The regional model alone predicted{" "}
                      <b>{fmt(latest.regional)}</b>.{" "}
                    </>
                  )}
                  This comparison uses delayed measurements at the same place
                  and hour.
                </small>
                {check.quality && (
                  <p className="ratioNote">
                    <b>Check the source.</b> In {check.quality.near} of{" "}
                    {check.quality.n} paired readings that day, PM₂.₅ was about{" "}
                    {fmt(100 * check.quality.ratio, 1)}% of PM₁₀. The two values
                    may be linked. Treat the comparison with caution.
                  </p>
                )}
                <details className="pairs">
                  <summary>
                    {check.pairs.length} matched hours · MAE {fmt(check.mae, 2)}{" "}
                    {unit}
                  </summary>
                  <p>
                    {latest.sources.length > 0 && (
                      <>
                        For the last hour above, the station model used reports
                        from {latest.sources.map(datestr).join(", ")}.{" "}
                      </>
                    )}
                    The regional model fills hours with insufficient history.
                    Each hourly mean includes at least three quarter-hour
                    readings. The times below mark the start of each hour in
                    India.
                  </p>
                  <table>
                    <thead>
                      <tr>
                        <th>Hour</th>
                        <th>Predicted</th>
                        <th>Reported</th>
                        <th>Error</th>
                      </tr>
                    </thead>
                    <tbody>
                      {check.pairs.map((pair) => (
                        <tr key={pair.stamp}>
                          <td>{pair.stamp.slice(11)}</td>
                          <td>{fmt(pair.predicted)}</td>
                          <td>{fmt(pair.actual)}</td>
                          <td>{fmt(pair.error)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </details>
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
}

export function RegionalResult({ row, hourly, comparison }) {
  const { result: r } = row;
  const enhanced = r.model === "weather",
    report = r.phase5
      ? hourly.extreme.phase5.results
      : r.updated
        ? hourly.extreme.results
        : enhanced
          ? hourly.weather.results
          : hourly.results;
  return (
    <div className="result region">
      <div className="view">
        <Landscape level={0} />
        <div className="resulthead">
          <span>
            <Radio />
            {row.scenario ? "Manual scenario" : "Regional PM₂.₅ prediction"}
          </span>
          <span className="tag">AirRecover ML</span>
        </div>
        <div className="value" aria-live="polite">
          <strong>{fmt(r.estimate)}</strong> {unit}
        </div>
        <div className="location">
          <MapPin />
          {row.point.name}
        </div>
        <small>
          {datestr(row.date)} · {slotLabel(+row.time.slice(0, 2))}
        </small>
      </div>
      <div className="details">
        {r.updated && (
          <details
            className={
              "peakSignal" +
              (Math.max(r.estimate, r.reference) > 100 ? " raised" : "")
            }
          >
            <summary>
              {comparisonLabel(r.estimate, r.reference)} {unit}
            </summary>
            <div className="between">
              <span>Winter model</span>
              <b>
                {fmt(r.estimate)} {unit}
              </b>
            </div>
            <div className="between">
              <span>Earlier model</span>
              <b>
                {fmt(r.reference)} {unit}
              </b>
            </div>
            <p>
              Both use regional air and weather data. The winter model had
              smaller average errors in December testing but missed more extreme
              hours. Either model can miss a spike or overestimate pollution.
              This comparison is experimental.
            </p>
          </details>
        )}
        {comparison?.current && (
          <button
            className="stationJump"
            onClick={() => document.getElementById("stationDetails")?.focus()}
          >
            <span>
              Station estimate · {fmt(comparison.station.km)} km away
              <small>{comparison.station.name}</small>
            </span>
            <strong>
              {fmt(comparison.current.estimate)} {unit} ↓
            </strong>
          </button>
        )}
        <div className="between">
          <b>Estimated range</b>
          <b>
            {fmt(r.lower)} – {fmt(r.upper)} {unit}
          </b>
        </div>
        <p className="small">
          {row.scenario
            ? "Manual scenario. This range was calibrated on regional data."
            : enhanced
              ? "Weather and 24-hour air trends included."
              : "Weather or trends unavailable. Using the seven-input model."}{" "}
          During testing, this range covered {fmt(report.coverage * 100)}% of
          hourly readings and {fmt(report.peakCoverage * 100)}% of those above
          60 {unit}. Local spikes can be higher.
        </p>
        {!!r.outside.length && (
          <p className="alert">
            Outside the training range for{" "}
            {r.outside
              .map((k) => signals[k] || weatherLabels[k] || k)
              .join(", ")}
            . Use caution.
          </p>
        )}
        <ModelRun result={r} />
      </div>
    </div>
  );
}
