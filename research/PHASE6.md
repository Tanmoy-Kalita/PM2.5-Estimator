# Satellite observations and extreme hours

The India live estimator shows [NOAA-20 VIIRS JRR-AOD](https://registry.opendata.aws/noaa-jpss/) separately from the PM2.5 estimate. The existing production models, thresholds, CSV processing and uncertainty intervals remain unchanged.

## What the browser sees

GitHub Pages rebuilds at minute 27 of 00, 06–12 and 18 UTC, subject to scheduling delays. The job checks files ending between 06:00 and 11:00 UTC for India daylight passes, using the first polygon in the file header to shortlist swaths. The geographic window and header filter can miss observations. Each swath contributes a sparse 0.1° grid. Only QCAll = 0 pixels with AOD550 between 0 and 5 count, with at least five per cell. The nominal pixel resolution is 750 m. The displayed value is a pixel-weighted local average for cell centers within 20 km, using the latest pass and adjacent swaths within ten minutes. AOD is dimensionless and includes aerosol above the surface layer.

The browser requires a publication timestamp (S3 LastModified) no later than the requested IST hour, and rejects future snapshots and observations older than 24 hours at fetch. Night, clouds, outages and publication delays can leave gaps. The static build starts with an empty fallback. Published snapshots are also saved as workflow artifacts for 60 days for future availability checks. This is near-real-time context with intermittent coverage.

## Retrospective experiment

The [results](viirs_results.json) cover 46 archived swaths. For bandwidth reasons the pilot chooses at most one swath per sampled day by overlap with rounded public monitor coordinates, without inspecting measured pollution. The online job checks all intersecting swaths. Sample match rates are specific to the pilot. Replay uses file publication time and a 24-hour window relative to each estimate, without simulating later Pages job delays. Archived weather and air grids may have revisions. The December data have already been examined in Phase 5. This is exploratory evidence, unsuitable for certifying real-time performance.

We used the [Phase 5](PHASE5.md) development data. A pre-October CatBoost fit generated subsequent training residuals. Five eight-day windows from 2 November to 11 December evaluated a separate set of 60 cities against a refitted regional baseline. Each fold excluded unreleased labels and validation cities from fitting. Dates without a local pass kept baseline estimates. Calibration weighted each station/pass equally. A positive-only regression on the decayed satellite minus modeled AOD difference fitted zero slope throughout. We then compared bounded ridge corrections with and without satellite terms on identical matched rows. The latter control still uses satellite availability. A logistic detector used the last 30% of available training dates for a cutoff constrained by baseline false alarms there. Training excluded passes shared with calibration. Calibration cannot guarantee the same budget on different cities.

| Method | Five folds MAE ± sample SD | Peak MAE ± SD | December MAE | December peak MAE | Hits / 1,602 | False alarms |
|---|---:|---:|---:|---:|---:|---:|
| Regional CatBoost | 28.12 ± 3.39 | 51.86 ± 14.41 | 27.49 | 51.96 | 597 | 825 |
| Weather and baseline control | 28.00 ± 3.83 | 57.87 ± 19.43 | 26.93 | 53.70 | 506 | 697 |
| With satellite features | 28.02 ± 3.80 | 57.43 ± 19.42 | 27.00 | 54.04 | 494 | 698 |
| Separate detector | — | — | — | — | 601 | 958 |

Errors are absolute concentration differences in µg/m³. Peaks are measured hours above 100 µg/m³, a research threshold. The December replay used 9,663 hours in 60 other cities on 17–28 December 2026. Only 3,448 hours in 38 cities matched satellite observations, including 898 peaks. Satellite features did not beat the control on average. The detector added four hits at the cost of 133 false alarms. Both changes fail the release criteria. A new prospective, multi-season evaluation is needed before using AOD in predictions.

## Reproduction

From the repository root with the Phase 5 development and scoring caches, install h5py 3.14.0 in the research environment. Run `python research/viirs_sample.py --plan` to regenerate the coordinate plan or use the checked-in plan. Run the Sample NOAA archive workflow and download aerosol-sample into .chat-context, or run `python research/viirs_sample.py` locally and move sample.tmp there. Run `python research/viirs_audit.py`. Source objects can change or expire. For a local snapshot use `python research/viirs.py frontend/dist/satellite.json` after the public build.
