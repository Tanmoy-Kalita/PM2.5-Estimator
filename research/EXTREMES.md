# Winter estimates and extreme PM2.5 in India

**Decision.** Use the expanded CatBoost regressor for October through January when full weather and trend inputs exist. Show the earlier model beside it so a missed crossing stays visible. The new model reduced average error. It missed more extreme hours on the first sample. No dedicated classifier met the release criteria. Treat this as an estimator, never as a pollution warning system.

## What changed

We added 37,326 matched hours from 62 locations to the 46,374 complete hours used in [Phase 3](WEATHER.md). Training now covers 83,700 hours in 90 cities, including 8,827 hours above 100 µg/m³. The added sample covers November 2025 through January 2026 at six-day intervals and October through 14 December 2026 at four-day intervals. Previously inspected locations became development data. The old 602-hour extreme sample cannot serve as independent evidence again.

The 144 depth-five CatBoost trees use Huber loss with delta 45, learning rate 0.085 and L2 regularization 12. They use the same 32 air, weather, trend, time and geographic features as the previous 96-tree model. The additional coverage and changed loss are a combined intervention. Satellite land and population features did not improve overall validation error. We left them out of live scoring. The earlier weather model still serves February–September. The seven-input model handles manual scenarios and missing hourly weather or trends. Daily CSV estimators and local FastAPI contracts are unchanged.

## Protecting the evaluation

