"""Hill-adstock media mix model with the priors in mmm_priors.

Meridian is the model this project would rather run. It is not imported
here. If Meridian, Robyn, or GeoLift is available the runtime probe says
so; the number in the scorecard comes from this fitter, which runs on
numpy and scipy only.

Coordinate descent picks decay, slope, and half-saturation inside the
prior bounds. Coefficients are non-negative least squares, with a weak
pull of average contribution toward the prior ROI.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import nnls

from mmbench.channels import CHANNELS
from mmbench.mmm_priors import (
    HALF_SAT_MULTIPLIERS,
    N_SWEEPS,
    PRIOR_ROI,
    PSEUDO_WEEKS,
    SLOPES,
    decay_grid,
)


def hill_series(spend: np.ndarray, decay: float, slope: float, half_sat: float) -> np.ndarray:
    out = np.empty(len(spend), dtype=float)
    stock = 0.0
    for t, dollars in enumerate(spend):
        stock = float(dollars) + decay * stock
        if stock <= 0.0 or half_sat <= 0.0:
            out[t] = 0.0
        else:
            powered = stock ** slope
            out[t] = powered / (powered + half_sat ** slope)
    return out


def adstock_median(spend: np.ndarray, decay: float) -> float:
    stock = 0.0
    positive = []
    for dollars in spend:
        stock = float(dollars) + decay * stock
        if dollars > 0 and stock > 0:
            positive.append(stock)
    if not positive:
        return 1.0
    return float(np.median(positive))


def control_matrix(dates) -> np.ndarray:
    n = len(dates)
    trend = np.arange(n, dtype=float) / max(n - 1, 1)
    week_of_year = np.array([pd.Timestamp(day).isocalendar().week for day in dates], dtype=float)
    angle = 2 * np.pi * week_of_year / 52.0
    ones = np.ones(n)
    return np.column_stack(
        [ones, trend, np.sin(angle), np.cos(angle), np.sin(2 * angle), np.cos(2 * angle)]
    )


def _fit_betas(media: np.ndarray, controls: np.ndarray, sales: np.ndarray, spend: np.ndarray):
    """Non-negative media betas. Controls may be negative. Weak ROI pull."""
    n, n_media = media.shape
    n_controls = controls.shape[1]
    design = np.column_stack([media, controls, -controls])
    target = sales.astype(float).copy()
    extra_rows = []
    extra_target = []
    for j in range(n_media):
        mean_hill = float(media[:, j].mean())
        mean_spend = float(spend[:, j].mean())
        row = np.zeros(design.shape[1])
        row[j] = PSEUDO_WEEKS * max(mean_hill, 1e-8)
        extra_rows.append(row)
        extra_target.append(PSEUDO_WEEKS * PRIOR_ROI[CHANNELS[j]] * mean_spend)
    design_aug = np.vstack([design, np.vstack(extra_rows)])
    target_aug = np.concatenate([target, np.array(extra_target, dtype=float)])
    coef, _ = nnls(design_aug, target_aug)
    beta = coef[:n_media]
    control_coef = coef[n_media : n_media + n_controls] - coef[n_media + n_controls :]
    fitted = media @ beta + controls @ control_coef
    data_sse = float(np.sum((sales - fitted) ** 2))
    aug_sse = float(np.sum((target_aug - design_aug @ coef) ** 2))
    ss_tot = float(np.sum((sales - sales.mean()) ** 2))
    r2 = 1.0 - data_sse / ss_tot if ss_tot > 0 else 0.0
    return beta, data_sse, aug_sse, r2, fitted


def fit(weekly_spend: pd.DataFrame, weekly_sales: pd.DataFrame) -> dict:
    spend_frame = weekly_spend.copy()
    sales_frame = weekly_sales.copy()
    spend_frame["week"] = pd.to_datetime(spend_frame["week"])
    sales_frame["week"] = pd.to_datetime(sales_frame["week"])
    weeks = sorted(sales_frame["week"].unique())
    sales = (
        sales_frame.groupby("week")["sales"].sum().reindex(weeks).to_numpy(dtype=float)
    )
    spend = {}
    for channel in CHANNELS:
        series = (
            spend_frame.loc[spend_frame["channel"] == channel]
            .groupby("week")["spend"]
            .sum()
            .reindex(weeks)
            .fillna(0.0)
        )
        spend[channel] = series.to_numpy(dtype=float)
    spend_matrix = np.column_stack([spend[channel] for channel in CHANNELS])
    controls = control_matrix(weeks)

    spec = {}
    for channel in CHANNELS:
        decay = decay_grid(channel)[len(decay_grid(channel)) // 2]
        median = adstock_median(spend[channel], decay)
        spec[channel] = {"decay": decay, "slope": 1.2, "half_sat": median}

    def media_from(spec_now) -> np.ndarray:
        columns = [
            hill_series(spend[channel], spec_now[channel]["decay"], spec_now[channel]["slope"], spec_now[channel]["half_sat"])
            for channel in CHANNELS
        ]
        return np.column_stack(columns)

    best_pack = None
    for _ in range(N_SWEEPS):
        for index, channel in enumerate(CHANNELS):
            best = None
            for decay in decay_grid(channel):
                median = adstock_median(spend[channel], decay)
                for slope in SLOPES:
                    for multiplier in HALF_SAT_MULTIPLIERS:
                        spec[channel] = {
                            "decay": decay,
                            "slope": slope,
                            "half_sat": median * multiplier,
                        }
                        beta, data_sse, aug_sse, r2, fitted = _fit_betas(
                            media_from(spec), controls, sales, spend_matrix
                        )
                        if best is None or aug_sse < best[0]:
                            best = (aug_sse, dict(spec[channel]), beta, data_sse, r2, fitted)
            spec[channel] = best[1]
            best_pack = best
    assert best_pack is not None

    media = media_from(spec)
    beta, data_sse, aug_sse, r2, fitted = _fit_betas(media, controls, sales, spend_matrix)
    contributions = {
        channel: float((beta[index] * media[:, index]).sum())
        for index, channel in enumerate(CHANNELS)
    }
    return {
        "method": "mmm",
        "channel_contributions": contributions,
        "spec": {
            channel: {
                "decay": spec[channel]["decay"],
                "slope": spec[channel]["slope"],
                "half_sat": spec[channel]["half_sat"],
                "beta": float(beta[index]),
            }
            for index, channel in enumerate(CHANNELS)
        },
        "r2": r2,
        "data_sse": data_sse,
        "augmented_sse": aug_sse,
    }
