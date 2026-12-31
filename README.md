# AirRecover · PM2.5 Estimator

[Open the live estimator](https://tanmoy-kalita.github.io/PM2.5-Estimator/) · [India results](research/INDIA.md) · [Pune study](research/STUDY.md) · [Inspect all results](research/results.json) · [Release checks](research/VALIDATION.md)

AirRecover lets you check regional PM2.5 across India and reconstruct missing daily station readings. Try **Live data → Anywhere in India** with a city or coordinates. For your own measurements, open **Upload CSV**. Your file stays on your device.

[![AirRecover displaying regional and archived station data in Guwahati](docs/india.png)](https://tanmoy-kalita.github.io/PM2.5-Estimator/)

## Three ways to estimate

- **Manual** — Choose Katraj Dairy, Pune University, Wakad or Mhada Colony. Enter the day and the other sensors’ daily averages. Clear an input to see what remains possible. The sensitivity chart changes one predictor at a time.
- **Upload CSV** — Use measured PM10 at an Indian station, select one of four studied Pune stations, or learn from your own station history. PM2.5 is optional for the two pretrained methods. Private training needs 60 earlier complete labeled days per site, with separate predictions and error checks for each site. The export keeps the observations and adds estimates, ranges, model names, status and reasons. Files stay in the browser. No API key or sign-in is required.
- **Live data** — Look up current regional conditions and yesterday's hourly profile for a city, town or coordinates in India. A nearby archived measurement is available at selected locations. For the four Pune models, fetch the last completed local day from [CAMS via Open-Meteo](https://open-meteo.com/en/docs/air-quality-api) or request the latest qualifying station day from [OpenAQ](https://docs.openaq.org/aws/about). Look for the measurement date. OpenAQ archives daily files after roughly 72 hours. The app checks the last 14 days. A regional estimate uses modeled inputs. It is a separate route from the station observations.

Station gap filling reconstructs a finished day. The current regional value comes directly from CAMS Global at roughly 45 km resolution. It does not forecast tomorrow or replace a calibrated monitor. [CPCB concentration bands](https://airquality.cpcb.gov.in/ccr_docs/About_AQI.pdf) provide context for one pollutant. Official AQI requires other information.

## Example input

```csv
station,date,pm10,o3,relativehumidity,temperature,pm25
Katraj Dairy,2026-11-17,103.764,10.022,51.021,34.791,48.685
Wakad,2026-09-21,40.401,28.24,67.869,28.864,
```

Use one row per station and completed day in India. Concentrations are in µg/m³, humidity in percent and temperature in °C. The India model requires date and PM10. Pune also supports ozone, humidity and temperature together. For private training, map at least one measured input and historical PM2.5. Blank cells mean missing. Include a station column for multiple sites. File limits are 10 MiB, 10,000 rows and 100 columns. Do not substitute AQI values for concentrations.

## What the evidence supports

The [India PM10 model](research/INDIA.md) trained on 1,670 daily pairs across 16 cities. On 522 observations from six additional cities it achieved MAE **9.11 µg/m³** versus **9.18** for a simple ratio. Error rose to **20.21** above 60 µg/m³. Local accuracy varies, so check the file comparison when observations are available. These scores do not evaluate the live regional feed.

For Pune, on 221 later observations with all four inputs, MAE was **8.08 µg/m³**, compared with 8.46 for the existing RF configuration and 20.68 for a seasonal median. The difference from RF is uncertain. Local inputs were sufficient for only **19 of 88** genuine gaps in the test period. The separate regional model had a higher error of **14.73 µg/m³** across 356 known records. For the 29 complete test cases above 60 µg/m³, MAE increased to **16.72 µg/m³**. The full model’s nominal 90% ranges covered 85.5% of test observations. See the [study](research/STUDY.md) for fold variation, prediction ranges, peer estimates, joint failures and limits on generalization.

## Run locally

For the public site, use Node 24 and npm from the project root.

```sh
npm ci --prefix frontend
node --test frontend/test/*.test.js
npm run dev --prefix frontend
```

Open [localhost:5173](http://localhost:5173). GitHub Actions sets `PUBLIC_BUILD=true` for the public build. The static site loads the versioned [model bundle](frontend/public/study.json). The browser performs inference without an idle backend. The two data providers can be unavailable independently.

For the full Python API and experimental model lab, run `docker compose up -d --build`. Open the [estimator](http://localhost:8501/), [training lab](http://localhost:8501/lab.html) or [API docs](http://localhost:8501/docs). The heavy training dependencies are confined to the local environment. Stop it with `docker compose down`.

- `GET /health` and `GET /api/health` check the bundle and identify the study data hash.
- `POST /predict` accepts the Pune example below. For the India daily model use `{"source":"india","site":"Surat","date":"2026-10-31","inputs":{"pm10":82}}`. The browser and FastAPI evaluate the same decision trees. The return fields include estimate, lower, upper, unit, model and inputs outside the training range.
- The local lab retains `/api/config`, `/api/locations`, `/api/datasets/live`, `/api/datasets/csv`, `/api/datasets/{key}/csv`, `/api/jobs` and `/api/jobs/{key}`. It trains on complete labeled data including user-supplied CSVs. Use dates for chronological splits. Undated data assumes independent rows. Location training targets are modeled Open-Meteo values and are excluded from the public study. Training data and results are temporary. Local development CORS allows loopback Vite origins only.
- GitHub Pages hosts static resources. The REST endpoints run in the local Docker service. No credentials are embedded in the public site.

```json
{"site":"3409438","date":"2026-11-17","inputs":{"pm10":103.764,"o3":10.022,"relativehumidity":51.021,"temperature":34.791}}
```

## Reproduce the study

For the India extension follow the [additional research steps](research/INDIA.md#reproduce) after the Pune setup below.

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

For browser tests, install Chromium with `python -m playwright install chromium --only-shell`, then run `python tests/browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/`. This checks real upstream requests and separate, simulated failures.

## Sources and credit

Station measurements from CPCB, MPCB and IITM via [OpenAQ on AWS](https://registry.opendata.aws/openaq/), accessed 31 December 2026 UTC. Regional inputs from the Copernicus Atmosphere Monitoring Service via [Open-Meteo](https://open-meteo.com/), aggregated to daily means. [Open-Meteo terms](https://open-meteo.com/en/terms) and provider-specific source rights apply. This non-commercial portfolio demonstration is unaffiliated with the data providers.