- [OpenAQ archives](https://docs.openaq.org/aws/about) provide the measured target. We require at least three quarter-hour observations per hour and use the station file publication timestamp in India time. A label must predate the split both by observation and by release. Neither station history nor provider PM2.5 enters the regional models. Optional station adjustment is a separate product.
- Five forward windows hold out rotating two-degree geographic blocks and exclude nearby training sites with a conservative 30 km buffer. The first window has little winter history. Fixed transformations use only inputs through the estimated hour. No learned imputer, scaler or target encoding is applied across folds. Duplicate site hours fail assembly.
- [Fold scores and city lists](extreme_cv.json) include the earlier recipe refit on the original eligible cities in each fold. A weighted score uses 50% overall MAE, 20% above 60 and 30% above 100. Candidates must remain within 4% of baseline overall MAE and 20% on ordinary hours. The selected model had training MAE 17.98 versus validation MAE 24.50. This gap warrants caution.
- We froze the export and checked its SHA-256 before the [release test](extreme_results.json). Promotion required lower overall MAE, at least 5% lower extreme MAE and at most 15% higher ordinary MAE. The separate classifier required at least 65% precision and an eight percentage point recall gain. A [second geographic sample](extreme_confirmation.json) checks the frozen predictions after release selection. Both samples use 19–28 December 2026. They share weather systems and cannot establish performance in other seasons. Future releases need fresh samples.

Mean ± sample standard deviation across the five folds, in µg/m³. MAE describes absolute error and RMSE emphasizes larger errors. Peak columns condition on measured PM2.5. Percentage errors can be unstable near zero.

| Candidate | MAE | RMSE | MAE >60 | MAE >100 |
|---|---:|---:|---:|---:|
| Previous recipe | 26.38 ± 6.94 | 40.41 ± 15.08 | 37.55 ± 7.24 | 68.94 ± 14.93 |
| **Expanded** | **24.50 ± 5.28** | **38.17 ± 14.06** | **32.79 ± 7.11** | **64.39 ± 16.12** |
| Add land and population | 26.26 ± 5.13 | 39.63 ± 13.18 | 33.58 ± 6.21 | 64.04 ± 12.75 |
| Also weight peaks | 26.22 ± 4.64 | 39.81 ± 13.15 | 32.88 ± 6.14 | 63.01 ± 13.78 |
| Land with Huber delta 25 | 25.41 ± 5.16 | 39.17 ± 13.73 | 33.63 ± 7.20 | 67.42 ± 14.22 |

## Unseen locations

Each cell compares the deployed Phase 3 model with the expanded model on identical hours. Counts refer to hours, which can belong to the same pollution episode. No nearby readings were used.

| Sample | Hours | MAE | RMSE | MAE >60 | MAE >100 | Hits >100 | False alarms >100 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Release, 30 cities | 3,945 | 30.84 → 27.32 | 44.15 → 38.05 | 32.87 → 27.00 | 45.07 → 41.87 | 260 → 195 of 600 | 638 → 410 |
| Subset ≥50 km from training sites, 17 cities | 2,160 | 22.83 → 21.22 | 34.09 → 29.75 | 32.75 → 27.04 | 51.91 → 45.99 | 71 → 61 of 280 | 108 → 68 |
| Confirmation, 30 other cities | 3,824 | 24.18 → 23.39 | 34.80 → 31.52 | 29.06 → 24.18 | 56.30 → 54.30 | 37 → 38 of 239 | 290 → 118 |

The first sample improved in 19 cities. Paired city bootstrap 95% intervals for MAE reduction were 0.78 to 6.70 overall and −2.37 to 10.08 above 100. On confirmation, 17 cities improved and both intervals included zero. Above 100 on the release sample, signed error worsened from −24.82 to −37.05. On confirmation, counting either prediction above 100 caught 39 hours with 296 false alarms. Agreement is descriptive. Neither output should be treated as a reliable alarm.

The nominal 90% range uses a finite-sample order statistic of absolute forward validation residuals divided by prediction plus 15. Release coverage was 93.1% overall and 91.5% above 60. This is marginal retrospective coverage. Station quality and availability vary. Excluding 711 hours with nearly fixed particulate ratios changed overall MAE from 31.16 to 28.22 and extreme MAE from 52.22 to 46.37 in the paired comparison. Only 16 hours from 24 December were usable across the first 30 cities. Historical weather runs and air grids may have been revised. A prospective evaluation should save exact input snapshots and their arrival times.

### Why no classifier alert?

Out-of-fold average precision was 0.209 for CatBoost with land, 0.215 without land, 0.221 with shallow trees, 0.207 without geography, 0.223 for XGBoost and 0.226 for LightGBM. These are ranking scores. We tested the best portable CatBoost candidate through the existing browser exporter. XGBoost and LightGBM were research benchmarks only. We fitted logistic calibration on out-of-fold predictions and compared six candidate cutoffs between the 90th and 95th score percentiles. The release test alone evaluated the frozen cutoff. It caught 285 of 600 extreme hours with 762 false alarms, 27.2% precision and 47.5% recall. The classifier stays offline.

## Data sources and limits

- [CAMS Global](https://open-meteo.com/en/docs/air-quality-api) and [NOAA GFS](https://open-meteo.com/en/docs/gfs-api) via Open-Meteo remain the dynamic inputs. The atmospheric pollution grid is still roughly 45 km. Land data do not increase its resolution. We found no verified, time-matched operational archive with documented station independence for the [IITM 10 km product](https://www.tropmet.res.in/~MOES/IITM-Exhibits-2023-C17/Exhibit/AQEWS_2024.pdf). A MAIAC file request returned HTML instead of scientific data. Neither is used.
- Land cover contains modified ESA WorldCover data 2021, [Zanaga et al., ESA WorldCover 10 m 2021 v200](https://doi.org/10.5281/zenodo.7254221), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Sampled 32× overviews of Sentinel-derived classifications were aggregated to 0.04° cells. The UI averages nine cells. Interpret these as approximate area shares.
- [WorldPop, University of Southampton, India 2020 population counts, 1 km](https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/IND/), CC BY 4.0. We aggregated counts and log-transformed the mean as a development feature. Built-up land and population cannot distinguish individual industrial sources. There is no direct industrial emissions inventory in this release.
- We acknowledge use of [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) data and imagery operated by NASA LANCE, part of NASA Earth Science Data and Information System. The public build samples NOAA-20 VIIRS nominal and high-confidence thermal detections within 100 km for the preceding 24 hours. A scheduled Pages build requests a refresh every six hours. Data older than 12 hours are hidden. Repeated observations, industrial heat, observation delays and clouds affect counts. [Archive replacements](https://firms.modaps.eosdis.nasa.gov/download/) complicate replay, so these counts never enter scoring. The local build defaults to unavailable until a snapshot is generated.

## Reproduce

Complete the [weather study setup](WEATHER.md#reproduction), install research/requirements.txt and put the repository root and research directory on PYTHONPATH. The raw cache under .chat-context/study stays local. Archives may change.

```sh
python research/land.py
python research/extreme_data.py
python research/extreme_data.py --assemble
python research/extreme_train.py
python research/extreme_data.py --audit
python research/extreme_data.py --audit --assemble
python research/extreme_audit.py
python research/extreme_confirm.py
python research/extreme_confirm.py --score
python tests/extreme_parity.py
python -m pytest -q
node --test frontend/test/*.test.js
python tests/india_browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/ 1360 390
```
