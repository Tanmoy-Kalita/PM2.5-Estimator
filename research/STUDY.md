# How much of a PM2.5 gap can a monitoring station recover?

**A retrospective study of joint sensor outages in Pune, India**
AirRecover · [App](https://tanmoy-kalita.github.io/PM2.5-Estimator/) · [Metrics and folds](results.json) · [Training code](train.py)

## Abstract

How well can an analyst reconstruct a missing daily PM2.5 value when the other sensors also fail? We assessed 2,640 station-days at four sites. With all four station inputs available, compact gradient boosting achieved mean absolute error (MAE) of 8.08 µg/m³ on 221 later observations. Of 88 days with missing or inadequate PM2.5 coverage, only six retained all four predictors. Two smaller input sets extended the number of usable station-days to 19. Replaying the mix of development-period outages on 220 matched records increased MAE from 8.07 to 14.02 µg/m³. The main contribution is an evaluation of the cost of losing multiple inputs and the limits of a regional fallback.

## 1. Motivation and prior work

An environmental analyst may have a month of data with blanks in the PM2.5 column. Deleting days can change the monthly mean. Filling every blank without an audit trail can conceal the reason for missingness. AirRecover preserves observations and reports which inputs supported each estimate.

- [Venkataraman et al. (2024)](https://doi.org/10.1029/2024JD040834) observed substantial daily gaps at Indian stations. [Vohra et al. (2024)](https://doi.org/10.1016/j.aeaoa.2024.100308) identified repeated readings, outliers and unit problems.
- [Yu et al., IEEE Access (2020)](https://doi.org/10.1109/ACCESS.2020.2988684) investigated matrix completion. [Yu et al., IEEE Transactions on Big Data (2025)](https://doi.org/10.1109/TBDATA.2025.3533882) combined convolutional layers with spatial and temporal attention. [GRIN](https://github.com/Graph-Machine-Learning-Group/grin) uses a bidirectional graph network. Later observations cannot be assumed available at the end of a live day.
- [A 38-station study in Delhi](https://pubmed.ncbi.nlm.nih.gov/37219777/) investigated long gaps. [Shafi and Scafetta](https://pubmed.ncbi.nlm.nih.gov/42690599/) reconstructed daily pollution using correlated stations. [Zaffran et al.](https://proceedings.mlr.press/v202/zaffran23a.html) explain why aggregate uncertainty coverage can conceal failures for specific missing inputs.

These precedents motivate an applied question about **error at attainable input coverage**. The study does not establish algorithmic priority. No published architecture was ranked using incompatible scores from other cities.

## 2. Data and quality checks

We inspected [the Pune daily compilation](https://doi.org/10.17632/y6p778djzj.1). Of 3,751 rows, 2,013 contain PM2.5 and 1,339 contain PM10. Some PM2.5 entries repeat at 1,060 µg/m³. The table lacks the intraday counts needed for our quality check. We therefore rebuilt daily means directly from [OpenAQ's public station archive](https://docs.openaq.org/aws/about) on 31 December 2026 UTC. Data providers include CPCB, MPCB and IITM. Source rights remain with their providers. The archive may receive later corrections.

The audit downloaded 3,011 daily files for five stations, from 1 March 2025 through 20 December 2026. We excluded **Shivajinagar (11613)** across the entire period. Development data included days such as 2 October 2025 with PM2.5 of 688.383 and PM10 of 17.072 µg/m³ and a cluster of similar inconsistencies. Their cause is unconfirmed. Aggregate source quality and date coverage were inspected before fitting. The later period was held out of model training, selection and interval fitting. This is retrospective evidence and requires prospective replication.

We retained [Wakad](https://explore.openaq.org/locations/3409436), [Katraj Dairy](https://explore.openaq.org/locations/3409438), [Pune University](https://explore.openaq.org/locations/3409439) and [Mhada Colony](https://explore.openaq.org/locations/11609). Their 2,409 available files span 660 calendar days. Of 2,640 possible site-days, 1,794 have usable PM2.5. Absent files, low coverage and rejected measurements all count as gaps. These may reflect transmission delays or quality screening as well as sensor failures.

The daily target is the mean of valid hourly means grouped by the reported date and clock hour in India. Duplicate timestamps count once per channel. Require at least 18 distinct hours and three distinct values per channel. The 18-hour rule does not require a fixed number of quarters per hour. OpenAQ timestamps can mark period ends, so grouping by the timestamp day is an approximation to a physical midnight-to-midnight period. We enforce expected units and broad sanity limits in [prepare.py](prepare.py), then apply the same input bounds as the app. These are engineering choices, not regulatory certification. The results retain unusual but admissible days.

| Input set | Daily features | Interpretation |
| --- | --- | --- |
| Full | PM10 and O₃ in µg/m³, relative humidity in %, temperature in °C | Four local instruments |
| Particle | PM10 | Local backup if other instruments are missing |
| Without PM10 | O₃, humidity and temperature | Tests dependence on the particle measurement |
| Regional | Modeled PM10, NO₂, O₃ and CO in µg/m³ | [CAMS Global via Open-Meteo](https://open-meteo.com/en/docs/air-quality-api), one Pune grid cell, 24 timestamps per day |

The regional inputs are from a numerical model. Its PM2.5 is used only for comparison. Co-modeled particles may share physical calculations. This is a calibration experiment using observed station targets. We cannot exclude every dependency within the external atmospheric model. Measured PM10 includes fine particles and can share an instrument with PM2.5. Variable ratios and actual PM10-only days show that the series sometimes diverge, but independent hardware is unconfirmed.

## 3. Protocol

Each model takes a fixed station indicator and sine and cosine of calendar month. Inputs are restricted to fields listed above. No city average, AQI, dominant pollutant, PM2.5 derivative, future observation, or filled label enters the model. Each route is trained only on records with its required inputs and an observed target. Scaling for ridge and KNN is fitted in each training fold. The seasonal median uses the training station and quarter, with station and network medians as backups.

Five expanding time folds keep all sites from one date together. Training begins on 1 March 2025. Each validation block lasts 75 days and starts immediately after its training window. The final model fits all eligible records through 31 August 2026. Testing covers 1 September through 20 December 2026. Source completeness and model tests are counted separately.

| Fold | Last training day | Validation dates |
| --- | --- | --- |
| 1 | 21 Aug 2025 | 22 Aug – 4 Nov 2025 |
| 2 | 4 Nov 2025 | 5 Nov 2025 – 18 Jan 2026 |
| 3 | 18 Jan 2026 | 19 Jan – 3 Apr 2026 |
| 4 | 3 Apr 2026 | 4 Apr – 17 Jun 2026 |
| 5 | 17 Jun 2026 | 18 Jun – 31 Aug 2026 |

We compared the original [200-tree random forest configuration](../src/config.py), station-quarter median, ridge regression, 12-neighbor regression and 80 shallow boosting trees. The original app learned a different target from Open-Meteo. We reran its RF configuration on identical new inputs and dates so that model comparisons are meaningful. The old one-step LSTM had no sequence of prior days. Training a large network on these sparse single-day inputs would require evidence of benefit.

The browser candidates were ridge and compact boosting. Choose by lowest mean validation MAE before inspecting test scores. KNN would ship example records, and the original RF is larger. The winning portable representation was boosting for every route. Some unrestricted baselines do better on specific splits. For example, KNN achieved lower regional CV MAE (14.15) but higher test MAE (16.47). Ridge achieved a lower PM10-only test MAE (9.54) than the selected model. We kept the validation selection fixed.

## 4. Results

Errors are in µg/m³. MAE gives average absolute deviation. RMSE weights large misses more heavily. Fold averages have equal weight and ± denotes the sample standard deviation. Percentage error is unstable near zero. Category F1 addresses a separate classification task. We use error magnitudes instead of R² for comparing periods with very different pollution ranges.

### Four measured inputs, same days

| Method | 5-fold MAE | 5-fold RMSE | Train MAE | Test MAE | Test RMSE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Seasonal median | 16.80 ± 10.37 | 21.93 ± 12.13 | 9.52 | 20.68 | 30.82 |
| Original RF configuration | 9.00 ± 6.34 | 11.86 ± 8.27 | 1.86 | 8.46 | 13.94 |
| Ridge | 8.69 ± 4.04 | 10.98 ± 5.39 | 6.13 | 8.50 | 13.32 |
| KNN | 10.10 ± 4.00 | 13.68 ± 5.70 | 4.93 | 13.06 | 19.52 |
| **Compact boosting** | **7.91 ± 4.56** | **10.48 ± 6.10** | **5.21** | **8.08** | **13.10** |

There were 1,056 training and 221 test rows. The train-to-test MAE gap fell from 6.60 for RF to 2.87 for boosting. A remaining gap and high fold variability argue against a claim of zero overfitting. The paired test MAE improvement over RF was 0.38, with an approximate 95% interval from −0.44 to +1.13. It includes zero. Intervals use 2,000 circular block bootstrap replicates with seven-day blocks and all sites kept together. These intervals describe one finite test period.

### Availability and uncertainty by input set

| Route | Test rows | Test MAE | Test RMSE | Range coverage | Average width |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full | 221 | 8.08 | 13.10 | 85.5% | 29.70 |
| Particle | 352 | 10.09 | 16.38 | 88.6% | 39.53 |
| Without PM10 | 225 | 11.71 | 19.55 | 90.7% | 47.43 |
| Regional | 356 | 14.73 | 24.46 | 91.6% | 60.13 |

These rows overlap. They describe the model on **all** eligible test observations for that route, not just the rows on which a fallback would be selected. Mhada Colony had no full-input test rows. The regional route improved the provider's MAE from 18.61 to 14.73 on 356 matched observations. The paired improvement interval is +0.93 to +6.89. On the smaller subset of 220 complete cases with a peer, the provider was slightly better (13.81 versus 14.06).

Intervals use the finite-sample upper 90% order statistic of out-of-fold absolute error divided by prediction plus 15. Multiply this by the new prediction plus 15 for the half-width, clipping the lower end at zero. The offset stabilizes low values. Calibration shares development folds with model selection. Time dependence and drift violate assumptions required for a formal coverage guarantee. The interface reports observed coverage. On 29 full-input test days above 60 µg/m³, MAE rose to 16.72 and coverage fell to 75.9%. A held-out spike of 150.609 was estimated at 92.8. This tool should not be used to certify safe conditions.

### Actual gaps and simulated losses

Only 6 of 88 missing test station-days retained four inputs. Partial records supported another 13 (two PM10 and eleven without PM10). Of the 69 remaining, a regional grid estimate can be calculated separately. The app requires an explicit live source selection. It never sends uploaded data to the provider. A peer station reported on 48 of the 88 gaps. The missing targets have no ground truth, so these counts measure availability only.

On 220 complete matched records, MAE was 8.07 with four channels, 8.22 with PM10, 11.90 without PM10, 12.33 for the median of other sites and 14.06 for the regional model. Drawing one joint input mask per row from development days without a usable target (seed 42) routed 217 of 220 to the regional model. MAE rose to 14.02 with 89.1% interval coverage and mean width 51.81. This is one sensitivity analysis. The development and test mixes differ substantially. A random replay cannot identify the true errors on missing days or preserve every cause of missingness.

| Simulated PM2.5 loss | Comparable rows | Available-input model MAE | Last observed MAE | Other-site median MAE |
| --- | ---: | ---: | ---: | ---: |
| 1 day | 354 | 9.89 | 11.18 | 15.18 |
| 3 days | 277 | 9.73 | 12.13 | 13.67 |
| 7 days | 139 | 6.92 | 29.58 | 11.42 |

The fixed policy prefers full inputs, then PM10, then the three remaining measurements, then regional inputs. These offline experiments use non-overlapping blocks anchored at the start of the test period, with each site's own target hidden. Only complete target blocks qualify. Scoring uses the intersection with available peer observations. Persistence uses the last available measurement before the block. Longer blocks have different eligible dates, so the lower seven-day error does not imply that longer gaps are easier.

### Transfer, limitations and replication

Retraining without the evaluated site changed regional MAE at Mhada Colony from 13.87 to 27.52 and at Katraj Dairy from 14.20 to 26.90. This supports limiting live use to tested sites. All route-specific train errors, site results, omitted-site checks and fold scores are in [results.json](results.json).

The regional grid is coarse. The sample spans less than two years, and data gaps may track extreme weather or pollution. A stronger publication claim would require replication in additional cities and seasons, independently checked station metadata, a future locked test period, and head-to-head implementations of published methods under identical constraints. This report is an engineering study, not a peer-reviewed result.

[Reproduction instructions](../README.md#reproduce-the-study) · [Daily aggregation](prepare.py) · [Evaluation and export](train.py) · [Interval coverage by model](results.json)
