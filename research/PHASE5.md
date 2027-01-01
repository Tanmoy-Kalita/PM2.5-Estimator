# Phase 5 · Can we catch more extreme hours without adding false alarms?

**Release decision.** Keep the previous regional and station models. Three experiments reduced false alarms but missed more extreme hours. The public app now includes a historical monthly chart and the independent comparisons in Model study. No rejected weights or threshold are active.

We count an extreme hour when its measured PM2.5 is strictly above 100 µg/m³. A hit means a prediction also cleared that threshold. A false alarm is a crossing on an hour at or below 100. These are correlated hours, not independent pollution episodes. The cutoff is for research and has no official AQI interpretation.

## Independent comparisons

Each row compares identical hours. All errors are in µg/m³. The geographic tests share 17–28 December 2026, including days previously studied elsewhere. These are later dates than training and new test monitors. No newer observation window was available from the archive at collection time. Seasonal generalization remains untested.

| Task | Hours | MAE | RMSE | MAE above 100 | Hits above 100 | False alarms |
|---|---:|---:|---:|---:|---:|---:|
| [Regional, 60 new locations](phase5_results.json) | 9,663 | 27.49 → 27.30 | 40.43 → 40.99 | 51.96 → 56.14 | 597 → 458 of 1,602 | 825 → 653 |
| [Earlier reports at 41 other stations](adapt_results.json) | 6,546 | 17.78 → 17.55 | 31.35 → 31.13 | 54.59 → 54.63 | 257 → 237 of 780 | 94 → 56 |
| [A different nearby monitor, 41 target sites](transfer_results.json) | 7,181 | 28.30 → 26.49 | 42.45 → 40.24 | 57.38 → 59.62 | 542 → 384 of 1,442 | 554 → 230 |

The regional classifier caught 506 hours with 685 false alarms. Its recall of 31.6% was below the deployed regressor’s 37.3%. The false-positive rate fell from 10.23% to 8.50%. The [release checks](phase5_gate.py) require more hits without more false alarms, plus an absolute cap of 12.26% for the detector. A lower threshold chosen after examining these results would invalidate the comparison.

In the 37 locations at least 50 km from our training sites (5,862 hours), regional MAE increased from 22.94 to 23.21 and extreme hits fell from 86 to 8 of 807. This measures distance to training sites, not distance to every operational monitor. The deployed model uses no nearby readings in this branch. Removing 1,355 hours flagged by the particulate ratio audit still gave higher extreme MAE, 57.15 → 59.39. The paired city bootstrap 95% interval for overall regional MAE reduction was −1.53 to 1.94. The corresponding station and transfer intervals also included zero.

## Model development

We added earlier observations from 60 previous evaluation sites. Of 100,671 development hours, 100,635 had complete additional predictors across 150 cities, including 10,425 extreme hours. The latest label publication was 16 December 2026. The [previous model](EXTREMES.md) remains available unchanged.

We held out geographic blocks in five forward windows and removed training sites in a roughly 30 km buffer from validation points. Each training observation and archive release predates its fold. All weather windows end at the estimate hour. We used fixed features and no globally fitted scaler or imputer. The baseline is refitted on its original eligible training set, while release comparisons use the deployed artifact. The model changes combine extra data and different predictors or settings, so individual causes cannot be inferred from the final test.

[Regional validation](phase5_cv.json) gives fold dates, cities, publication cutoffs and metrics. Values below are mean ± sample standard deviation. MAE measures absolute concentration error and RMSE emphasizes larger errors. The extreme subset uses measured concentrations. Recall and false alarms address the separate threshold task.

