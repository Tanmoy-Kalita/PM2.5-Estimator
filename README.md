# AirRecover · PM2.5 Estimator

[Open the live estimator](https://tanmoy-kalita.github.io/PM2.5-Estimator/) · [Phase 6 satellite study](research/PHASE6.md) · [Phase 5 validation](research/PHASE5.md) · [Winter estimates and extreme hours](research/EXTREMES.md) · [Weather and peak validation](research/WEATHER.md) · [Station history and peaks](research/PEAKS.md) · [Regional study](research/HOURLY.md) · [Daily India study](research/INDIA.md) · [Pune study](research/STUDY.md) · [Pune metrics](research/results.json) · [Release checks](research/HOURLY.md#release-checks)

AirRecover predicts hourly PM2.5 across India, compares estimates with nearby monitors and fills missing daily station readings. Choose a city or coordinates under **Live Data**, click **Fetch Live Data**, review the inputs and click **Predict PM2.5**. For your own measurements, open **Upload CSV**. Your file stays on your device.

[![AirRecover comparing hourly predictions with reported PM2.5 in Guwahati](docs/india.png)](https://tanmoy-kalita.github.io/PM2.5-Estimator/)

## Phase 5 findings

Open **How does pollution change here?** after fetching a location to explore monthly PM2.5 estimates from 2021–22. The chart uses [Kawano et al.’s 10 km historical dataset](https://doi.org/10.5281/zenodo.13694585). Select **Model study** to inspect the new comparisons. The [regional, station and nearby-monitor trials](research/PHASE5.md) cut false alarms but caught fewer extreme hours. The live prediction models and thresholds remain unchanged.

## Live Data

**Live Data** opens with an India-wide search for the current hour. Fetching retrieves seven regional inputs from [CAMS via Open-Meteo](https://open-meteo.com/en/docs/air-quality-api). The request excludes provider PM2.5. The browser combines these inputs with [NOAA GFS weather via Open-Meteo](https://open-meteo.com/en/docs/gfs-api), local terrain and the last 24 hours of air trends. From October through January, a 144-tree CatBoost model estimates PM2.5 on your device. A comparison shows whether the earlier 96-tree model agrees about crossing 100 µg/m³. The earlier model serves the other months. Satellite land cover and recent NASA FIRMS thermal detections provide local context and do not enter the estimate. Expand **Local weather and air trends** to inspect conditions. Manual scenarios and incomplete weather or trend records use the previous regional model. For a nearby monitor with sufficient earlier reports, a second model estimates the adjustment to its historical profile. The chart compares predictions with delayed [OpenAQ reports](https://docs.openaq.org/aws/about) at matching locations and hours. Hover, tap or use arrow keys to inspect hourly values and absolute error.

To explore the daily study, choose **Try a daily example from Pune** under **How it works**. It uses the last complete regional day or a qualifying archived day from one of four stations. Fetching and scoring are separate here too. The app chooses the daily model based on the available readings.

Choose **Manual entry** to start without a provider, or **Edit manually** to change fetched inputs. Editing clears the previous result. Press **Predict PM2.5** to score the new values. Manual hourly scenarios skip station comparisons. **Restore fetched values** brings back the untouched inputs. For daily examples and sliders, select **Try a daily example from Pune → Manual entry**. Choose **Anywhere in India** to return to the hourly search.

## Upload CSV

Use measured PM10 at an Indian station, select one of four studied Pune stations, or learn from your own station history. PM2.5 is optional for the two pretrained methods. Private training needs 60 earlier complete labeled days per site, with separate predictions and error checks for each site. Switch between stations in the chart and check predictions against known readings. The export keeps the observations and adds estimates, ranges, model names, status and reasons. Files stay in the browser. No API key or sign-in is required.

## Inspect a prediction

Expand **How this prediction was calculated** for the baseline, the combined adjustments and the final estimate. For boosted models, select any tree to see the actual input checks and its signed adjustment. Each tree output already includes the learning rate. The monitor model starts with its historical profile and adds a learned correction. Private ridge predictions show how the standardized inputs adjust the station’s earlier mean.

[Browser timing](frontend/src/computation.js) uses the performance clock around the tree evaluation that produced the displayed number. If a single run falls within one clock tick, the app reports a labeled mean of 512 repeat evaluations of the same inputs. If no measurable interval is available, the app says so. Local ridge timings include the per-row fit. CSV batch time includes validation and scoring. Network transfers, history retrieval and rendering are separate. Timings vary by browser, hardware and load.

Station gap filling reconstructs a finished day. The hourly model uses CAMS Global inputs at roughly 45 km resolution. Local pollution spikes can be missed. The current hour has no matching real-time observation in this archive. [CPCB concentration bands](https://airquality.cpcb.gov.in/ccr_docs/About_AQI.pdf) provide context for one pollutant. Official AQI requires other information.

## Example input

```csv
station,date,pm10,o3,relativehumidity,temperature,pm25
Katraj Dairy,2026-11-17,103.764,10.022,51.021,34.791,48.685
Wakad,2026-09-21,40.401,28.24,67.869,28.864,
```

Use one row per station and completed day in India. Concentrations are in µg/m³, humidity in percent and temperature in °C. The India model requires date and PM10. Pune also supports ozone, humidity and temperature together. For private training, map at least one measured input and historical PM2.5. Blank cells mean missing. Include a station column for multiple sites. File limits are 10 MiB, 10,000 rows and 100 columns. Do not substitute AQI values for concentrations.

## What the evidence supports

The [expanded winter model](research/EXTREMES.md) trained on 83,700 hours across 90 cities. On 3,945 hours across 30 unseen locations, MAE fell from 30.84 to 27.32 µg/m³, but extreme-hour recall declined from 43.3% to 32.5%. In another 30 cities, MAE fell from 24.18 to 23.39 and the model caught 38 of 239 extreme hours. Both samples cover ten December days. Use the predictions for exploration only.

### Earlier Phase 3 comparison

The [weather model](research/WEATHER.md) trained on 46,374 hours across 28 cities. On 5,583 later hours in 12 new locations, without local monitor history, MAE fell from 23.45 to 21.89 µg/m³. Above 60 µg/m³ it fell from 45.86 to 41.17 and above 100 from 80.23 to 68.83. Only 162 of 602 hours above 100 were detected, with 75 false alarms. Results varied by location. Do not rely on this estimator for alerts.

### Earlier Phase 2 comparison

The [Phase 2 regional model](research/PHASE2.md) trained on 46,889 hourly reports across 28 cities. On 5,759 later hours across 12 additional cities, mean absolute error fell in nine cities. Peak estimates still tend to be low. The small overall change is uncertain across cities.

| Hourly estimation method | MAE | RMSE | MAE above 60 µg/m³ |
| --- | ---: | ---: | ---: |
| Previous regional model | 17.87 | 29.43 | 34.50 |
| Phase 2 regional model | 17.77 | 29.41 | 34.13 |
| Phase 2 with station history where available | 14.61 | 26.68 | 27.70 |

All errors are in µg/m³. The station correction was already available in the prior version. The [earlier station study](research/PEAKS.md) and [original regional study](research/HOURLY.md) use different test samples. The [Phase 2 results](research/release.json) include errors by city, peak bias, fold scores and uncertainty estimates.

For private uploads the browser selects ridge regularization using prior errors and estimates a range for each prediction. [Paired comparisons](research/file_results.json) on 161 station-days from six external stations showed a decrease in MAE from 7.20 to 7.04 µg/m³. Review the file accuracy panel for performance on your measurements.

The [India PM10 model](research/INDIA.md) trained on 1,670 daily pairs across 16 cities. On 522 observations from six additional cities it achieved MAE **9.11 µg/m³** versus **9.18** for a simple ratio. Error rose to **20.21** above 60 µg/m³. Local accuracy varies, so check the file comparison when observations are available. These scores do not evaluate the live regional feed.

For Pune, on 221 later observations with all four inputs, MAE was **8.08 µg/m³**, compared with 8.46 for the existing RF configuration and 20.68 for a seasonal median. The difference from RF is uncertain. Local inputs were sufficient for only **19 of 88** genuine gaps in the test period. The separate regional model had a higher error of **14.73 µg/m³** across 356 known records. For the 29 complete test cases above 60 µg/m³, MAE increased to **16.72 µg/m³**. The full model’s nominal 90% ranges covered 85.5% of test observations. See the [study](research/STUDY.md) for fold variation, prediction ranges, peer estimates, joint failures and limits on generalization.

## Run locally

For the public site, use Node 24 and npm from the project root.

```sh
npm ci --prefix frontend
node --test frontend/test/*.test.js
npm run dev --prefix frontend
```

Open [localhost:5173](http://localhost:5173). GitHub Actions sets `PUBLIC_BUILD=true` for the public build. The static site loads the [hourly trees](frontend/public/hourly.json) and [station models](frontend/public/study.json). The browser performs inference without an idle backend. The two data providers can be unavailable independently.

For the full Python API and experimental model lab, run `docker compose up -d --build`. Open the [estimator](http://localhost:8501/), [training lab](http://localhost:8501/lab.html) or [API docs](http://localhost:8501/docs). The heavy training dependencies are confined to the local environment. Stop it with `docker compose down`.

- `GET /health` and `GET /api/health` check the bundle and identify the study data hash.
- `POST /predict` accepts the [hourly inputs](research/HOURLY.md#reproduce) or the Pune example below. For the India daily model use `{"source":"india","site":"Surat","date":"2026-10-31","inputs":{"pm10":82}}`. The browser and FastAPI evaluate the same decision trees. The return fields include estimate, lower, upper, unit, model and inputs outside the training range.
- The local lab retains `/api/config`, `/api/locations`, `/api/datasets/live`, `/api/datasets/csv`, `/api/datasets/{key}/csv`, `/api/jobs` and `/api/jobs/{key}`. It trains on complete labeled data including user-supplied CSVs. Use dates for chronological splits. Undated data assumes independent rows. Location training targets are modeled Open-Meteo values and are excluded from the public study. Training data and results are temporary. Local development CORS allows loopback Vite origins only.
- GitHub Pages hosts static resources. The REST endpoints run in the local Docker service. No credentials are embedded in the public site.

```json
{"site":"3409438","date":"2026-11-17","inputs":{"pm10":103.764,"o3":10.022,"relativehumidity":51.021,"temperature":34.791}}
```

## Reproduce the study

After the Pune setup below, follow the [daily India steps](research/INDIA.md#reproduce) then the [hourly steps](research/HOURLY.md#reproduce) and [station history study](research/PEAKS.md#reproduce).

Use a clean Python 3.11 environment from the repository root. The training and browser-test dependencies are separate from the larger Docker environment. Downloading reads approximately 3,000 compressed station files once and caches them in `.chat-context/study`. Only the published model, example records and summary statistics are included in git.

```sh
python -m pip install -r tests/requirements.txt
python research/download.py
python research/prepare.py
python research/train.py
python -m pytest -q tests/test_estimator.py
python tests/parity.py
```

Compare the printed daily CSV SHA-256 with `sha256` in [the original results](research/results.json) before retraining. Upstream corrections can change scores. Retraining writes both the metrics and browser artifact. Run the parity test after installing frontend dependencies. To include HTTP, run `python tests/parity.py http://127.0.0.1:8501` against a matching Docker build. Run `python tests/smoke_api.py --all` to exercise all 15 lab models. Add `--small` to repeat on a 23-row dataset with small training folds.

For browser tests, install Chromium with `python -m playwright install chromium --only-shell`. Run these checks against the public site or substitute your local URL.

```bash
python tests/layout.py https://tanmoy-kalita.github.io/PM2.5-Estimator/
python tests/india_browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/ 1360 390
python tests/browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/ 1360 390
```

The layout check covers eight screen widths from 320 to 1920 pixels. Give it a second argument such as `.chat-context/layout` to save screenshots. The other tests exercise real feeds, simulated failures, manual edits and CSV processing.

## Sources and credit

Station measurements from CPCB, MPCB and IITM via [OpenAQ on AWS](https://registry.opendata.aws/openaq/), accessed 31 December 2026 UTC. Regional inputs from the Copernicus Atmosphere Monitoring Service via [Open-Meteo](https://open-meteo.com/), used hourly or aggregated to daily means. [Open-Meteo terms](https://open-meteo.com/en/terms) and provider-specific source rights apply. This non-commercial portfolio demonstration is unaffiliated with the data providers.
