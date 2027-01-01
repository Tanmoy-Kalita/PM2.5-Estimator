import React from "react";
import { fmt, unit } from "./inference";

function Scores({ baseline, challenger }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Method</th>
            <th>MAE</th>
            <th>MAE above 100</th>
            <th>Hours caught</th>
            <th>False alarms</th>
          </tr>
        </thead>
        <tbody>
          {[baseline, challenger].map((v, i) => (
            <tr key={i}>
              <td>{i ? "Candidate" : "Previous"}</td>
              <td data-name="MAE">{fmt(v.all.mae, 2)}</td>
              <td data-name="MAE above 100">{fmt(v.severe.mae, 2)}</td>
              <td data-name="Hours caught">
                {v.severe.hits} of {v.severe.n}
              </td>
              <td data-name="False alarms">{v.severe.falseAlarms}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export default function PhaseStudy({ study }) {
  const { results: r, stationStudy: s } = study;
  const cv = study.summary[study.chosen];
  return (
    <details className="phaseStudy">
      <summary>New study · Can we catch more extreme hours?</summary>
      <p>
        We tested predictions above 100 {unit} against measured hourly
        concentrations. A false alarm means the estimate exceeded 100 when the
        measurement did not. This is a research threshold, independent of daily
        AQI.
      </p>
      <h3>Does satellite haze help?</h3>
      <p>
        We matched NOAA-20 observations to 3,448 of 9,663 station-hours in a
        December replay across 60 cities. The satellite correction lowered
        average absolute error from 27.49 to 27.00 {unit}, but caught only 494
        of 1,602 extreme hours, down from 597. We kept the regional model and
        show the satellite reading separately.{" "}
        <a href="https://github.com/Tanmoy-Kalita/PM2.5-Estimator/blob/main/research/PHASE6.md">
          Satellite study ↗
        </a>
      </p>
      <h3>Without station history</h3>
      <p>
        The new model combined 24-hour weather patterns with a historical 10 km
        pollution grid and mapped coal capacity. Across five forward folds its
        MAE was {fmt(cv.all.mae[0], 2)} ± {fmt(cv.all.mae[1], 2)} {unit}. The
        independent check covered {r.before.all.n.toLocaleString("en-IN")} hours
        in {study.cities} other locations.
      </p>
      <Scores baseline={r.before} challenger={r.after} />
      <p>
        Both candidates missed more extreme hours. The separate classifier
        caught {r.flag.hits} with {r.flag.falseAlarms} false alarms. We kept the
        previous regional model.
      </p>
      <h3>With earlier station reports</h3>
      <p>
        We also compared station models using{" "}
        {s.before.all.n.toLocaleString("en-IN")} hours at {s.cities} other
        locations. Each prediction used reports published before the estimated
        hour.
      </p>
      <Scores baseline={s.before} challenger={s.after} />
      <p>
        {s.approved
          ? "The new station model passed the release checks."
          : "The station candidate missed the release criteria. The previous model remains active."}{" "}
      </p>
      <h3>Using a different station nearby</h3>
      <p>
        We blended regional estimates with earlier reports from a different
        monitor 0.5–15 km away. Across{" "}
        {study.transfer.before.all.n.toLocaleString("en-IN")} hours, this
        reduced false alarms but missed more extremes. The blend stays offline.
      </p>
      <Scores
        baseline={study.transfer.before}
        challenger={study.transfer.after}
      />
      <p>
        All three studies cover 17–28 December 2026. Performance can change with
        location and season.
      </p>
      <a href="https://github.com/Tanmoy-Kalita/PM2.5-Estimator/blob/main/research/PHASE5.md">
        View methods, limitations and data credits ↗
      </a>
    </details>
  );
}
