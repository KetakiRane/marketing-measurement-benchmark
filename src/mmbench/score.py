"""Score the three methods against the answer key.

Primary metric, declared before looking at a fit: WAPE on the five
channels' three-year incremental contribution.

    WAPE = sum |estimate - truth| / sum |truth|

A channel a method does not estimate counts as zero. That penalises the
geo test for covering one channel, which is the right portfolio question:
a buyer who needs all five budgets cannot treat silence as a small error.

The geo test also has its own estimand, the sales removed inside the
holdout window. That error is reported beside the portfolio WAPE and is
not folded into it. The post-window adstock tail is reported separately,
because the window estimate does not try to catch it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from mmbench.channels import CHANNELS


def wape(estimate: dict[str, float], truth: dict[str, float], channels=CHANNELS) -> float:
    numerator = 0.0
    denominator = 0.0
    for channel in channels:
        true_value = float(truth[channel])
        estimated = float(estimate.get(channel, 0.0))
        numerator += abs(estimated - true_value)
        denominator += abs(true_value)
    if denominator == 0:
        raise ZeroDivisionError("true contributions sum to zero")
    return numerator / denominator


def load_truth(answer_dir: Path, test_start: str, test_end: str) -> dict:
    components = pd.read_csv(answer_dir / "components.csv")
    totals = components.groupby("component")["amount"].sum().to_dict()
    truth = {channel: float(totals[channel]) for channel in CHANNELS}
    effect = pd.read_csv(answer_dir / "experiment_effect.csv")
    effect["week"] = pd.to_datetime(effect["week"])
    start = pd.Timestamp(test_start)
    end = pd.Timestamp(test_end)
    window = effect[(effect["week"] >= start) & (effect["week"] <= end)]["effect"].sum()
    tail = effect[effect["week"] > end]["effect"].sum()
    pre = effect[effect["week"] < start]["effect"].sum()
    parameters = json.loads((answer_dir / "parameters.json").read_text(encoding="utf-8"))
    return {
        "contribution": truth,
        "baseline": float(totals["baseline"]),
        "noise": float(totals["noise"]),
        "sales": float(sum(totals.values())),
        "window_effect": float(window),
        "tail_effect": float(tail),
        "pre_effect": float(pre),
        "parameters": parameters["channels"],
        "test_channel": parameters["test_channel"],
    }


def percent_errors(estimate: dict[str, float], truth: dict[str, float]) -> dict[str, float | None]:
    out: dict[str, float | None] = {}
    for channel in CHANNELS:
        if channel not in estimate:
            out[channel] = None
            continue
        true_value = truth[channel]
        out[channel] = None if true_value == 0 else (estimate[channel] - true_value) / true_value
    return out


def worst_channel(errors: dict[str, float | None]) -> dict:
    ranked = [(channel, error) for channel, error in errors.items() if error is not None]
    channel, error = max(ranked, key=lambda item: abs(item[1]))
    return {"channel": channel, "pct_error": error}


def build_scorecard(truth: dict, attribution: dict, geo: dict, mmm: dict) -> dict:
    estimates = {
        "attribution": attribution["channel_contributions"],
        "mmm": mmm["channel_contributions"],
        "geo": geo["channel_contributions"],
    }
    wapes = {
        name: wape(estimate, truth["contribution"])
        for name, estimate in estimates.items()
    }
    winner = min(wapes, key=wapes.get)
    window_error = None
    if truth["window_effect"] != 0:
        window_error = (geo["window_estimate"] - truth["window_effect"]) / truth["window_effect"]
    return {
        "true_contribution": truth["contribution"],
        "baseline": truth["baseline"],
        "noise": truth["noise"],
        "sales": truth["sales"],
        "estimates": estimates,
        "wape": wapes,
        "winner": winner,
        "percent_error": {name: percent_errors(est, truth["contribution"]) for name, est in estimates.items()},
        "worst": {
            "attribution": worst_channel(percent_errors(estimates["attribution"], truth["contribution"])),
            "mmm": worst_channel(percent_errors(estimates["mmm"], truth["contribution"])),
        },
        "unattributed": attribution.get("unattributed", 0.0),
        "mmm_r2": mmm.get("r2"),
        "mmm_spec": mmm.get("spec"),
        "true_spec": {
            channel: {
                "decay": spec["decay"],
                "slope": spec["slope"],
                "half_sat": spec["half_sat"],
                "beta": spec["beta"],
            }
            for channel, spec in truth["parameters"].items()
        },
        "geo_test": {
            "channel": geo["channel"],
            "test_start": geo["test_start"],
            "test_end": geo["test_end"],
            "window_true": truth["window_effect"],
            "window_estimate": geo["window_estimate"],
            "window_pct_error": window_error,
            "tail_true": truth["tail_effect"],
            "pre_effect": truth["pre_effect"],
            "mde_80": geo["mde_80"],
            "prior_effect": geo["prior_effect"],
            "prior_roi": geo["prior_roi"],
            "powered_on_prior": geo["powered_on_prior"],
            "true_exceeds_mde": abs(truth["window_effect"]) >= geo["mde_80"],
            "withheld_spend": geo["withheld_spend"],
            "extrapolated_full": geo["extrapolated_full_period"],
            "power_table": geo["power_table"],
            "n_treatment": geo["n_treatment"],
            "n_control": geo["n_control"],
        },
    }
