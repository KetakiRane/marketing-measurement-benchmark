# marketing-measurement-benchmark

## Finding

The media mix model is closest on the five-channel book. WAPE, the sum of absolute dollar errors divided by the sum of true incremental contribution, is **22.0%**. Attribution is **146.3%**. The geo test is **83.2%**, and almost all of that is the four channels it never estimates. On the paid-social holdout window the geo test actually targets, the miss is **5.4%**.

True incremental contribution over 156 weeks, from 2022-01-03 through 2024-12-23:

| Channel | Contribution | Spend | ROI |
| --- | ---: | ---: | ---: |
| paid_search | $21,973,027 | $7,568,246 | 2.90 |
| paid_social | $9,834,758 | $5,128,993 | 1.92 |
| display | $2,619,600 | $3,093,545 | 0.85 |
| ctv | $9,448,620 | $6,018,834 | 1.57 |
| email | $5,760,221 | $750,514 | 7.68 |

Sales were $132,534,934. Baseline was $82,874,242. Media, not baseline, is what the score uses.

The short note with the full table is [findings/FINDINGS.md](findings/FINDINGS.md).

## How far each method missed

![Percent miss versus true 3-year incremental contribution](findings/method_error.png)

Positive is over-credited. The geo bar is only on paid social, and it is the full-period read-through, not the 5.4% window error. Channels without a geo bar are scored as zero in the portfolio WAPE.

Attribution's largest miss is paid search, over by 265.2% ($80,238,201 against $21,973,027). It under-credits CTV by 83.2% ($1,584,877 against $9,448,620). Last non-direct click reports tracked revenue, baseline included, and the platform logs search as the last click on upper-funnel orders.

The mix model fits weekly sales at R² 0.997 and still splits the credit wrong. Its largest miss is paid search, over by 37.8% ($30,272,035 against $21,973,027). Email is under by 21.8% ($4,504,512 against $5,760,221). Search spend rises with the holiday, so seasonality and search trade credit. The priors were not refit after this result.

On the estimand the geo test actually targets, paid social sales removed during 2024-04-22 through 2024-06-10, the difference-in-differences estimate missed by 5.4% ($65,165 against $68,898). Another $4,430 of effect arrived after the window, while adstock rebuilt, and the test does not count it. The design was powered: the 80% MDE was $7,648 and the planning effect was $72,263. Stretching the window ROI across three years of paid social spend lands 15.3% low ($8,325,359 against $9,834,758). Silence on the other four channels is what pushes the portfolio WAPE to 83.2%.

## How the data was built

The panel is invented. Forty districts, five channels, 156 Mondays. Each district's spend is an exact split of the national budget. Sales in cents are baseline, plus a small noise term, plus one contribution per channel. The contributions sum to sales. A dbt test and a pytest both check that identity on the files.

A channel's contribution is a Hill curve on geometric adstock: `A_t = spend_t + decay * A_{t-1}`, then `beta * A^s / (A^s + k^s)`. Decay, slope, half-saturation, and the saturation ceiling are in [src/mmbench/dgp_params.py](src/mmbench/dgp_params.py). A run writes them, and the resulting dollars, to `data/answer_key/`. The methods never read that folder.

The ad platform's converting paths are a separate tracking model. Orders whose true source is CTV are usually logged with paid search last. Attribution sees the paths only.

The holdout sets paid social spend to zero in 10 of 40 districts, two from each size stratum, for the eight weeks starting 2024-04-22. The answer key stores the contribution that holdout removed, including the short tail after spend returns.

## Run

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]" && python -m mmbench
```

`python -m mmbench` generates the panel, builds the DuckDB warehouse, runs the three methods, writes the chart, and rewrites the findings note. `pytest` checks the identity, that the methods do not import the answer key, the geo and attribution estimators, and the text-to-SQL harness. Reproducing does not need a paid account. DuckDB is the path that runs.

## Stack

Python, numpy, scipy, and pandas. The chart is matplotlib.

dbt 1.12 builds on DuckDB. The profile in [dbt/profiles.yml](dbt/profiles.yml) is the one the reproduce command uses. [dbt/profiles.snowflake.example.yml](dbt/profiles.snowflake.example.yml) is not read. Staging SQL uses DuckDB `read_csv_auto`, so reproducing does not need a warehouse account. `dbt build` runs the identity test. `dbt docs generate` writes the catalog.

The semantic layer is MetricFlow's model: [dbt/models/semantic/_semantic.yml](dbt/models/semantic/_semantic.yml), with `media_spend`, `media_clicks`, `media_impressions`, and `revenue`. dbt validates `semantic_manifest.json`. Revenue includes baseline, so it is not incremental contribution, and that metric is not defined. The text-to-SQL eval answers those metrics as SQL on the marts. MetricFlowEngine is installed with dbt and is not the query runner.

Dagster runs the steps as assets: panel, warehouse, semantic layer, three estimates, the eval, the scorecard.

The mix model is geometric adstock and a Hill curve, fit by coordinate descent inside the priors in [src/mmbench/mmm_priors.py](src/mmbench/mmm_priors.py). Those bounds are planning beliefs (search fades inside a week, CTV is allowed to be long, half-saturation near observed spend, a 12-week pull toward round ROIs). They were not taken from the answer key. Meridian is not installed here. R is not installed, so Robyn and GeoLift were not run. The scored mix model is the one that does run.

Text-to-SQL has 22 questions in [eval/questions.yml](eval/questions.yml), four of them refusals because the layer has no incremental contribution, profit, or answer-key beta. The harness scores execution against gold SQL and labels failures: `wrong_filter`, `wrong_time_window`, `wrong_grain`, `wrong_metric`, `hallucinated_column`, `unavailable_metric`, `execution_error`, `false_refusal`, `no_sql`. No local model was installed. The model call was not run. Accuracy was not measured. No paid API was called.

GitHub Actions runs `python -m mmbench` and `pytest` on Ubuntu. MIT license.
