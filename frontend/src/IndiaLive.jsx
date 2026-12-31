import React, { useState, useRef, useEffect } from "react";
import { Search, MapPin, RefreshCw, Radio, Clock3 } from "lucide-react";
import { places } from "./india";
import { regional, stationCheck, signals, slotLabel } from "./hourly";
import { datestr, fmt, unit } from "./inference";
import Landscape from "./Landscape";

export default function IndiaLive({ hourly, monitors, onRecord }) {
  const [query, setQuery] = useState(""),
    [options, setOptions] = useState([]),
    [active, setActive] = useState(null),
    [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [loaded, setLoaded] = useState(null);
  const current = useRef();
  useEffect(() => () => current.current?.abort(), []);
  function clear() {
    current.current?.abort();
    setError("");
    setLoaded(null);
    setBusy("");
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
        if (results.length > 1) return;
        point = results[0];
      }
      setActive(point);
      setBusy("Fetching model inputs…");
      const data = await regional(
        point,
        c.signal,
        hourly.model,
        monitors.stations,
      );
      if (!c.signal.aborted) {
        setLoaded(data);
        onRecord(data);
      }
    } catch (e) {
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
  return (
    <div className="finder">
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
            {["Guwahati", "Delhi", "Bengaluru"].map((city) => (
              <button
                type="button"
                key={city}
                onClick={() => {
                  edit(city);
                  load(city);
                }}
              >
                {city}
              </button>
            ))}
          </div>
        )}
        {options.length > 1 && (
          <div className="matches">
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
        {(!options.length || active || busy) && (
          <button
            className="primary"
            disabled={!!busy || query.trim().length < 2}
          >
            {loaded ? <RefreshCw /> : <Search />}
            {busy ||
              (loaded
                ? "Refresh location"
                : active
                  ? "Fetch location"
                  : "Find location")}
          </button>
        )}
      </form>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {loaded && (
        <div className="source-line">
          <Clock3 />
          Requested point · {fmt(loaded.point.lat, 4)}° N,{" "}
          {fmt(loaded.point.lon, 4)}° E
        </div>
      )}
      {loaded ? (
        <details className="features" open>
          <summary>Model inputs · CAMS Global</summary>
          <div>
            {Object.entries(signals).map(([k, name]) => (
              <span key={k}>
                {name}
                <b>
                  {fmt(loaded.inputs[k], k === "aerosol_optical_depth" ? 2 : 1)}{" "}
                  {k === "aerosol_optical_depth" ? "" : unit}
                </b>
              </span>
            ))}
          </div>
          <small>
            The regional model also uses local hour and month. The separate
            station estimate can use PM₂.₅ reports from 4 to 16 days earlier.
          </small>
        </details>
      ) : (
        <p>
          Choose a place to run the model. For unlisted towns or villages, enter
          latitude and longitude. Searches and coordinates go to Open-Meteo.
        </p>
      )}
    </div>
  );
}

function StationHistory({ row, model, local, onMatch }) {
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
    <div className="stationHistory">
      <div className="between">
        <b>Nearby monitor</b>
        <small>OpenAQ archive</small>
      </div>
      {!stations.length ? (
        <p>
          No listed monitor within 35 km. There is no measured value to compare
          here.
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

export function RegionalResult({ row, hourly, onMatch }) {
  const { result: r } = row;
  return (
    <div className="result region">
      <div className="view">
        <Landscape level={0} />
        <div className="resulthead">
          <span>
            <Radio />
            Regional PM₂.₅ prediction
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
        <div className="between">
          <b>Estimated range</b>
          <b>
            {fmt(r.lower)} – {fmt(r.upper)} {unit}
          </b>
        </div>
        <p className="small">
          Based on regional inputs at roughly 45 km resolution. The range
          covered {fmt(hourly.results.coverage * 100)}% of held-out station
          hours. Pollution peaks can be underestimated.
        </p>
        {!!r.outside.length && (
          <p className="alert">
            Outside the training range for{" "}
            {r.outside.map((k) => signals[k]).join(", ")}. Use caution.
          </p>
        )}
        <StationHistory
          row={row}
          model={hourly.model}
          local={hourly.station?.model}
          onMatch={onMatch}
        />
      </div>
    </div>
  );
}
