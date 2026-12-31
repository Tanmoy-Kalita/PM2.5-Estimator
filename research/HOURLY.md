# India hourly PM2.5 estimates

[Try AirRecover](https://tanmoy-kalita.github.io/PM2.5-Estimator/) · [Fold and city metrics](hourly_results.json) · [Browser predictor](../frontend/src/hourly.js) · [Exported trees](../frontend/public/hourly.json)

## What the live number represents

Choose **Live data → Anywhere in India**, search for a place or enter latitude and longitude. AirRecover estimates the current Indian clock hour. The browser requests PM10, nitrogen dioxide, sulphur dioxide, carbon monoxide, ozone, aerosol optical depth and dust from [CAMS Global via Open-Meteo](https://open-meteo.com/en/docs/air-quality-api). Dust and the five other concentrations use µg/m³. Aerosol optical depth is dimensionless.

AirRecover adds cyclic hour and month and evaluates 96 shallow gradient boosting trees locally. The India-wide request omits PM2.5 entirely. Offline experiments retrieve the provider's PM2.5 solely to compare errors. The app never substitutes it for a failed estimate. Regional inputs have approximately 45 km grid spacing and a native three-hour cadence. Hourly fields can be interpolated. Nearby searches can share inputs and predictions. PM10 includes fine particles. The atmospheric fields share underlying physics, so we cannot assume independence from all processes inside the provider's model.

## What the comparison measures

The current hour has no verified monitor reading in this feed. The app looks for stations within 35 km in the [monitor directory](../frontend/public/monitors.json), tries the nearest three automatically and lets users select another. It considers the latest 14 completed days in the [OpenAQ archive](https://docs.openaq.org/aws/about), which typically arrives several days late. A location without a matching station can still receive an estimate.

For a matching day, the browser takes station coordinates from the archive and reruns the same model for each overlapping hour, using CAMS inputs at those coordinates. It compares only equal timestamps. This is a retrospective reconstruction. It cannot establish what an earlier real-time model run would have returned before upstream revisions.

The chart shows measured and predicted values with breaks for missing hours. Select **Absolute error** to inspect the magnitude of each miss. Switch to **Your location** for yesterday's 24 model estimates if all inputs are complete. The CSV chart provides the same inspection controls, a station selector for multi-site data, and measured values after the user chooses to check accuracy.

The inventory script starts with the [India location index](https://github.com/damanjz/india-air-quality-bi/blob/main/reference/openaq_locations_india_bbox.csv), filters candidate agency names, excludes the previously flagged station 11613 and checks recent files directly on OpenAQ. The 31 December 2026 snapshot retained 514 of 684 candidates. Inventory entries indicate recent reports, never guaranteed availability or certified accuracy. The directory is a snapshot. Availability, names and coordinates may change.

## Training and evaluation

The [data builder](live_data.py) uses the same archived dates and one site per city as the [daily India experiment](INDIA.md). For PM2.5, it requires the expected site, units, coordinates, IST offset and quarter-hour timestamps, with values in 0–1,000 and at least three distinct readings for a station-day. Duplicate timestamps count once. [OpenAQ timestamps mark the exclusive end of a period](https://docs.openaq.org/using-the-api/dates-datetimes). A 13:00 hour uses readings ending at 13:15, 13:30, 13:45 and 14:00. At least three are required. Midnight belongs to the previous day and is omitted when using one file, leaving up to three readings for the last hour. The unit, time and date checks are repeated for the live comparison.

The target is an hourly mean from a monitor. Model features use the corresponding grid hour. Station identifiers, measured PM10, PM2.5 observations, provider PM2.5, AQI and future measurements are excluded. The model is an estimate for the present hour. There is no forecast horizon.

- **Development** used 36,434 station-hours from 16 cities between March 2025 and August 2026. We sampled every fourth day. Five expanding folds with 75-day validation windows exclude validation cities from that fold's training rows. All training dates precede validation. Ridge scaling is fitted within each fold. The boosting model uses Huber loss, depth three and minimum leaf size 60.
- **Selection** chose the lower mean validation MAE between ridge and boosting. MAE measures typical error in sensor units. RMSE emphasizes large misses. The training MAE of the chosen model was 17.42 µg/m³. The direct provider value and training median are benchmarks.
- **Testing** used 14,069 later station-hours in 11 different cities, 1 September through 20 December 2026. Five cities were sampled every fourth day and six on every available day. Test averages weight observations equally, so the more frequently sampled cities have greater influence. Hourly observations are correlated.

| Method | Five-fold MAE ± SD | Five-fold RMSE ± SD | Test MAE | Test RMSE |
| --- | ---: | ---: | ---: | ---: |
| Training median | 26.39 ± 19.11 | 37.82 ± 25.94 | 20.36 | 34.30 |
| Direct CAMS PM2.5 | 22.87 ± 9.52 | 32.66 ± 13.67 | 18.51 | 31.40 |
| Ridge | 22.61 ± 10.45 | 32.45 ± 15.51 | 22.61 | 33.08 |
| AirRecover boosting | 21.83 ± 11.92 | 32.71 ± 19.36 | 16.72 | 27.85 |

All errors are in µg/m³. AirRecover had lower test MAE in eight of eleven cities. CAMS performed better in Chandigarh, Dehradun and Visakhapatnam. The pooled difference is descriptive. It does not establish universal superiority or street-level accuracy.

The estimated range uses the 90% finite-sample order statistic of validation absolute errors normalized by the prediction plus 15. It covered 96.9% of later observations. The range can be wide. On 2,684 hours above 60 µg/m³, MAE reached 28.95 and average signed error was −21.18. Individual measurements can also be suspect, including readings at the upper bound in Chennai. Robust loss reduces the influence of extremes but cannot certify observations. This model should not guide personal safety or regulatory action.

## Reproduce

Complete the [India data setup](INDIA.md#reproduce) first. The data files are cached locally. Source corrections can change the hash stored in [hourly_results.json](hourly_results.json).

```sh
python research/live_data.py
python research/live_train.py
python research/live_stations.py
python tests/live_parity.py
python -m pytest -q
node --test frontend/test/*.test.js
python tests/india_browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/
```

To check the local Docker API, use `python tests/live_parity.py http://127.0.0.1:8501`. The script compares every held-out browser prediction to Python and tests every fiftieth row over HTTP. A local `POST /predict` example follows. Use the hour start in IST and the seven CAMS predictors.

```json
{"site":"Example","date":"2026-12-20T13:00","source":"hourly","inputs":{"pm10":120,"nitrogen_dioxide":18,"sulphur_dioxide":12,"carbon_monoxide":400,"ozone":43,"aerosol_optical_depth":0.58,"dust":15}}
```
