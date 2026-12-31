import React, { useState, useRef, useEffect } from "react";
import {
  Search,
  ArrowRight,
  MapPin,
  RefreshCw,
  Radio,
  Clock3,
} from "lucide-react";
import { places, regional, nearest, transfer } from "./india";
import { liveStation, datestr, fmt, unit } from "./inference";
import Landscape from "./Landscape";

export default function IndiaLive({ study, india, onRecord }) {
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
    setBusy(selected ? "Fetching regional data…" : "Finding locations…");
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
      setBusy("Fetching regional data…");
      const data = await regional(point, c.signal);
      if (!c.signal.aborted) {
        setLoaded(data);
        onRecord({ ...data, near: nearest(india.stations, point) });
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
      <p>
        Search results are limited to India. Coordinates work for villages and
        unlisted places. Searches and coordinates go to Open-Meteo.
      </p>
    </div>
  );
}

export function RegionalResult({ row, study, india }) {
  const [station, setStation] = useState(null),
    [loading, setLoading] = useState(false),
    [message, setMessage] = useState("");
  const controller = useRef();
  useEffect(() => () => controller.current?.abort(), []);
  async function fetchStation() {
    const c = new AbortController();
    controller.current = c;
    const t = setTimeout(() => c.abort("timeout"), 25000);
    setLoading(true);
    setMessage("");
    try {
      const item = await liveStation(study, row.near.site, c.signal, row.near);
      if (!c.signal.aborted)
        setStation({
          ...item,
          prediction:
            item.pm10 != null ? transfer(india, item.date, item.pm10) : null,
        });
    } catch (e) {
      setMessage(
        "No recent observation available for this station. The regional value is separate.",
      );
    } finally {
      clearTimeout(t);
      setLoading(false);
    }
  }
  return (
    <div className="result region">
      <div className="view">
        <Landscape level={0} />
        <div className="resulthead">
          <span>
            <Radio />
            Current PM₂.₅
          </span>
          <span className="tag">Regional model</span>
        </div>
        <div className="value" aria-live="polite">
          <strong>{fmt(row.now)}</strong> {unit}
        </div>
        <div className="location">
          <MapPin />
          {row.point.name}
        </div>
        <small>
          {datestr(row.date)} · {row.time} IST
        </small>
      </div>
      <div className="details">
        <b>CAMS Global · about 45 km resolution</b>
        <p>
          This modeled value represents a broad area. Local traffic, smoke and
          street-level conditions can differ.
        </p>
        {row.mean !== null ? (
          <div className="interval">
            <span>{datestr(row.day)} · daily mean</span>
            <b>
              {fmt(row.mean)} {unit}
            </b>
          </div>
        ) : (
          <small>Incomplete data for yesterday.</small>
        )}
        {row.near && (
          <div className="archive-note">
            <small>
              Nearby OpenAQ archive · {row.near.name}, {row.near.city} ·{" "}
              {row.near.km} km away
            </small>
            {station ? (
              <div className="sample">
                {station.pm25 != null ? (
                  <p>
                    <b>
                      {fmt(station.pm25)} {unit}
                    </b>{" "}
                    measured on {datestr(station.date)}. This is a delayed daily
                    observation.
                  </p>
                ) : (
                  <p>No daily PM₂.₅ observation for {datestr(station.date)}.</p>
                )}
                {station.prediction && (
                  <p>
                    India model ·{" "}
                    <b>
                      {fmt(station.prediction.estimate)} {unit}
                    </b>{" "}
                    estimated from daily PM₁₀ of {fmt(station.pm10)} {unit}.{" "}
                    {station.prediction.outside.length > 0
                      ? "Outside the training range."
                      : ""}
                  </p>
                )}
              </div>
            ) : (
              <button
                className="text"
                disabled={loading}
                onClick={fetchStation}
              >
                {loading ? "Checking station…" : "Check archived measurement"}
                <ArrowRight />
              </button>
            )}
            {message && <p role="status">{message}</p>}
          </div>
        )}
      </div>
    </div>
  );
}
export function RegionalChart({ row }) {
  const max = Math.max(...row.values, 1);
  return (
    <section className="card hourly">
      <h2>Yesterday’s hourly profile</h2>
      <p>
        {datestr(row.day)} · Regional PM₂.₅ in {unit} · IST
      </p>
      <div className="spark">
        {row.values.map((v, h) => (
          <span
            key={h}
            title={h + ":00 IST · " + fmt(v) + " " + unit}
            style={{ height: (100 * v) / max + "%" }}
          />
        ))}
      </div>
      <div className="between">
        <small>00:00</small>
        <small>12:00</small>
        <small>23:00</small>
      </div>
      <p>
        Low <b>{fmt(Math.min(...row.values))}</b> · High{" "}
        <b>{fmt(Math.max(...row.values))}</b> {unit}
      </p>
    </section>
  );
}
