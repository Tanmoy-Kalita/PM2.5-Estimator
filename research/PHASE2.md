# Estimating high PM₂.₅ across India

[Live estimator](https://tanmoy-kalita.github.io/PM2.5-Estimator/) · [Final audit](release.json) · [Exploratory runs](phase2.json) · [Source checks](release_quality.json) · [Private CSV evaluation](file_results.json)

## What changed

The browser runs 96 shallow gradient-boosted trees trained with Huber loss. The new fit uses **46,889 hourly labels across 28 cities**, up from 36,434 across 16. Hours above 60 µg/m³ receive 1.15 times the training weight. The threshold defines an error slice, not an hourly AQI or a health threshold. At inference the model receives seven CAMS Global fields and cyclic local hour and month. The target, CAMS PM₂.₅, city, site ID and station readings are excluded. A separate [station correction](PEAKS.md) can use earlier published reports from that monitor.

## New cities and later dates

The final challenger and release criteria were fixed before scoring **5,759 hours in 12 further cities**, 1 September through 18 December 2026. Each city contributes one monitoring location. These are retrospectively sampled observations, with unequal sample sizes. The test city list and every result by city are in [release.json](release.json). The baseline is the exact [previous browser artifact](regional_v1.json). MAE and RMSE are in µg/m³.

| Observed PM₂.₅ | Hours | Previous MAE | New MAE | Previous RMSE | New RMSE | With station history MAE |
|---|---:|---:|---:|---:|---:|---:|
| All | 5,759 | 17.87 | 17.77 | 29.43 | 29.41 | 14.61 |
| Up to 60 | 4,609 | 13.72 | 13.69 | 18.57 | 18.51 | 11.34 |
| Above 60 | 1,150 | 34.50 | 34.13 | 54.36 | 54.38 | 27.70 |
| Above 100 | 210 | 81.24 | 80.39 | 110.72 | 109.94 | 73.56 |

The last column uses the existing station model on 5,075 eligible hours and the new regional estimate on the rest. History draws on at least two qualifying days 4, 8, 12 or 16 days earlier, each published by the estimated hour. This measures gap filling with delayed history. A new site without reports only gets the regional prediction. The station model itself has not been retrained.

Regional MAE decreased in 9 of 12 cities overall and in 7 of 11 with high readings. Resampling cities 10,000 times gives 95% intervals for MAE reduction of −0.42 to 0.52 overall and −0.52 to 1.33 above 60. Both include zero. The regional error averaged **−25.11** above 60. Peak RMSE rose slightly. On the prior 11-city test, MAE rose from 16.72 to 16.78 overall and fell from 28.95 to 27.47 above 60. No nationwide or seasonal guarantee follows.

MAE estimates typical absolute miss, RMSE emphasizes large misses and signed bias shows whether peaks are underestimated. No classification accuracy or percentage errors are used. The target is continuous and small denominators make percentage errors unstable. Training MAE was 17.88. Different training and test distributions make that comparison insufficient to rule out overfitting.

## Selection and leakage controls

Each of five expanding windows tests 75 calendar days using cities excluded from fitting. The original development cities rotate through validation. The additional 12 cities supply training rows only, still subject to date and publication cutoffs. Every training label must precede the window and have an earlier archive LastModified timestamp. The final training cutoff is 1 September 2026 IST. No learned scaling or imputation is required for the trees. Missing inputs are excluded. Timestamp and site pairs must be unique.

| Model | Five-fold MAE | Five-fold RMSE | MAE above 60 | Exploratory six-city MAE | Six-city MAE above 60 |
|---|---:|---:|---:|---:|---:|
| Prior recipe, release-aware refit | 22.30 ± 12.83 | 33.07 ± 20.11 | 51.61 ± 21.16 | 17.61 | 27.77 |
| Expanded data | 21.35 ± 11.78 | 32.23 ± 19.24 | 50.26 ± 20.63 | 17.53 | 27.93 |
| Peak weight 1.55 | 21.82 ± 10.78 | 32.49 ± 17.63 | 48.14 ± 19.79 | 18.59 | 25.00 |
| Extra Trees | 22.04 ± 10.50 | 32.77 ± 17.72 | 48.02 ± 21.19 | 19.81 | 27.25 |
| XGBoost | 22.62 ± 11.00 | 33.63 ± 18.04 | 49.27 ± 19.69 | 20.90 | 27.04 |
| LightGBM | 22.87 ± 11.37 | 33.72 ± 17.93 | 48.49 ± 19.42 | 21.03 | 27.24 |
| CatBoost | 22.67 ± 11.31 | 33.53 ± 18.55 | 49.08 ± 20.83 | 20.52 | 26.58 |
| Final weight 1.15 | 21.32 ± 11.35 | 32.13 ± 18.63 | 49.55 ± 19.91 | — | — |

Fold metrics are unweighted means ± sample standard deviations. The first round ranked eligible models by 65% overall MAE and 35% peak MAE. The unweighted expansion won but had slightly higher peak MAE in the 2,531-hour exploratory set. Strong weighting hurt ordinary conditions. We therefore tried one milder weight and reserved the separate 12 cities for the final audit. Promotion required no increase in all-hour or peak MAE, and at most 5% higher ordinary-hour MAE in both CV and final audit. The final audit was a deployment gate. Reuse of these results for future tuning requires a new test set.

## Data quality and uncertainty

[OpenAQ archive](https://docs.openaq.org/aws/about) station observations are matched to [CAMS via Open-Meteo](https://open-meteo.com/en/docs/air-quality-api). Extra training sites are sampled every eighth day and audit sites every fourth day. Archive corrections and revised CAMS fields mean a historical replay may differ from the inputs available in real time. This is a same-hour estimate, not a forecast. Coarse grid cells, sparse sites, local sources and short seasonal coverage limit transfer.

The [fixed-ratio check](peak_quality.py) found 144 test hours on eight days with suspiciously stable station PM₂.₅ to PM₁₀ ratios. Another 25 days lacked enough pairs to check. Removing flagged days in a sensitivity analysis gave regional MAE 17.71 → 17.54 overall and 34.79 → 34.02 above 60. A ratio alone cannot identify how the station produced its reading. Station PM₁₀ is never an input to this regional model.

The regional range uses the finite-sample 90th percentile of absolute forward-fold residuals divided by prediction plus 15, rescaled at inference and floored at zero. Coverage was 94.9% overall and only 83.0% above 60. These are empirical ranges. Spatial and temporal shifts preclude a coverage guarantee.

## Uploaded daily measurements

The private model compares standardized ridge penalties 10 and 1 using absolute errors from the same station's preceding labeled rows. Starting after 30 complete observations it scores each next row before updating the running mean, covariance and error history. The weaker penalty must reduce prior cumulative error by more than 2%. Predictions require 60 prior labels and a better track record than the expanding historical mean. Each range uses earlier scaled residuals only. Exact copies of earlier targets block local predictions. A squared correlation of at least 0.9999 prompts a source warning. Derived proxies can evade these checks. Users must supply independent measurements and dates when values were genuinely available.

[Browser replay](file_check.mjs) used daily PM₁₀ only plus calendar month and compared identical station-days with estimates from both recipes. These are rolling checks within each file, separate from hourly cross-validation.

| Sample | Days / above 60 | Previous → adaptive MAE | Previous → adaptive peak MAE | New range coverage |
|---|---:|---:|---:|---:|
| Development | 679 / 126 | 10.61 → 10.56 | 20.69 → 20.16 | 89.2% |
| Six external stations | 161 / 54 | 7.20 → 7.04 | 8.59 → 8.48 | 93.2% |
| Pune archive | 1,894 / 336 | 14.58 → 14.51 | 28.52 → 27.72 | 88.0% |

Five additional Pune estimates were excluded from the paired comparison. Files with different sensors, drift, long outages or publication delays need their own checks. The pretrained daily India and Pune models are unchanged.

## Reproduction

Install the pinned [research requirements](requirements.txt) and frontend dependencies. Start with the [India study caches](INDIA.md#reproduce), the Pune daily cache and the original hourly join from `python research/live_data.py`. Run from the repository root with that root on PYTHONPATH. Keep the original artifact for comparisons. The original regional and station studies describe earlier versions.

```sh
python research/expand.py
python research/phase2.py
python research/expand.py --final
python research/release.py
python research/publish_phase2.py
node research/file_check.mjs
python tests/live_parity.py
node --test frontend/test/*.test.js
```

Compare source hashes before interpreting changed results. Downloads use public files, may take several minutes and are cached under the ignored .chat-context directory. The public site serves the exported model and compact metrics. No CSV data is sent to the server.