| Recipe | MAE | RMSE | MAE above 100 |
|---|---:|---:|---:|
| Phase 4 | 24.91 ± 4.85 | 38.14 ± 14.07 | 65.68 ± 17.04 |
| Weather history | 24.27 ± 4.34 | 37.72 ± 13.10 | 66.93 ± 14.57 |
| Historical grid | 24.19 ± 4.17 | 37.14 ± 12.88 | 63.20 ± 13.22 |
| Power and grid | 23.63 ± 3.51 | 36.60 ± 12.76 | 62.95 ± 12.72 |
| Quality weighted | 24.04 ± 3.95 | 37.14 ± 12.72 | 63.90 ± 12.05 |

The selected 140-tree CatBoost regressor weighted overall, above-60 and above-100 MAE by 55%, 20% and 25%. Training MAE was 17.95, below the validation error. The quality variant downweighted 8,156 hours from 424 development station-days with unusually fixed particulate ratios. The flag is a data-quality diagnostic, never a predictor. Main evaluation scores include flagged observations.

Three CatBoost classifiers were compared at a common out-of-fold false-alarm budget. The selected model caught 167 versus 127 extreme hours at 487 false alarms. These numbers are for selection only. The operating point used the pooled out-of-fold negative scores with a strict comparison. We froze the features, trees and cutoff before scoring the 60 new locations. Archive revisions and stitched weather forecasts prevent proof of exact live input availability.

The [station experiment](adapt_cv.json) compared lagged profiles and recent variability on 70,378 eligible hours from 149 cities. It requires at least two earlier days with 12 or more hours, at lags of 4, 8, 12 or 16 days. Publication must precede or equal the estimated hour. The previous residual model and challenger use the same eligible hours. The [nearby experiment](transfer_audit.py) used distinct target and donor IDs, a fixed donor weight of 0.8 minus 0.02 per km within 0.5–15 km and the unchanged regional estimate on 137 hours with insufficient history. Donor observations never include the target site. This experiment covers additional monitors in partly familiar cities and does not measure geographic extrapolation.

## Historical chart and sources

The interactive chart aggregates 730 daily maps from [Kawano et al., High-Quality Daily PM2.5 Datasets for India at 10 km Resolution, version 2](https://doi.org/10.5281/zenodo.13694585), described in [Science Advances](https://doi.org/10.1126/sciadv.adq1071). We reprojected 2021–22 full-model estimates to a 0.1° grid, rounded monthly means and computed the percentage of valid days above 100. We require 40 valid days per month across the two years and allow an edge fill up to two source cells away. The daily percentage is historical, not a current hourly probability. These satellite-informed estimates may reflect earlier monitor data. We make no claim of upstream station independence.

We also derived approximate distance and capacity features from 253 Indian coal plants in the [World Resources Institute Global Power Plant Database, January 2022 snapshot](https://github.com/wri/global-power-plant-database/tree/7a91cfbb2a4e272597acbc00506d61fc1ec73b3d). Mapped generating capacity does not establish current emissions. Both datasets are adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [OpenAQ](https://docs.openaq.org/aws/about) supplies the delayed station observations. [Open-Meteo](https://open-meteo.com/en/docs/air-quality-api) provides regional CAMS air inputs and [GFS weather](https://open-meteo.com/en/docs/gfs-api). The 10 km historical chart does not change live atmospheric resolution.

## Reproduction

Complete [Phase 4](EXTREMES.md#reproduce) first. Activate the research environment and include the root and research directories in PYTHONPATH. Run the following from the repository root. The final three audit scripts update the same public study package in order. Raw data stay in the ignored study cache. Revisions to the upstream archives may change sample counts.

```sh
python research/phase5_sources.py
python research/phase5_expand.py
python research/phase5_features.py
python research/phase5_train.py
python research/phase5_data.py
python research/phase5_data.py --assemble
python research/phase5_audit.py
python research/adapt_train.py
python research/adapt_data.py
python research/adapt_data.py --assemble
python research/adapt_audit.py
python research/transfer_data.py
python research/transfer_data.py --sources
python research/transfer_audit.py
python tests/phase5_parity.py
python -m pytest -q
node --test frontend/test/*.test.js
```
