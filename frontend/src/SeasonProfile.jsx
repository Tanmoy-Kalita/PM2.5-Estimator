import React, { useState } from "react";
const months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
export function SeasonProfile({ snapshot }) {
  const [month, setMonth] = useState(+snapshot.stamp.slice(5, 7));
  const p = snapshot.profile;
  if (!p) return null;
  const high = Math.max(...p.slice(1, 13));
  return (
    <details className="season">
      <summary>
        How does pollution change here?
        <small>Historical monthly PM₂.₅ · 2021–22</small>
      </summary>
      <div className="seasonValue" aria-live="polite">
        <b>
          {months[month - 1]} · {p[month]} µg/m³
        </b>
        <span>{p[month + 12]}% of days above 100 µg/m³</span>
      </div>
      <div
        className="seasonBars"
        role="group"
        aria-label="Compare monthly averages"
      >
        {months.map((m, i) => (
          <button
            type="button"
            key={m}
            aria-label={m + " · " + p[i + 1] + " micrograms per cubic metre"}
            aria-pressed={i + 1 === month}
            onClick={() => setMonth(i + 1)}
          >
            <span
              style={{ height: Math.max(3, (p[i + 1] / high) * 85) + "px" }}
            />
            {m}
          </button>
        ))}
      </div>
      <p>
        Select a month to explore historical estimates for this area. These
        daily values come from a 10 km satellite-based model. They do not
        measure current pollution.{" "}
        <a href="https://doi.org/10.5281/zenodo.13694585">Kawano et al. ↗</a>
      </p>
    </details>
  );
}
