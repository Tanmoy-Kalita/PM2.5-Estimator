# Estimating PM2.5 at a new Indian station

[Live application](https://tanmoy-kalita.github.io/PM2.5-Estimator/) · [Transfer study results](india_results.json) · [Pune study](STUDY.md)

## Choose a data source

| User goal | Required data | What the application returns |
| --- | --- | --- |
| See current conditions | A city, town or coordinates | An [hourly model prediction](HOURLY.md) and yesterday's profile when complete |
| Check a nearby station | A participating OpenAQ site within approximately 35 km | A [station estimate](PEAKS.md) if history qualifies, plus archived reports matched by station and hour with an interactive error chart |
| Fill gaps at a new station | Date and daily measured PM10 | A daily cross-city estimate, empirical range and optional file comparison |
| Train privately | A date, at least one sensor and 60 earlier days with measured PM2.5 per station | A local ridge estimate when previous predictions beat the station's expanding mean |
| Reconstruct a studied Pune station | Station-specific daily inputs | The unchanged [Pune models](STUDY.md) |

Place search uses [Open-Meteo geocoding](https://open-meteo.com/en/docs/geocoding-api) filtered to IN. Latitude and longitude work inside a broad bounding box (6–38° N and 68–98° E). The rectangle includes neighboring territory. [CAMS Global via Open-Meteo](https://open-meteo.com/en/docs/air-quality-api) has about 45 km horizontal resolution and three-hourly native forecasts. Returned hourly values can include interpolation. Two neighborhoods can share a grid cell. The [hourly model](HOURLY.md) estimates PM2.5 using seven regional variables and local time. Local accuracy varies. It has no daily health classification. The station lookup uses a directory of 514 recently reporting monitors and looks back up to 14 days. The [OpenAQ archive](https://docs.openaq.org/aws/about) publishes with a delay.

## Can a model transfer to unseen stations?

I used the [Indian location index](https://github.com/damanjz/india-air-quality-bi/blob/main/reference/openaq_locations_india_bbox.csv) to identify station IDs and downloaded the original [CPCB and state network observations via OpenAQ](https://registry.opendata.aws/openaq/). The downloader uses a fixed convenience sample and the same hourly checks as the Pune study. Units are µg/m³. Each daily concentration requires 18 distinct hours and three distinct measurements. A missing PM2.5 label cannot be scored.

The experiment uses PM10 and cyclic month only. PM10 includes fine particles and the instruments may have shared failure modes. The model cannot reconstruct every outage. No PM2.5, AQI, geography, sensor ID, future observations or filled labels enter prediction. Input limits are 0–500 µg/m³. Observations outside the narrower training range receive a warning.

- Development sampled every fourth day from 1 March 2025 through 31 August 2026. Of 18 candidate cities, 16 supplied 1,677 paired observations. Kochi and Agartala contributed none.
- Five validation folds train on earlier dates and exclude the validation cities entirely. Each validation block spans 18 sampled dates. Each development city appears in one validation group. The folds have 54, 53, 59, 33 and 52 eligible rows. Scaling and the median ratio are learned inside each training split.
- The first test sampled every fourth day from 1 September to 20 December 2026 in six different cities. Chandigarh, Guwahati, Indore, Jodhpur and Patna supplied 94 observations. Coimbatore had no eligible pairs.
- An initial experiment had 8.61 test MAE and 12.95 mean validation MAE for boosting. Inspection of training data found implausible pairs, including PM2.5 of 683.157 with PM10 of 100.929 in Chennai. A training-only quality rule excludes PM2.5 above 1.5 × PM10 + 10. This heuristic removed seven development rows. All validation and test outcomes were retained. The revised model improved mean validation MAE but the first test MAE increased to 9.45. The first test had already been viewed.
- After this change I froze the model and checked all available dates from 1 September to 20 December in seven further cities. The additional sample supplied 522 pairs from six cities. Imphal contributed none. The tests cover the same season and different cities. They are retrospective.

### Comparison on the first test

The study selected between ridge and compact gradient boosting by mean CV MAE. The two simpler baselines help quantify whether that choice adds value. Units are µg/m³ and ± is sample standard deviation across folds.

| Method | Five-fold MAE | Five-fold RMSE | Test MAE | Test RMSE |
| --- | ---: | ---: | ---: | ---: |
| Training median | 21.53 ± 16.93 | 27.00 ± 18.93 | 16.95 | 22.96 |
| Median PM2.5 to PM10 ratio | **12.62 ± 4.85** | 16.43 ± 5.47 | 11.19 | 13.89 |
| Ridge | 14.16 ± 7.51 | 17.96 ± 8.76 | **9.18** | **11.69** |
| Deployed boosting | 12.77 ± 6.88 | **16.02 ± 7.91** | 9.45 | 12.32 |

### Additional test with the fixed model

| City | Days | MAE | RMSE |
| --- | ---: | ---: | ---: |
| Dehradun | 96 | 8.23 | 14.32 |
| Kanpur | 88 | 8.86 | 12.41 |
| Siliguri | 88 | 7.23 | 8.75 |
| Surat | 80 | 13.53 | 21.72 |
| Thiruvananthapuram | 88 | 7.56 | 9.54 |
| Visakhapatnam | 82 | 9.75 | 15.17 |
| All | 522 | **9.11** | **14.15** |

The median baseline scored 19.01 MAE and the ratio baseline 9.18. The small difference from the ratio does not establish superiority. The nominal 90% ranges use normalized out-of-fold errors as in the Pune study and covered 96.2% of these observations. Time dependence and site-specific bias limit their interpretation. On the 100 days above 60 µg/m³, MAE rose to 20.21 and mean signed error was −13.46. This version should not be used for warnings or compliance assessments. The results do not represent every region, unmonitored village, season or user file.

## Private CSV training

Use independent daily observations. A station column is needed for multiple sites. If missing, the application treats the file as one site. Predictor options are PM10, ozone, NO₂, SO₂ and CO in µg/m³, humidity in percent, temperature in °C and wind in km/h. Unmap unused columns. Never use values derived from PM2.5. Column-name checks cannot verify the provenance or units of a renamed column.

The browser sorts each station by date. Each prediction uses the preceding complete labeled days at that site. Earlier rows initialize a standardized ridge model with penalty 10, mapped measurements and month sine and cosine. Predictions start internally after 30 prior labels. A row can receive an estimate after 60 prior labels if the model's cumulative absolute error on earlier predictions is below that of the expanding historical mean. Its own label can update only later predictions. Blank targets never become training labels. Results are exported in input order. Historical training rows have no retrospective prediction. No prediction intervals are claimed for local fits.

On the 1,677 development pairs used as a replay file, 730 had sufficient prior labels and 679 passed the error check. Those 679 estimates matched scikit-learn within 1e-7 and had MAE 10.61. The score is conditional on eligibility. This is a software and behavior check on the development stations. It cannot establish the accuracy of an unknown file.

## Reproduce

After the [project setup](../README.md#reproduce-the-study), run the following in order from the repo root. The optional Pune archive links use cached Pune files. Upstream corrections may affect results. Check the two data hashes in [india_results.json](india_results.json).

```sh
python research/india_data.py
python research/india_train.py
python research/india_test.py
node --test frontend/test/*.test.js
python tests/india_parity.py
python tests/india_browser.py https://tanmoy-kalita.github.io/PM2.5-Estimator/
```

The last research script adds the external evaluation to the browser artifact. Run it before building. With Docker running, use `python tests/india_parity.py http://127.0.0.1:8501` to check HTTP responses. The production site runs both CSV modes on-device.
