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

Sales were $132,534,934. Baseline was $82,874,242. The score uses incremental contribution. It leaves baseline out.

The full table is in [findings/FINDINGS.md](findings/FINDINGS.md).

## How far each method missed

![Percent miss versus true 3-year incremental contribution](findings/method_error.png)

A positive bar means the method gave that channel too much credit. The geo bar is only on paid social. It is the full three-year read. The 5.4% figure is the window error, and it is not drawn on this chart. A channel with no geo bar counts as zero in the portfolio WAPE.

Attribution’s largest miss is paid search. It is high by 265.2% ($80,238,201 against $21,973,027). It is low on CTV by 83.2% ($1,584,877 against $9,448,620). Last-click attribution reports tracked revenue. That total includes baseline. Upper-funnel ads are the ones a person sees before the last click. The logs often put search last on orders that really started with upper-funnel ads.

R² is the share of weekly sales movement the model tracks. The mix model fits weekly sales at R² 0.997. It still splits the credit wrong. Its largest miss is paid search, high by 37.8% ($30,272,035 against $21,973,027). Email is low by 21.8% ($4,504,512 against $5,760,221). Seasonality is the regular holiday lift in sales and spend. Search spend rises in the holiday. Seasonality and search trade credit. Priors are the ranges chosen before the fit. The priors were not refit after this result.

The geo test’s own target is paid social sales removed from 2024-04-22 through 2024-06-10. A difference-in-differences estimate compares the change in test districts with the change in control districts. It missed by 5.4% ($65,165 against $68,898). Another $4,430 of effect arrived after the window, while the ads were still wearing off. The test does not count that tail. The design was powered. The smallest effect it was built to detect, at 80% power, was $7,648. The planning effect was $72,263. Stretching the window return across three years of paid social spend lands 15.3% low ($8,325,359 against $9,834,758). Scoring the other four channels as zero is what pushes the portfolio WAPE to 83.2%.

## How the data was built

The panel is made up. There are forty districts, five channels, and 156 Mondays. Each district’s spend is an exact split of the national budget. Sales are baseline, plus a small noise term, plus one contribution per channel. Those parts sum to sales. A dbt test and a pytest both check that on the files.

Adstock is the leftover effect of past spend on this week’s sales. Saturation means extra spend adds less sales once a channel is near its ceiling. A Hill curve is the bent shape that shows saturation. The formulas are `A_t = spend_t + decay * A_{t-1}`, then `beta * A^s / (A^s + k^s)`. Half-saturation is the spend where the response is halfway to its ceiling. Decay, slope, half-saturation, and the ceiling are in [src/mmbench/dgp_params.py](src/mmbench/dgp_params.py). A run writes them, and the dollars, to `data/answer_key/`. The methods never read that folder.

The ad platform’s converting paths are a separate tracking model. Orders whose true source is CTV are usually logged with paid search last. Attribution sees the paths only.

A holdout is a test that sets one channel’s spend to zero in some places. The holdout sets paid social spend to zero in 10 of 40 districts. Two districts come from each size group. The holdout lasts eight weeks, starting 2024-04-22. The answer key stores the contribution that holdout removed. It includes the short tail after spend comes back.

## Run

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]" && python -m mmbench
```

That is the one command. `python -m mmbench` builds the panel, builds the DuckDB warehouse, runs the three methods, writes the chart, and rewrites the findings note. `pytest` checks that the parts sum to sales. It checks that the methods do not import the answer key. It checks the geo and attribution estimators, and the text-to-SQL harness. You do not need a paid account. DuckDB is the path that runs.

## Stack

Python, numpy, scipy, and pandas. The chart is matplotlib.

dbt 1.12 builds on DuckDB. The profile in [dbt/profiles.yml](dbt/profiles.yml) is the one the run command uses. [dbt/profiles.snowflake.example.yml](dbt/profiles.snowflake.example.yml) is not read. Staging SQL uses DuckDB `read_csv_auto`. You do not need a warehouse account. `dbt build` runs the identity test. `dbt docs generate` writes the catalog.

The semantic layer is MetricFlow’s model in [dbt/models/semantic/_semantic.yml](dbt/models/semantic/_semantic.yml). The metrics are `media_spend`, `media_clicks`, `media_impressions`, and `revenue`. dbt checks `semantic_manifest.json`. Revenue includes baseline, so it is total sales. Incremental contribution is not defined there. The text-to-SQL eval answers those metrics as SQL on the marts. MetricFlowEngine is installed with dbt. It is not the query runner.

Dagster runs the steps as assets. The assets are the panel, the warehouse, the semantic layer, the three estimates, the eval, and the scorecard.

The mix model is geometric adstock and a Hill curve. Coordinate descent fits one setting at a time. It is fit that way, inside the priors in [src/mmbench/mmm_priors.py](src/mmbench/mmm_priors.py). Those bounds are planning beliefs. Search fades inside a week. CTV is allowed to last a long time. Half-saturation sits near observed spend. A 12-week pull moves the fit toward round ROIs. The priors were not taken from the answer key. Meridian is not installed. R is not installed, so Robyn and GeoLift were not run. The scored mix model is the one that does run.

Text-to-SQL has 22 questions in [eval/questions.yml](eval/questions.yml). Four of them are refusals. The layer has no incremental contribution, no profit, and no answer-key beta. The harness scores each answer against gold SQL. Failure labels are `wrong_filter`, `wrong_time_window`, `wrong_grain`, `wrong_metric`, `hallucinated_column`, `unavailable_metric`, `execution_error`, `false_refusal`, and `no_sql`. No local model was installed. The model call was not run. Accuracy was not measured. No paid API was called.

MIT license.
