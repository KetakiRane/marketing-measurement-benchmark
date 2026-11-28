"""Write the short findings note from the scorecard. Numbers are not typed by hand."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from mmbench.channels import CHANNELS

METHOD_NAME = {
    "attribution": "Attribution",
    "mmm": "The media mix model",
    "geo": "The geo test",
}


def _plain(value):
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def signed_pct(value: float) -> str:
    return f"{value * 100:+.1f}%"


def _direction(error: float) -> str:
    if error > 0.02:
        return "over"
    if error < -0.02:
        return "under"
    return "within 2% of"


def write_findings(card: dict, path: Path, environment: dict, text2sql: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    winner = card["winner"]
    others = " ".join(
        f"{METHOD_NAME[name]} is {pct(card['wape'][name])}."
        for name in ("attribution", "mmm", "geo")
        if name != winner
    )
    lines = [
        "# Findings",
        "",
        "WAPE is the sum of absolute dollar errors divided by total true incremental contribution. Incremental contribution is the sales the ads added above baseline. Baseline is the sales that would have happened with no ads. A channel a method does not estimate counts as zero. Lower is closer.",
        "",
        "A media mix model splits sales credit across ad channels from how spend moved over time. Attribution gives each sale to the last ad click before the order. A geo test turns a channel off in some places and compares sales with places that kept it.",
        "",
        f"{METHOD_NAME[winner]} is closest, at WAPE {pct(card['wape'][winner])}. {others}",
        "",
        _failure_paragraphs(card),
        "",
        _table(card),
        "",
        _geo_paragraph(card["geo_test"], card["true_contribution"]),
        "",
        _mmm_paragraph(card),
        "",
        _text2sql_paragraph(text2sql),
        "",
        _environment_paragraph(environment),
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    summary_path = path.parent / "summary.json"
    payload = {
        "winner": winner,
        "wape": card["wape"],
        "true_contribution": card["true_contribution"],
        "true_spend": card.get("true_spend", {}),
        "true_roi": card.get("true_roi", {}),
        "estimates": card["estimates"],
        "percent_error": card["percent_error"],
        "sales": card["sales"],
        "baseline": card["baseline"],
        "noise": card["noise"],
        "geo_test": card["geo_test"],
        "mmm_r2": card["mmm_r2"],
        "unattributed": card["unattributed"],
        "text2sql": {
            "model_run": text2sql.get("model_run"),
            "accuracy": text2sql.get("accuracy"),
            "n_questions": text2sql.get("n_questions"),
            "reason": text2sql.get("reason"),
        },
        "environment": environment,
    }
    summary_path.write_text(json.dumps(_plain(payload), indent=2) + "\n", encoding="utf-8")


def _failure_paragraphs(card: dict) -> str:
    parts = []
    for method in ("attribution", "mmm"):
        worst = card["worst"][method]
        channel = worst["channel"]
        error = worst["pct_error"]
        true_value = card["true_contribution"][channel]
        estimate = card["estimates"][method][channel]
        parts.append(
            f"{METHOD_NAME[method]}'s largest miss is {channel}, "
            f"{_direction(error)} by {signed_pct(error)} "
            f"({money(estimate)} against {money(true_value)} true)."
        )
    geo = card["geo_test"]
    window_error = geo["window_pct_error"]
    parts.append(
        "A holdout is a test that sets one channel's spend to zero in some places. "
        "An estimand is the quantity the test is built to measure. "
        f"On the holdout's own estimand, the geo test is {signed_pct(window_error)} "
        f"({money(geo['window_estimate'])} against {money(geo['window_true'])} of "
        f"{geo['channel']} sales actually removed during the window)."
    )
    return " ".join(parts)


def _table(card: dict) -> str:
    header = (
        "ROI is contribution divided by spend. "
        "A read-through applies the window return to that channel's full spend.\n\n"
        "| Channel | True contribution | True spend | True ROI | Attribution | MMM | Geo read-through |"
    )
    rule = "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"
    rows = [header, rule]
    spend = card.get("true_spend", {})
    roi = card.get("true_roi", {})
    for channel in CHANNELS:
        true_value = card["true_contribution"][channel]
        geo_value = card["estimates"]["geo"].get(channel)
        geo_cell = "—" if geo_value is None else money(geo_value)
        rows.append(
            "| {channel} | {true} | {spend} | {roi} | {attr} | {mmm} | {geo} |".format(
                channel=channel,
                true=money(true_value),
                spend=money(spend.get(channel, 0.0)),
                roi=f"{roi.get(channel, 0.0):.2f}",
                attr=money(card["estimates"]["attribution"][channel]),
                mmm=money(card["estimates"]["mmm"][channel]),
                geo=geo_cell,
            )
        )
    rows.append("")
    rows.append(
        f"Sales were {money(card['sales'])}, of which baseline was {money(card['baseline'])} "
        f"and the noise term was {money(card['noise'])}. "
        f"Attribution left {money(card['unattributed'])} on direct paths with no channel."
    )
    return "\n".join(rows)


def _geo_paragraph(geo: dict, true_contribution: dict) -> str:
    powered = "was powered" if geo["powered_on_prior"] else "was not powered"
    clears = "above" if geo["true_exceeds_mde"] else "below"
    others = []
    for row in geo["power_table"]:
        if row["channel"] == geo["channel"]:
            continue
        if row["treatment_spend_in_window"] <= 0:
            continue
        state = "would clear" if row["powered_on_prior"] else "would not clear"
        others.append(
            f"{row['channel']} {state} it on a prior effect of {money(row['prior_effect'])}"
        )
    other_sentence = ""
    if others:
        other_sentence = (
            " The same districts, weeks, and sales noise, applied as a planning check to the channels that were not held out: "
            + "; ".join(others)
            + "."
        )
    return (
        f"Geo holdout on {geo['channel']}, {geo['test_start']} through {geo['test_end']}, "
        f"{geo['n_treatment']} treatment districts. "
        f"MDE is the smallest effect the test was built to detect. "
        f"The 80% MDE on the window total is {money(geo['mde_80'])}. "
        f"The planning effect, prior ROI {geo['prior_roi']:.1f} times withheld spend {money(geo['withheld_spend'])}, "
        f"is {money(geo['prior_effect'])}, so the design {powered} on that prior. "
        f"The true window effect is {clears} that MDE. "
        f"Adstock is the leftover effect of past spend on later sales. "
        f"After the window, another {money(geo['tail_true'])} of contribution was still missing while adstock rebuilt. "
        f"The test does not count that tail. "
        f"Reading the window ROI across all three years of {geo['channel']} spend produces "
        f"{money(geo['extrapolated_full'])}, "
        f"{signed_pct((geo['extrapolated_full'] - true_contribution[geo['channel']]) / true_contribution[geo['channel']])} "
        f"versus that channel's true three-year contribution. "
        f"The rest of the geo WAPE is the four channels scored as zero."
        + other_sentence
    )


def _mmm_paragraph(card: dict) -> str:
    worst = card["worst"]["mmm"]["channel"]
    fitted = card["mmm_spec"][worst]
    truth = card["true_spec"][worst]
    return (
        "Priors are the ranges chosen before the fit. "
        "Saturation means extra spend adds less sales near the ceiling. "
        "A Hill curve is the bent shape of that response. "
        "Coordinate descent fits one setting at a time. "
        f"The mix model is geometric adstock and a Hill curve, fit by coordinate descent inside the priors in `src/mmbench/mmm_priors.py`. "
        "R² is the share of weekly sales movement the fit tracks. "
        f"In-sample R² on weekly sales is {card['mmm_r2']:.3f}. "
        "Half-saturation is the spend where the response is halfway to its ceiling. "
        f"On {worst}, the fit chose decay {fitted['decay']:.2f}, slope {fitted['slope']:.1f}, and half-saturation {money(fitted['half_sat'])}; "
        f"the generator used decay {truth['decay']:.2f}, slope {truth['slope']:.2f}, and half-saturation {money(truth['half_sat'])}. "
        f"Priors were not updated after seeing these numbers."
    )


def _text2sql_paragraph(text2sql: dict) -> str:
    n = text2sql.get("n_questions", 0)
    if not text2sql.get("model_run"):
        reason = text2sql.get("reason") or "No local model was available."
        return (
            f"Text-to-SQL: the eval has {n} questions over the semantic layer's metrics (spend, clicks, sales, district, week). "
            f"The model call was not run. {reason} Accuracy was not measured."
        )
    accuracy = text2sql.get("accuracy")
    taxonomy = text2sql.get("taxonomy") or {}
    breakdown = ", ".join(f"{name} {count}" for name, count in sorted(taxonomy.items())) or "none"
    return (
        f"Text-to-SQL accuracy on {n} questions was {accuracy:.1%}. "
        f"Failure counts: {breakdown}."
    )


def _environment_paragraph(environment: dict) -> str:
    return (
        "What ran here: "
        f"Python {environment.get('python', 'unknown')}, "
        f"dbt {environment.get('dbt', 'unknown')}, "
        f"Dagster {environment.get('dagster', 'unknown')}, "
        f"DuckDB {environment.get('duckdb', 'unknown')}. "
        f"MetricFlow query: {environment.get('metricflow', 'not run')}. "
        f"Meridian: {environment.get('meridian', 'not run')}. "
        f"R / Robyn / GeoLift: {environment.get('r', 'not installed')}."
    )
