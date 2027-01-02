# AirRecover · PM2.5 Estimator for India

[**Live demo**](https://tanmoy-kalita.github.io/PM2.5-Estimator/) · [**Research**](#research) · [**Run locally**](#run-locally)

AirRecover estimates hourly PM2.5 levels across India, including places without a nearby air quality monitor. The models run in your browser. You can inspect individual decision trees, compare predictions with station reports or fill gaps in a daily CSV without sending your file to a server.

**Tech stack** · `Python` `CatBoost` `scikit-learn` `React` `Vite` `FastAPI` `Docker` `GitHub Actions`

## Winter model results

The winter CatBoost model reduced mean absolute error (MAE) by **11.4%** across 30 cities excluded from training. It raised fewer false alarms but missed 65 more extreme hours than the earlier model.

Training covered **83,700 hourly observations in 90 cities**. The first test compared both models on the same 3,945 later observations.

| First test | Earlier model | Winter model |
| --- | ---: | ---: |
| Mean absolute error | 30.84 µg/m³ | **27.32 µg/m³** |
| Extreme hours detected | 260 of 600 (43.3%) | 195 of 600 (32.5%) |
| False alarms | 638 | 410 |

In a [second test across 30 other cities](research/EXTREMES.md#unseen-locations), MAE fell from 24.18 to 23.39 µg/m³. Both tests cover 19–28 December 2026. Performance in other seasons may differ.

> **Why show both models?** The study counts an hour as extreme when measured PM2.5 exceeds 100 µg/m³. AirRecover flags when the models disagree about crossing that threshold. Both can miss local spikes, so use the estimates for exploration only.

## Try the estimator

1. Open the [live demo](https://tanmoy-kalita.github.io/PM2.5-Estimator/), keep **Guwahati** or enter another Indian city, then select **Fetch Live Data**.
2. Select **Predict PM2.5**. Expand **How this prediction was calculated** to follow a decision tree and see how it changed the estimate.
3. Compare earlier estimates with a nearby monitor’s readings for the same hour, when available. Station reports arrive with a delay.

[![AirRecover in Guwahati showing a regional estimate, a station estimate and an hourly comparison with reported PM2.5](docs/india.png)](https://tanmoy-kalita.github.io/PM2.5-Estimator/)

In this [Guwahati example](research/PEAKS.md#the-guwahati-discrepancy), the station model estimated **112.9 µg/m³** at 22:00 on 28 December. The monitor reported **124.4 µg/m³**. AirRecover flags a nearly constant ratio between PM2.5 and PM10 that day. This case was excluded from the independent test.

<details>
<summary><strong>Fill missing daily readings with a CSV</strong></summary>

Open **Upload CSV**, choose **India · daily PM₁₀** and load a file like this one. Use one row per station and completed day. The model needs only the date and measured PM10 in µg/m³. Include known PM2.5 values to check its errors.

```csv
station,date,pm10,pm25
Surat,2026-10-31,82,
Katraj Dairy,2026-11-17,103.764,48.685
```

Select **Estimate rows**, then **Export results**. The export keeps your measurements and adds estimates, ranges and row status. Files stay in the browser. Limits are 10 MiB, 10,000 rows and 100 columns.

- **Learn from my station history** fits a separate ridge model per site using at least 60 earlier complete days with measured PM2.5 and one or more predictors.
- **Pune · four studied stations** supports PM10 or a combination of ozone, relative humidity (%) and temperature (°C). For a built-in example, go to **How it works → Try a daily example from Pune**.

</details>

## Architecture

```mermaid
flowchart TD
    A["Air and weather<br/>archives"] --> C["Train and validate<br/>CatBoost in Python"]
    B["OpenAQ station<br/>measurements"] --> C
    C --> D["Model trees<br/>in JSON"]
    D --> F["Run in the browser"]
    E["Live air and<br/>weather data"] --> F
    F --> G(["Hourly PM2.5 and range"])
    classDef input fill:#e6f5f3,stroke:#39857b,color:#11483f
    classDef step fill:#f1f5fa,stroke:#6b829a,color:#18324b
    classDef result fill:#006b5c,stroke:#006b5c,color:#ffffff
    class A,B,E input
    class C,D,F step
    class G result
```

- **Training and validation** · The [winter study](research/EXTREMES.md#protecting-the-evaluation) tested five successive time windows in regions excluded from training. Each training set used only reports already published and excluded sites within roughly 30 km of validation locations.
- **Browser inference** · The [hourly estimator](frontend/src/hourly.js) combines seven CAMS air inputs with GFS weather, time, terrain and 24-hour trends. It excludes the provider’s PM2.5 value. With all 32 features available, it uses 144 CatBoost trees from October through January and 96 in other months.
- **Station estimates** · With enough earlier reports, a [separate model](frontend/src/station.js) adjusts the station’s historical profile. The regional model uses no local readings. Its roughly 45 km air quality grid can miss street-level differences.

## Run locally

Use Node.js 24 and npm. The repository includes the trained models.

```sh
git clone https://github.com/Tanmoy-Kalita/PM2.5-Estimator.git
cd PM2.5-Estimator
npm ci --prefix frontend
node --test frontend/test/*.test.js
npm run dev --prefix frontend
```

Open [localhost:5173](http://localhost:5173). Live data requires internet access. Choose **Manual entry** to try your own inputs. [GitHub Actions](.github/workflows/pages.yml) builds the static site for GitHub Pages.

<details>
<summary><strong>Run the FastAPI service and training lab with Docker</strong></summary>

From the repository root, run `docker compose up -d --build`. Open the [estimator](http://localhost:8501/), [training lab](http://localhost:8501/lab.html) or [interactive API docs](http://localhost:8501/docs). Check [service health](http://localhost:8501/health) and stop the service with `docker compose down`.

The [hourly API](src/estimate.py#L53-L106) uses the [seven-input regional model](research/HOURLY.md#reproduce). The browser uses that model for manual scenarios or when weather or trend data are incomplete. Seasonal models and station comparisons run in the browser. GitHub Pages serves the static app only.

Try the first row of the sample CSV in the API docs under `POST /predict`.

```json
{"source":"india","site":"Surat","date":"2026-10-31","inputs":{"pm10":82}}
```

The bundled model returns approximately **34.97 µg/m³**, with an estimated range of **13.39–56.55 µg/m³**.

</details>

## Research

| Question | Findings and evidence |
| --- | --- |
| How does the winter model compare? | [Winter evaluation](research/EXTREMES.md) · [First test](research/extreme_results.json) · [Second test](research/extreme_confirmation.json) |
| Can we detect more extreme hours? | [Phase 5](research/PHASE5.md) reduced false alarms but missed more peaks. The deployed models stayed unchanged. |
| Do satellite observations improve predictions? | [Phase 6](research/PHASE6.md) found no average improvement over the control. The app displays satellite observations separately. |
| What helps capture local peaks? | [Station history and data quality](research/PEAKS.md) · [Weather features](research/WEATHER.md) |
| How well can we fill daily gaps? | [India](research/INDIA.md) · [Pune](research/STUDY.md) · [Private training](research/file_results.json) |

## Reproduce the study

Use a **separate checkout** for retraining. Historical scripts overwrite model files. To run the current app with the published models, follow [Run locally](#run-locally).

<details>
<summary><strong>Set up the data, reproduce earlier studies and rebuild the winter model</strong></summary>

Start in the repository root with a clean Python 3.11 environment and the frontend dependencies installed. The Pune download caches about 3,000 compressed files in `.chat-context/study`.

```sh
python -m pip install -r tests/requirements.txt
python research/download.py
python research/prepare.py
```

Compare the printed SHA-256 with `sha256` in [the published Pune results](research/results.json) before retraining. Upstream corrections can change results.

```sh
python research/train.py
python -m pytest -q tests/test_estimator.py
python tests/parity.py
```

Follow the linked instructions in order, keeping the same data cache.

1. **Earlier studies** — [Daily India](research/INDIA.md#reproduce) → [Original hourly model](research/HOURLY.md#reproduce) → [Station history](research/PEAKS.md#reproduce) → [Phase 2](research/PHASE2.md#reproduction).
2. **Deployed seasonal models** — [Weather model](research/WEATHER.md#reproduction) → [Winter model](research/EXTREMES.md#reproduce).
3. **Optional experiments** — [Extreme-hour detection](research/PHASE5.md#reproduction) → [Satellite observations](research/PHASE6.md#reproduction).

</details>

<details>
<summary><strong>Check browser behavior and compare Python, JavaScript and API predictions</strong></summary>

With the Python dependencies above, run the browser checks against the public site or substitute a local URL.

```sh
python -m playwright install chromium --only-shell
python tests/layout.py https://tanmoy-kalita.github.io/PM2.5-Estimator/
python tests/india_browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/ 1360 390
python tests/browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/ 1360 390
```

After generating the Pune dataset, use `python tests/parity.py http://127.0.0.1:8501` with a matching Docker build to compare daily predictions. Run `python tests/smoke_api.py --all` to exercise the training lab. See [the original hourly release checks](research/HOURLY.md#release-checks) for earlier test results.

</details>

## Data sources

[OpenAQ](https://registry.opendata.aws/openaq/) provides station reports from CPCB, MPCB and IITM, accessed 31 December 2026 UTC. Open-Meteo supplies [CAMS Global air data](https://open-meteo.com/en/docs/air-quality-api) and [NOAA GFS weather](https://open-meteo.com/en/docs/gfs-api). The [2021–22 chart](research/PHASE5.md#historical-chart-and-sources) uses [Kawano et al.’s historical PM2.5 estimates](https://doi.org/10.5281/zenodo.13694585).

AirRecover is an independent, non-commercial portfolio project. [Open-Meteo terms](https://open-meteo.com/en/terms) and provider-specific rights apply. PM2.5 estimates are single-pollutant concentrations. Official AQI requires additional information. Do not rely on this estimator for pollution alerts.
