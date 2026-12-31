# AirRecover Pune release checks

This page records the original Pune release. See [India coverage and independent checks](INDIA.md) for the later extension.

[Public estimator](https://tanmoy-kalita.github.io/PM2.5-Estimator/) · [Deployed revision](https://github.com/Tanmoy-Kalita/PM2.5-Estimator/commit/033f407c516323be0398bcbddae5fd821ff5a3c3) · [Successful deployment](https://github.com/Tanmoy-Kalita/PM2.5-Estimator/actions/runs/53047001795) · [Study and comparison tables](STUDY.md)

Checked on 1 January 2027 IST. The estimator runs entirely in the browser. The repo also includes a separate, loopback-only FastAPI service for local testing and training. The public app does not require Docker or a running PC.

## What changed

The original site trained models to reproduce Open-Meteo data or a labeled CSV. It could interpolate future values and missing labels before splitting, and cross-validation included test rows. The public study now uses measured station PM2.5, requires adequate hourly coverage, keeps each date together and validates only on later dates. Learned transformations are fitted on training rows. The training lab no longer interpolates missing values or includes its holdout in CV. Its experimental results are separate from the public benchmark.

The deployed path is a manual record, a locally parsed file, or one explicitly requested provider response. Unit checks, input availability, station and month determine the feature vector. One of four tree ensembles returns a concentration and an empirical range. The application can compare against an observation after scoring. It never substitutes an estimate for a measured value in a CSV.

## Release checklist

| Status | Check | Evidence |
| --- | --- | --- |
| Pass | Public resources | HTTP 200 for all 11 static files and five distinct external destinations. The model and metrics JSON matched the local artifact byte for byte. |
| Pass | Browser | Chromium at 1,360 and 390 px on Pages and 1,280 and 360 px locally. No page overflow, console exceptions, unexpected HTTP errors or missing assets in the normal paths tested. |
| Pass | Manual estimation | All four stations, four presets, hidden references, reset, each field and slider, upper/lower bounds, missing channels, invalid values, dates and partial input selection. Presets agreed with Python to display precision. |
| Pass | Interpretation | Band labels, concentration units, range display, diagram, all four sensitivity changes and chart hover text. The browser checked all four selected model rows against the saved CV and test metrics. |
| Pass | CSV | Template, single and multiple rows, remapping, missing targets, comparisons, duplicates, invalid data, pagination, file and row limits, 10,000-row export. No network calls during upload, scoring or export. |
| Pass | Providers | Both live sources at all four stations, refresh and comparison. Separate simulations for incomplete regional data and HTTP 429 produced inline feedback. Manual entry continued working. |
| Pass | Python and JavaScript | 45 Python cases and 3 Node tests. Wrong units, unsupported stations, invalid targets, stuck sensors, date splits and target exclusion are covered across the two suites. |
| Pass | API | Health, config, location search, live and CSV datasets, download, training submission, job polling and prediction. Real Pune query returned 365 daily lab records. Local CORS preflights accepted development origins and rejected an unrelated origin. |
| Pass | Rejection paths | Missing or malformed JSON, negative and implausible concentrations, unknown fields and invalid dates returned 422. Missing resources returned 404, wrong method 405, oversized CSV 413 and simulated upstream failure 503. Final container logs showed no traceback or HTTP 5xx during real requests. |
| Pass | Training | All 15 experimental lab models completed on 23 and 60 synthetic rows, including five-fold validation for six ML regressors. These smoke tests establish execution only. |
| Pass | Inference agreement | All 1,154 eligible test row and model combinations matched between portable Python, JavaScript and the running Docker API. Maximum absolute prediction difference was 0. Training also checks the exported model against scikit-learn within 1e-8. |

The browser checks used viewport emulation on one machine. Third-party providers can change their records, rate limits and availability. Passing these checks is evidence for this release only.

## Recent observations outside the benchmark

The [additional check](../tests/archive_check.py) kept the deployed model fixed and inspected 21–28 December 2026. Of 32 possible station-days, 30 had archive files and 11 supported both estimation and comparison with the reported PM2.5 channel. Python produced the daily inputs from the archive. The production CSV interface returned all 11 estimates, lower and upper bounds to export precision, preserved the measurements and showed the same MAE.

| Eligible cases | Count | MAE in µg/m³ |
| --- | ---: | ---: |
| Full station inputs | 5 | 6.05 |
| PM10 only | 6 | 15.17 |
| Combined | 11 | 11.03 |

This short, incomplete period cannot establish performance on days with missing targets. The principal test period remains 1 September through 20 December 2026. [Full results](results.json) include per-station sample counts, transfer checks, high-day errors and uncertainty coverage.

## Hosting and footprint

[GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages) serves 443,396 uncompressed bytes including fonts, artwork and the 68,190-byte [model bundle](../frontend/public/study.json). Its SHA-256 is `db6b444eabdebe70eb34e0e15b9b1dff067ffc3ff5a04e2d4c9311675ba1efac`. There is no backend process to wake. The optional training image occupied 3.26 GB. Docker reported about 74–91 MiB at idle and 452 MiB with roughly one CPU core in use during a training sample. These snapshots do not measure peak requirements.

## Repeat the checks

Follow the [setup and study instructions](../README.md#reproduce-the-study) first. The full parity test uses the generated daily table. Start Docker Compose for API checks. The browser tests need Chromium and internet access.

```sh
python -m pytest -q tests/test_estimator.py
node --test frontend/test/inference.test.js
python tests/smoke_api.py --all --small
python tests/smoke_api.py --all
python tests/parity.py http://127.0.0.1:8501
python tests/browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/ 1360 390
python tests/archive_check.py
```
