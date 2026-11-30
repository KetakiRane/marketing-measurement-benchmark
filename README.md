This study now lives in [marketing-analytics-projects/marketing-measurement-benchmark](https://github.com/KetakiRane/marketing-analytics-projects/tree/main/marketing-measurement-benchmark).

# marketing-measurement-benchmark

## Finding

A media mix model splits sales credit across ad channels from how spend moved over time. It is the closest of the three methods.

Baseline is the sales that would have happened with no ads. Incremental contribution is the sales the ads added above baseline.

WAPE is the sum of absolute dollar misses divided by total true incremental contribution. Lower is closer. The media mix model’s WAPE is **22.0%**.

Attribution gives each sale to the last ad click before the order. Its WAPE is **146.3%**.

A geo test turns a channel off in some places and compares sales with places that kept it. Its WAPE is **83.2%**. Most of that miss is the four channels it never estimates. On the paid-social window it does estimate, the miss is **5.4%**.

ROI is contribution divided by spend.

True incremental contribution over 156 weeks, from 2022-01-03 through 2024-12-23:

| Channel | Contribution | Spend | ROI |
| --- | ---: | ---: | ---: |
| paid_search | $21,973,027 | $7,568,246 | 2.90 |
| paid_social | $9,834,758 | $5,128,993 | 1.92 |
| display | $2,619,600 | $3,093,545 | 0.85 |
| ctv | $9,448,620 | $6,018,834 | 1.57 |
| email | $5,760,221 | $750,514 | 7.68 |

Sales were $132,534,934. Baseline was $82,874,242. The score leaves baseline out.

## Generate the data

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]" && python -m mmbench
```

Forty districts, five channels, 156 Mondays. Sales are baseline, noise, and one contribution per channel. Those parts sum to sales.

Adstock is leftover spend still affecting this week. Saturation means extra spend adds less near the ceiling. A Hill curve is that bend: `A_t = spend_t + decay * A_{t-1}`, then `beta * A^s / (A^s + k^s)`. Half-saturation is the spend halfway to the ceiling. Settings are in [dgp_params.py](src/mmbench/dgp_params.py).

A holdout sets one channel’s spend to zero in some places. Paid social is off in 10 of 40 districts for eight weeks from 2024-04-22.

Writes `data/observed/spend.csv`, `sales.csv`, `experiment.csv`, and `journeys.csv`. CTV orders are usually logged with paid search last. dbt 1.12 loads them into DuckDB ([profiles.yml](dbt/profiles.yml)). Semantic metrics in [_semantic.yml](dbt/models/semantic/_semantic.yml): `media_spend`, `media_clicks`, `media_impressions`, `revenue`.

## See the answer key

`data/answer_key/parameters.json`, `components.csv`, and `experiment_effect.csv` hold the inputs and the true dollars. Methods never read this folder. The score does.

## Run attribution

Last non-direct click on `journeys.csv` ([attribution.py](src/mmbench/attribution.py)). Paid search is high by 265.2% ($80,238,201 against $21,973,027). CTV is low by 83.2% ($1,584,877 against $9,448,620). Upper-funnel ads are ads seen before the last click. Search is often logged last. Credited revenue includes baseline.

## Run the geo test

Paid social from 2024-04-22 through 2024-06-10 ([geo.py](src/mmbench/geo.py)). A difference-in-differences estimate compares the change in test districts with the change in control districts. Missed by 5.4% ($65,165 against $68,898). A $4,430 tail after the window is not counted. Smallest effect at 80% power: $7,648. Planning effect: $72,263. Three-year paid social is 15.3% low ($8,325,359 against $9,834,758). The other four channels count as zero.

## Run the mix model

Weekly spend and sales ([mmm.py](src/mmbench/mmm.py)). Coordinate descent fits one setting at a time. Priors are ranges chosen before the fit ([mmm_priors.py](src/mmbench/mmm_priors.py)), with a 12-week pull toward round ROIs. Not taken from the answer key, and not refit. Meridian, Robyn, and GeoLift were not run.

R² is the share of weekly sales movement the model tracks: 0.997. Paid search is high by 37.8% ($30,272,035 against $21,973,027). Email is low by 21.8% ($4,504,512 against $5,760,221). Seasonality is the regular holiday lift in sales and spend. It trades credit with search.

## Read the score

[FINDINGS.md](findings/FINDINGS.md), [summary.json](findings/summary.json), and this chart ([score.py](src/mmbench/score.py)).

![Percent miss versus true 3-year incremental contribution](findings/method_error.png)

A positive bar means too much credit. The geo bar is the three-year paid-social read, not the 5.4% window. A missing geo bar counts as zero.

Text-to-SQL: 22 questions ([questions.yml](eval/questions.yml)), four refusals, model not run. Python, numpy, scipy, pandas, matplotlib. MIT license.
