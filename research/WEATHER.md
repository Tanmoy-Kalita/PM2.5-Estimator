# Can weather help estimate pollution peaks without a nearby station?

We compared the previous regional model with a browser-based CatBoost model on the same 5,583 hours at 12 new locations. Neither model received local monitor readings. The new model reduced mean absolute error by 10.2% on hours above 60 µg/m³ and 14.2% above 100. It still missed 440 of the 602 hours above 100. The strongest evidence of improvement is for the highest concentrations.

## What the browser knows

- [CAMS Global via Open-Meteo](https://open-meteo.com/en/docs/air-quality-api) supplies PM10, nitrogen dioxide, sulphur dioxide, carbon monoxide, ozone, aerosol optical depth and dust. The browser excludes PM2.5 from the request. It calculates trailing means and changes through the estimate hour, including 6 and 24 hour windows.
- [NOAA GFS via Open-Meteo](https://open-meteo.com/en/docs/gfs-api) supplies boundary layer height, 10 m wind speed and direction, 2 m humidity and temperature, precipitation, surface pressure and 80 m temperature. Wind components avoid a discontinuity at north. Warmer air at 80 m than at 2 m suggests a shallow inversion. This difference cannot resolve the vertical temperature profile. Other derived inputs include ventilation and six-hour rainfall.
- Coordinates, elevation and cyclical time inputs complete the [32 features](weather_features.py). A grid represents an area. Traffic, fires and street-level conditions can differ within that area. No dedicated fire or satellite retrieval is used.
- [OpenAQ](https://docs.openaq.org/aws/about) observations are training labels and delayed comparisons. An optional [station correction](PEAKS.md) is separate from this experiment. If required weather or trends are missing, the browser scores the previous regional model using current air inputs. Manual hourly input and the local FastAPI hourly endpoint retain that seven-input contract. Daily CSV models are separate.

## Model selection

Each of five successive 75-day validation windows held out a rotating group of development cities. Training uses other cities with earlier observation dates and release timestamps before the split. The pipeline uses fixed transforms and complete weather rows without a global imputer or scaler. The baseline is refit inside each split and covers missing context in validation. [Fold results](weather_cv.json) give the exact dates, features and sample sizes.

Mean ± fold standard deviation in µg/m³. MAE measures typical absolute error and RMSE gives extra weight to large misses. The last two columns condition on measured concentrations. Percentage error is unstable near zero. The target is continuous, so threshold counts below are supplementary diagnostics.

| Candidate | MAE | RMSE | MAE >60 | MAE >100 |
|---|---:|---:|---:|---:|
| Phase 2 | 21.32 ± 11.35 | 32.13 ± 18.63 | 49.55 ± 19.91 | 82.38 ± 29.50 |
| Weather | 22.35 ± 10.87 | 32.60 ± 18.15 | 49.17 ± 21.68 | 81.13 ± 33.96 |
| Add trends | 22.75 ± 11.15 | 33.16 ± 19.04 | 49.99 ± 24.03 | 82.86 ± 36.94 |
| **Add geography** | **21.24 ± 9.77** | **31.64 ± 17.68** | **47.36 ± 24.38** | **79.54 ± 38.66** |
| Upweight peaks | 21.79 ± 9.59 | 32.41 ± 17.10 | 46.67 ± 23.16 | 76.74 ± 38.73 |
| Squared loss | 26.57 ± 12.35 | 37.85 ± 19.52 | 49.80 ± 21.45 | 80.70 ± 37.16 |
| Classifier and two regressors | 24.21 ± 10.57 | 36.76 ± 17.39 | 54.22 ± 20.33 | 81.32 ± 37.95 |

The [selection rule](weather_train.py) weights overall, >60 and >100 MAE by 45%, 40% and 15%. It allows at most 1% overall and 8% ordinary-hour degradation against Phase 2. Upweighting peaks exceeded the overall limit. Weather alone did not improve overall validation MAE. The gain belongs to the combined model.

The selected CatBoost uses 96 depth-five trees, Huber loss with delta 25, learning rate 0.085 and L2 regularization 8. Of 46,889 training hours across 28 cities, 46,374 had full context. Training MAE was 14.51, appreciably lower than forward validation MAE. Geographic and seasonal shifts remain risks. We froze the model before the release test and checked its hash at export.

## Later, unseen locations

[Release test and per-city scores](weather_results.json) cover 1 September through 18 December 2026. One monitor per location was sampled at four-day intervals. The 268 fallback hours count toward both the reported error and the browser replay. Thresholds are analytical cutoffs for hourly concentrations, independent of daily AQI categories.

| Measured PM2.5 | Hours | Previous MAE | New MAE | Previous RMSE | New RMSE |
|---|---:|---:|---:|---:|---:|
| All | 5,583 | 23.45 | 21.89 | 37.71 | 35.55 |
| ≤60 | 3,972 | 14.36 | 14.07 | 18.59 | 18.84 |
| >60 | 1,611 | 45.86 | 41.17 | 63.85 | 59.19 |
| >100 | 602 | 80.23 | 68.83 | 96.95 | 89.05 |

The release required a reduction of at least 5% in >60 MAE, with at most 1% overall and 10% ordinary-hour degradation. This sample passed all three checks. Since it informed release approval, reserve new locations and dates for subsequent model selection.

- Above 60, correct detections rose from 723 to 814 and false alarms fell from 376 to 349. Mean signed error remained −37.21 µg/m³.
- Above 100, correct detections rose from 44 to 162 and false alarms rose from 33 to 75. Mean signed error remained −67.63 µg/m³.
- Paired city bootstrap estimates of MAE reduction had 95% intervals of −0.12 to 4.09 overall, −0.71 to 10.79 above 60 and 2.32 to 21.15 above 100. Only nine cities contributed above 100. Six improved. These locations do not establish nationwide accuracy.
- The nominal 90% range uses a finite-sample rank of forward absolute errors divided by prediction plus 15. Empirical coverage was 88.73% overall and 72.07% above 60. Expect wider errors during spikes. Do not use the range as an alert threshold.
- As a sensitivity check, excluding 545 hours flagged for a nearly fixed particulate ratio left >60 MAE at 46.40 versus 41.27. The separate, previously studied 12-city sample also improved from 34.13 to 30.80 above 60.

[Historical forecasts](https://open-meteo.com/en/docs/historical-forecast-api) combine model runs. Archived weather and CAMS can differ from what a browser received at the time. This retrospective test cannot rule out upstream revisions or replace prospective logging.

## Reproduction

Complete the [Phase 2 setup](PHASE2.md#reproduction) and [station data setup](PEAKS.md#reproduce) first. Run from the repository root with the root and research directory on PYTHONPATH. Raw provider data are cached locally and may be revised.

```sh
python research/weather_holdout.py
python research/weather_data.py
python research/weather_data.py --audit
python research/weather_train.py
python research/weather_audit.py
python research/weather_publish.py
python tests/weather_parity.py
node --test frontend/test/*.test.js
python tests/india_browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/ 1360 390
```
