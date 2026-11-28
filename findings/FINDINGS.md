# Findings

WAPE is the sum of absolute dollar errors divided by total true incremental contribution. Incremental contribution is the sales the ads added above baseline. Baseline is the sales that would have happened with no ads. A channel a method does not estimate counts as zero. Lower is closer.

A media mix model splits sales credit across ad channels from how spend moved over time. Attribution gives each sale to the last ad click before the order. A geo test turns a channel off in some places and compares sales with places that kept it.

The media mix model is closest, at WAPE 22.0%. Attribution is 146.3%. The geo test is 83.2%.

Attribution's largest miss is paid_search, over by +265.2% ($80,238,201 against $21,973,027 true). The media mix model's largest miss is paid_search, over by +37.8% ($30,272,035 against $21,973,027 true). A holdout is a test that sets one channel's spend to zero in some places. An estimand is the quantity the test is built to measure. On the holdout's own estimand, the geo test is -5.4% ($65,165 against $68,898 of paid_social sales actually removed during the window).

ROI is contribution divided by spend. A read-through applies the window return to that channel's full spend.

| Channel | True contribution | True spend | True ROI | Attribution | MMM | Geo read-through |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| paid_search | $21,973,027 | $7,568,246 | 2.90 | $80,238,201 | $30,272,035 | — |
| paid_social | $9,834,758 | $5,128,993 | 1.92 | $12,524,765 | $10,258,201 | $8,325,359 |
| display | $2,619,600 | $3,093,545 | 0.85 | $3,063,273 | $3,093,320 | — |
| ctv | $9,448,620 | $6,018,834 | 1.57 | $1,584,877 | $8,972,515 | — |
| email | $5,760,221 | $750,514 | 7.68 | $9,121,282 | $4,504,512 | — |

Sales were $132,534,934, of which baseline was $82,874,242 and the noise term was $24,466. Attribution left $26,002,536 on direct paths with no channel.

Geo holdout on paid_social, 2024-04-22 through 2024-06-10, 10 treatment districts. MDE is the smallest effect the test was built to detect. The 80% MDE on the window total is $7,648. The planning effect, prior ROI 1.8 times withheld spend $40,146, is $72,263, so the design was powered on that prior. The true window effect is above that MDE. Adstock is the leftover effect of past spend on later sales. After the window, another $4,430 of contribution was still missing while adstock rebuilt. The test does not count that tail. Reading the window ROI across all three years of paid_social spend produces $8,325,359, -15.3% versus that channel's true three-year contribution. The rest of the geo WAPE is the four channels scored as zero. The same districts, weeks, and sales noise, applied as a planning check to the channels that were not held out: paid_search would clear it on a prior effect of $197,218; display would clear it on a prior effect of $29,368; ctv would clear it on a prior effect of $91,743; email would clear it on a prior effect of $48,715.

Priors are the ranges chosen before the fit. Saturation means extra spend adds less sales near the ceiling. A Hill curve is the bent shape of that response. Coordinate descent fits one setting at a time. The mix model is geometric adstock and a Hill curve, fit by coordinate descent inside the priors in `src/mmbench/mmm_priors.py`. R² is the share of weekly sales movement the fit tracks. In-sample R² on weekly sales is 0.997. Half-saturation is the spend where the response is halfway to its ceiling. On paid_search, the fit chose decay 0.23, slope 1.2, and half-saturation $59,095; the generator used decay 0.18, slope 1.35, and half-saturation $70,000. Priors were not updated after seeing these numbers.

Text-to-SQL: the eval has 22 questions over the semantic layer's metrics (spend, clicks, sales, district, week). The model call was not run. No local model is installed. Ollama has no model, and paid APIs were not called. Accuracy was not measured.

What ran here: Python 3.12.3, dbt 1.12.7, Dagster 1.13.31, DuckDB 2.0.1. MetricFlow query: dbt validated semantic_manifest.json. MetricFlow is installed. This run answers the metrics as SQL on the marts, not through MetricFlowEngine. Meridian: unavailable (ModuleNotFoundError). R / Robyn / GeoLift: not installed, so Robyn and GeoLift were not run.
