"""Dagster assets for one reproduce run. Files are the asset outputs."""

from __future__ import annotations

import json

import pandas as pd
from dagster import Definitions, asset

from mmbench.attribution import estimate as estimate_attribution
from mmbench.chart import write_chart
from mmbench.findings import write_findings
from mmbench.generate import generate
from mmbench.geo import estimate as estimate_geo
from mmbench.mmm import fit as fit_mmm
from mmbench.paths import ANSWER_KEY, DATA, EVAL, FINDINGS, OBSERVED
from mmbench.runtime_probe import probe
from mmbench.score import build_scorecard, load_truth
from mmbench.semantic import load_semantic
from mmbench.text2sql import run_eval, write_results
from mmbench.warehouse import dbt_build, dbt_docs, load_frames


@asset
def synthetic_panel() -> str:
    generate()
    return str(DATA)


@asset
def warehouse_tables(synthetic_panel: str) -> str:
    db_path = dbt_build(DATA)
    dbt_docs(DATA)
    return str(db_path)


@asset
def semantic_layer(warehouse_tables: str) -> str:
    del warehouse_tables
    summary = load_semantic()
    return json.dumps(summary)


@asset
def attribution_estimate(warehouse_tables: str) -> dict:
    frames = load_frames(warehouse_tables)
    return estimate_attribution(frames["journeys"])


@asset
def geo_estimate(warehouse_tables: str) -> dict:
    frames = load_frames(warehouse_tables)
    return estimate_geo(frames["geo_sales"], frames["geo_spend"], frames["experiment"])


@asset
def mmm_estimate(warehouse_tables: str) -> dict:
    frames = load_frames(warehouse_tables)
    return fit_mmm(frames["weekly_channel"], frames["weekly_sales"])


@asset
def text_to_sql_eval(synthetic_panel: str, semantic_layer: str) -> dict:
    del synthetic_panel, semantic_layer
    result = run_eval(DATA)
    write_results(result, EVAL / "results.json")
    return result


@asset
def scorecard(
    attribution_estimate: dict,
    geo_estimate: dict,
    mmm_estimate: dict,
    text_to_sql_eval: dict,
) -> dict:
    truth = load_truth(ANSWER_KEY, geo_estimate["test_start"], geo_estimate["test_end"])
    card = build_scorecard(truth, attribution_estimate, geo_estimate, mmm_estimate)
    spend = pd.read_csv(OBSERVED / "spend.csv")
    totals = spend.groupby("channel")["spend"].sum().to_dict()
    card["true_spend"] = {channel: float(totals[channel]) for channel in card["true_contribution"]}
    card["true_roi"] = {
        channel: card["true_contribution"][channel] / card["true_spend"][channel]
        for channel in card["true_contribution"]
        if card["true_spend"][channel]
    }
    environment = probe()
    write_chart(card, FINDINGS / "method_error.png")
    write_findings(card, FINDINGS / "FINDINGS.md", environment, text_to_sql_eval)
    return {"winner": card["winner"], "wape": card["wape"]}


defs = Definitions(
    assets=[
        synthetic_panel,
        warehouse_tables,
        semantic_layer,
        attribution_estimate,
        geo_estimate,
        mmm_estimate,
        text_to_sql_eval,
        scorecard,
    ]
)
