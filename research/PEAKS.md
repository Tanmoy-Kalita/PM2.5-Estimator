# When does local station history improve PM2.5 estimates?

[Live estimator](https://tanmoy-kalita.github.io/PM2.5-Estimator/) · [Frozen model](../frontend/public/station.json) · [Metrics by fold and city](peak_results.json) · [Data quality checks](peak_quality.json) · [Regional model](HOURLY.md)

## The Guwahati discrepancy

At Pan Bazaar on 28 December 2026 from 22:00 to 23:00 IST, the [station file](https://openaq-data-archive.s3.amazonaws.com/records/csv.gz/locationid=42240/year=2026/month=12/location-42240-20261228.csv.gz) reported four PM2.5 values of 110.66, 110.66, 110.66 and 165.54 µg/m³, using [interval-end timestamps](https://docs.openaq.org/using-the-api/dates-datetimes). The mean was 124.38.

The original regional model estimated 53.20. [CAMS Global](https://open-meteo.com/en/docs/air-quality-api) represents a roughly 45 km grid with a three-hour native cadence. The grid supplied PM10 of 66.8 while the monitor averaged 222.1. Grid CO was 875 against 1,192.5 at the monitor. The regional model had no local observations to reveal this mismatch. The data cannot identify a specific pollution source. The grid provider's own PM2.5 was 65.7, used here only for diagnosis.

The station model used two older reports from 12 and 20 December. The 16 December report had just seven usable hours and 24 December was unavailable. The historical profile was 111.30 and the fitted correction added 1.55. The result was **112.85 µg/m³**. The daily MAE across 19 matched hours fell from 47.19 to 33.17. This is a retrospective example that motivated the work. It was excluded from the independent test.

**Source caution.** All 83 positive paired readings that day had PM2.5 within 0.01 µg/m³ of 56% of PM10. The pattern also appeared on the two history dates. The channels could be linked. Their origin cannot be established from the archive. The app flags such patterns and calls the target a station report. It never uses the monitor's PM10 as a live predictor.

## What changed

- **Regional prediction.** The original [seven-input regional model](HOURLY.md) continues to work at any supported point. The browser never requests CAMS PM2.5 on the India-wide route.
- **Station estimate.** A separate 96-tree Huber gradient boosting model estimates the difference between the reported concentration and a local historical profile. The station result applies at the selected monitor, including when it is several kilometres from the search point. The app shows the station name, distance, range, history dates and a matched historical comparison.
- **Availability.** For an hour starting at time T, the [browser](../frontend/src/station.js) and [training pipeline](peak_train.py) consider days 4, 8, 12 and 16 days earlier, matching the sampling interval in the original study. [OpenAQ](https://docs.openaq.org/aws/about) typically publishes 72 hours after a local day ends and can revise files. Each candidate needs an archive LastModified timestamp at or before T and at least 12 distinct usable hours. Two qualifying days are required. A missing history leaves the regional result available. For the archived comparison, the regional model fills hours without enough history.
- **Features.** Each qualifying day contributes its PM2.5 median and its median within two clock hours of the requested hour, wrapping across midnight within the older day. With fewer than two nearby slots the full older day is used. The medians across days define the typical level and the local profile. Two ratios compare current grid PM10 and CO with their historical profiles, with stabilizing offsets of 15 and 100 µg/m³ respectively. The other predictors are the same seven CAMS fields plus sine and cosine of local hour and month. The model uses no station ID, current station readings or AQI. No learned scaling or imputation is required.
- **Time ordering.** The same past reports may provide history for a later prediction once they are published. This simulates a reporting station with a gap. It does not simulate a location with no prior data. The archive release check is repeated for each prediction hour, including during backtesting. Historical grid fields can be revised. An exact replay of all original forecast vintages would require logging inputs prospectively.

## Development and model choice

The original 16 development cities supplied the data. Five expanding windows each withheld validation cities entirely from fitting. Every training label had to have been published before its validation window. The new fold baseline was refit with this release check, so it differs from the original regional study. All comparisons within this table share the same validation rows. Values are mean ± sample standard deviation across folds in µg/m³.

| Method | All MAE | All RMSE | MAE above 60 |
| --- | ---: | ---: | ---: |
| Regional boosting | 22.37 ± 12.72 | 33.20 ± 19.92 | 51.61 ± 21.16 |
| Historical profile | 16.58 ± 6.56 | 25.69 ± 12.24 | 45.30 ± 14.94 |
| Direct local boosting | 16.59 ± 7.63 | 26.84 ± 12.24 | 46.52 ± 17.11 |
| Direct local boosting, 1.75× weight above 60 | 16.81 ± 7.25 | 26.77 ± 14.81 | 45.74 ± 17.75 |
| Equal blend of profile and direct local boosting | 15.56 ± 6.32 | 24.96 ± 12.75 | 44.23 ± 14.85 |
| **Historical profile plus learned correction** | **15.74 ± 6.52** | **24.90 ± 12.86** | **43.75 ± 14.82** |

The profile beat both initial local models, so we tested an equal blend and a learned correction using only development folds. We retained the original selection rule of 65% overall MAE plus 35% MAE above 60, with no increase allowed in fold-average MAE at or below 60 versus the regional baseline. The correction won this criterion. The blend had a slightly lower overall MAE. Development results reflect model selection.

The final fit used 32,770 eligible training hours released before September 2026. Its training MAE was 13.87. Variation across folds and the gap to test error preclude any guarantee of zero overfitting. We froze the model before scoring the new cities. Its pre-evaluation SHA-256 is recorded in [the results](peak_results.json). The interval uses the 90% finite-sample quantile of absolute errors divided by prediction plus 15 in eligible validation rows. It covered 93.4% of eligible test hours. Intervals can be wide and have no guarantee for a given hour.

## Independent test

The [16 additional cities](peak_data.py) were excluded from development and the original regional test. We sampled every fourth day from 10 September through 27 December 2026, using the preceding 16 days only for history at the start. The comparison uses identical rows for all methods. Of 7,876 hours, 7,588 supported local estimates and 288 used the regional fallback. MAE captures typical absolute error and RMSE emphasizes large misses. The 60 and 100 µg/m³ thresholds describe observed subsets for this experiment. They are not hourly health or AQI categories.

| Reported concentration | Hours | Regional MAE | History alone MAE | Updated MAE | Regional RMSE | Updated RMSE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 7,876 | 21.56 | 18.33 | 18.04 | 40.57 | 35.20 |
| Up to 60 | 5,713 | 12.79 | 11.92 | 11.88 | 18.13 | 16.32 |
| Above 60 | 2,163 | 44.71 | 35.24 | 34.33 | 71.59 | 61.72 |
| Above 100 | 599 | 85.17 | 71.66 | 70.22 | 119.87 | 109.73 |

MAE fell in 13 of 16 cities. It rose in Aurangabad, Gaya and Vijayawada. For the 599 hours above 100, predictions remained low by 63.10 µg/m³ on average. Individual hours can deteriorate substantially. This model is unsuitable for regulatory decisions or safety alerts.

**Uncertainty in the gains.** We resampled whole cities 10,000 times, retaining all paired hours within each selected city. A second check resampled circular blocks of three consecutive sampled dates across all cities. The 95% percentile intervals for the MAE reduction were 1.83–5.17 by city and 2.06–5.20 by date overall, and 5.56–14.06 by city and 6.92–13.38 by date above 60. The ordinary-hour city interval included zero. The gain over the historical profile alone was small and the date intervals included zero. The evidence supports adding station history. It does not establish that boosting consistently beats a simple historical profile or that the gain will apply to all of India.

**Data-quality sensitivity.** A post-hoc diagnostic requires at least 12 positive, time-matched PM2.5 and PM10 pairs and flags days where at least 95% of ratios lie within 0.001 of the median. It flagged 114 development days and 50 test days. A further 27 test days lacked enough pairs. No flags were used to fit or change the model. Removing the five test cities with any flagged test day left 5,271 hours and a 2.98 µg/m³ overall improvement. On the remaining 1,171 hours above 60 the gain was 9.34 µg/m³. This check cannot certify the underlying instruments. See [quality results](peak_quality.json).

## Reproduce

Complete the [regional setup](HOURLY.md#reproduce) first. Files are cached under the ignored study directory. Corrections to historical data or release metadata may change counts and results.

```sh
python research/peak_data.py
python research/peak_train.py
python research/peak_audit.py --publish
python research/peak_quality.py
python -m pytest -q
node --test frontend/test/*.test.js
python tests/peak_parity.py
python tests/india_browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/ 1360 390
```

The station estimate runs in the browser. The local FastAPI hourly endpoint continues to accept regional inputs only. The parity test reconstructs all new test predictions in JavaScript from the raw histories, including publication timestamps, missing histories and the separate Pan Bazaar example.
