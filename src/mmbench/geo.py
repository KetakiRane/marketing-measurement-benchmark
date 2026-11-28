"""Difference-in-differences on a known geo holdout, plus a power calculation.

The design (which districts, which channel, which weeks) is observed, because
the experimenter chose it. The sales effect is not observed. District size
weights are treated as population, which a real test would know.

The estimand is the sales removed during the test window. The power
calculation uses only the pre-period and a planning ROI. It does not use the
realized lift.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

# Planning ROIs for the power calculation only. Round numbers a buyer might
# write down before the test: search is efficient, email is cheap, display is
# weak. They are not estimates, and they are not used in the DiD.
PRIOR_ROI = {
    "paid_search": 3.5,
    "paid_social": 1.8,
    "display": 1.2,
    "ctv": 1.4,
    "email": 8.0,
}
ALPHA = 0.05
POWER = 0.80


def _as_date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series).dt.date


def estimate(sales: pd.DataFrame, spend: pd.DataFrame, design: pd.DataFrame) -> dict:
    design = design.copy()
    sales = sales.copy()
    spend = spend.copy()
    sales["week"] = _as_date(sales["week"])
    spend["week"] = _as_date(spend["week"])
    design["test_start"] = _as_date(design["test_start"])
    design["test_end"] = _as_date(design["test_end"])

    channel = str(design["channel"].iloc[0])
    start = design["test_start"].iloc[0]
    end = design["test_end"].iloc[0]
    treat = set(design.loc[design["assignment"] == "treatment", "geo_id"])
    control = set(design.loc[design["assignment"] == "control", "geo_id"])
    treat_weight = float(design.loc[design["assignment"] == "treatment", "weight"].sum())
    control_weight = float(design.loc[design["assignment"] == "control", "weight"].sum())
    if treat_weight <= 0 or control_weight <= 0:
        raise ValueError("design weights must be positive on both sides")

    weekly_sales = sales.groupby(["week", "geo_id"], as_index=False)["sales"].sum()
    t_sales = (
        weekly_sales[weekly_sales["geo_id"].isin(treat)].groupby("week")["sales"].sum().sort_index()
    )
    c_sales = (
        weekly_sales[weekly_sales["geo_id"].isin(control)].groupby("week")["sales"].sum().sort_index()
    )
    weeks = sorted(set(t_sales.index) & set(c_sales.index))
    pre = [week for week in weeks if week < start]
    post = [week for week in weeks if start <= week <= end]
    if len(pre) < 8 or len(post) < 1:
        raise ValueError("geo design needs a pre-period and a test window")

    t_pre = np.array([t_sales[week] for week in pre], dtype=float)
    c_pre = np.array([c_sales[week] for week in pre], dtype=float)
    t_post = np.array([t_sales[week] for week in post], dtype=float)
    c_post = np.array([c_sales[week] for week in post], dtype=float)
    ratio = float(t_pre.mean() / c_pre.mean())
    lift = float((t_post - ratio * c_post).sum())
    removed = -lift

    residual = t_pre - ratio * c_pre
    sigma = float(residual.std(ddof=1))
    se_total = sigma * np.sqrt(len(post))
    z_alpha = float(stats.norm.ppf(1 - ALPHA / 2))
    z_power = float(stats.norm.ppf(POWER))
    mde = (z_alpha + z_power) * se_total

    channel_spend = spend[spend["channel"] == channel]
    withheld = _withheld_spend(channel_spend, treat, control, post, treat_weight, control_weight)
    prior_effect = PRIOR_ROI[channel] * withheld
    total_spend = float(channel_spend["spend"].sum())
    extrapolated = 0.0 if withheld <= 0 else (removed / withheld) * total_spend

    power_table = _power_table(
        spend, treat, post, treat_weight, mde
    )

    return {
        "method": "geo",
        "channel": channel,
        "test_start": start.isoformat(),
        "test_end": end.isoformat(),
        "window_estimate": removed,
        "withheld_spend": withheld,
        "extrapolated_full_period": extrapolated,
        "channel_contributions": {channel: extrapolated},
        "mde_80": mde,
        "prior_roi": PRIOR_ROI[channel],
        "prior_effect": prior_effect,
        "powered_on_prior": bool(prior_effect >= mde),
        "n_pre": len(pre),
        "n_post": len(post),
        "n_treatment": len(treat),
        "n_control": len(control),
        "power_table": power_table,
    }


def _withheld_spend(spend, treat, control, post, treat_weight, control_weight) -> float:
    """Spend the test districts would have kept, scaled from the control districts."""
    window = spend[spend["week"].isin(post)]
    control_spend = float(window[window["geo_id"].isin(control)]["spend"].sum())
    return control_spend / control_weight * treat_weight


def _power_table(spend, treat, post, treat_weight, mde) -> list[dict]:
    """Same design, other channels: would the planning effect clear the MDE?

    This does not run those tests. It only asks whether the buyer's prior,
    times the spend sitting in the treatment districts that week, is larger
    than the sales noise.
    """
    rows = []
    window = spend[spend["week"].isin(post) & spend["geo_id"].isin(treat)]
    for channel, prior in PRIOR_ROI.items():
        sitting = float(window.loc[window["channel"] == channel, "spend"].sum())
        # For the channel that was actually held out, treatment spend is zero.
        # Scale is then not available here; the caller reports that channel
        # from the control-scaled withheld spend. Skip zeros.
        effect = prior * sitting
        rows.append(
            {
                "channel": channel,
                "treatment_spend_in_window": sitting,
                "prior_effect": effect,
                "mde_80": mde,
                "powered_on_prior": bool(sitting > 0 and effect >= mde),
            }
        )
    return rows
