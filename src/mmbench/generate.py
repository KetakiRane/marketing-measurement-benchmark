"""Build the observed panel and, in a separate folder, the answer key.

Sales in cents equal baseline + noise + the five channel contributions.
That identity is exact by construction and is re-checked on the files written
to disk. District spend is an exact split of the national budget, so a
Hill curve applied at district scale adds back up to the national curve
until the holdout breaks the split.
"""

from __future__ import annotations

import json
import math
from datetime import timedelta
from pathlib import Path

import numpy as np

from mmbench import dgp_params as p
from mmbench import tracking
from mmbench.paths import ANSWER_KEY, OBSERVED

COMPONENTS = p.COMPONENTS


def week_dates() -> list:
    return [p.START + timedelta(weeks=i) for i in range(p.N_WEEKS)]


def to_cents(amount: float) -> int:
    return int(np.round(amount * 100.0))


def cents_to_dollars(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    return f"{sign}{cents // 100}.{cents % 100:02d}"


def allocate_cents(total_cents: int, weights: np.ndarray) -> np.ndarray:
    """Split an integer total across weights. The pieces sum to the total."""
    weights = np.asarray(weights, dtype=float)
    if total_cents == 0:
        return np.zeros(len(weights), dtype=np.int64)
    sign = 1 if total_cents > 0 else -1
    total = abs(int(total_cents))
    raw = total * weights
    floors = np.floor(raw).astype(np.int64)
    short = int(total - int(floors.sum()))
    frac = raw - floors
    if short > 0:
        order = np.argsort(-(frac + weights * 1e-12))
        for i in order[:short]:
            floors[i] += 1
    elif short < 0:
        order = np.argsort(frac + weights * 1e-12)
        for i in order[:-short]:
            floors[i] -= 1
    return sign * floors


def allocate_weighted(total_cents: int, names: list[str], weights: list[int]) -> dict[str, int]:
    weight_sum = sum(weights)
    if weight_sum != 1000:
        raise AssertionError("path weights must sum to 1000")
    if total_cents < 0:
        raise AssertionError("path pool is negative")
    floors = [total_cents * w // 1000 for w in weights]
    short = total_cents - sum(floors)
    remainders = [total_cents * w % 1000 for w in weights]
    order = sorted(range(len(names)), key=lambda i: (remainders[i], -i), reverse=True)
    for i in order[:short]:
        floors[i] += 1
    out: dict[str, int] = {}
    for name, cents in zip(names, floors):
        out[name] = out.get(name, 0) + cents
    return out


def _bump(week_of_year: int) -> float:
    distance = abs(week_of_year - 48)
    distance = min(distance, 52 - distance)
    return math.exp(-(distance * distance) / (2 * 4.0 * 4.0))


def national_spend_dollars(dates, rng: np.random.Generator) -> dict[str, np.ndarray]:
    spend = {channel: np.zeros(p.N_WEEKS) for channel in p.CHANNELS}
    for t, day in enumerate(dates):
        week_of_year = day.isocalendar().week
        bump = _bump(week_of_year)
        growth = 1 + 0.12 * (t / (p.N_WEEKS - 1))
        for channel in p.CHANNELS:
            spec = p.PARAMS[channel]
            noise = float(rng.uniform(0.93, 1.07))
            level = spec["spend_base"] * growth * (1 + spec["q4"] * bump) * noise
            flight = spec["flight"]
            if flight is not None:
                distance = abs(week_of_year - 48)
                distance = min(distance, 52 - distance)
                holiday = distance <= 2
                on = (t % 12) < flight or holiday
                if not on:
                    level = 0.0
            spend[channel][t] = level
    return spend


def hill_contributions(
    spend_cents: np.ndarray,
    weights: np.ndarray,
    decay: float,
    slope: float,
    half_sat: float,
    beta: float,
) -> np.ndarray:
    """Return contribution cents, shape (geo, week).

    half_sat and beta are national. A district with weight w sees w * half_sat
    and w * beta, so proportional spend adds back up to the national Hill curve.
    """
    n_geos, n_weeks = spend_cents.shape
    out = np.zeros((n_geos, n_weeks), dtype=np.int64)
    stock = np.zeros(n_geos, dtype=float)
    for t in range(n_weeks):
        stock = spend_cents[:, t] / 100.0 + decay * stock
        for g in range(n_geos):
            scale = float(weights[g])
            k = half_sat * scale
            ceiling = beta * scale
            x = stock[g]
            if x <= 0.0 or k <= 0.0:
                dollars = 0.0
            else:
                powered = x ** slope
                dollars = ceiling * powered / (powered + k ** slope)
            out[g, t] = to_cents(dollars)
    return out


def baseline_cents(dates, weights: np.ndarray) -> np.ndarray:
    national = np.zeros(p.N_WEEKS, dtype=np.int64)
    for t, day in enumerate(dates):
        week_of_year = day.isocalendar().week
        seasonal = math.cos(2 * math.pi * (week_of_year - p.SEASON_PEAK_WEEK) / 52.0)
        dollars = p.BASELINE_WEEKLY * (1 + p.TREND_PER_WEEK * t) * (1 + p.SEASON_AMP * seasonal)
        national[t] = to_cents(dollars)
    out = np.zeros((p.N_GEOS, p.N_WEEKS), dtype=np.int64)
    for t in range(p.N_WEEKS):
        out[:, t] = allocate_cents(int(national[t]), weights)
    return out


def noise_cents(baseline: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = np.zeros_like(baseline)
    for g in range(baseline.shape[0]):
        for t in range(baseline.shape[1]):
            sigma = p.NOISE_SD_FRAC * (baseline[g, t] / 100.0)
            noise[g, t] = to_cents(float(rng.normal(0.0, sigma)))
    return noise


def choose_treatment(weights: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Two districts from each size stratum, so the holdout is not only small markets."""
    n = len(weights)
    strata = 5
    block = n // strata
    chosen = []
    for s in range(strata):
        pool = np.arange(s * block, (s + 1) * block)
        pick = rng.choice(pool, size=p.N_TREATMENT // strata, replace=False)
        chosen.extend(int(i) for i in pick)
    mask = np.zeros(n, dtype=bool)
    mask[np.array(chosen)] = True
    if int(mask.sum()) != p.N_TREATMENT:
        raise AssertionError("treatment count drifted")
    return mask


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(",".join(header) + "\n")
        for row in rows:
            handle.write(",".join(str(cell) for cell in row) + "\n")


def generate(observed_dir: Path | None = None, answer_dir: Path | None = None) -> dict:
    tracking.assert_weights()
    observed = Path(observed_dir) if observed_dir else OBSERVED
    answer = Path(answer_dir) if answer_dir else ANSWER_KEY
    dates = week_dates()
    if dates[0].weekday() != 0:
        raise AssertionError("panel does not start on a Monday")

    geo_rng = np.random.default_rng(p.SEED)
    spend_rng = np.random.default_rng(p.SEED + 1)
    noise_rng = np.random.default_rng(p.SEED + 2)
    design_rng = np.random.default_rng(p.SEED + 3)

    raw = geo_rng.pareto(1.2, p.N_GEOS) + 0.35
    order = np.argsort(-raw)
    weights = raw[order] / raw[order].sum()
    geos = [f"D{i + 1:02d}" for i in range(p.N_GEOS)]
    treatment = choose_treatment(weights, design_rng)

    planned_national = national_spend_dollars(dates, spend_rng)
    planned = {channel: np.zeros((p.N_GEOS, p.N_WEEKS), dtype=np.int64) for channel in p.CHANNELS}
    for channel in p.CHANNELS:
        for t in range(p.N_WEEKS):
            planned[channel][:, t] = allocate_cents(to_cents(float(planned_national[channel][t])), weights)

    actual = {channel: planned[channel].copy() for channel in p.CHANNELS}
    for t in range(p.TEST_START_INDEX, p.TEST_END_INDEX + 1):
        actual[p.TEST_CHANNEL][treatment, t] = 0

    baseline = baseline_cents(dates, weights)
    noise = noise_cents(baseline, noise_rng)
    actual_contrib = {}
    planned_contrib = {}
    for channel in p.CHANNELS:
        spec = p.PARAMS[channel]
        actual_contrib[channel] = hill_contributions(
            actual[channel], weights, spec["decay"], spec["slope"], spec["half_sat"], spec["beta"]
        )
        planned_contrib[channel] = hill_contributions(
            planned[channel], weights, spec["decay"], spec["slope"], spec["half_sat"], spec["beta"]
        )

    sales = baseline + noise
    for channel in p.CHANNELS:
        sales = sales + actual_contrib[channel]
    if int(sales.min()) <= 0:
        raise AssertionError("a district-week has non-positive sales; noise is too wide")

    # The holdout changes paid social only. The gap is the experiment's true effect,
    # including the weeks after spend returns, while adstock is still short.
    effect = planned_contrib[p.TEST_CHANNEL] - actual_contrib[p.TEST_CHANNEL]
    if int(np.abs(effect[: , : p.TEST_START_INDEX][treatment]).sum()) != 0:
        raise AssertionError("holdout leaked into the pre-period")

    _write_observed(
        observed, dates, geos, weights, treatment, actual, sales
    )
    _write_answer(
        answer, dates, geos, treatment, baseline, noise, actual_contrib, effect, weights
    )
    _write_journeys(observed, dates, baseline, noise, actual_contrib)

    national_true = {
        channel: int(actual_contrib[channel].sum()) / 100.0 for channel in p.CHANNELS
    }
    national_spend = {channel: int(actual[channel].sum()) / 100.0 for channel in p.CHANNELS}
    return {
        "channels": list(p.CHANNELS),
        "true_contribution": national_true,
        "true_spend": national_spend,
        "sales": int(sales.sum()) / 100.0,
        "baseline": int(baseline.sum()) / 100.0,
        "noise": int(noise.sum()) / 100.0,
        "test_start": dates[p.TEST_START_INDEX].isoformat(),
        "test_end": dates[p.TEST_END_INDEX].isoformat(),
    }


def _write_observed(observed, dates, geos, weights, treatment, actual, sales) -> None:
    spend_rows = []
    for g, geo in enumerate(geos):
        for t, day in enumerate(dates):
            for channel in p.CHANNELS:
                cents = int(actual[channel][g, t])
                dollars = cents / 100.0
                clicks = 0.0 if dollars <= 0 else dollars / p.CPC[channel]
                impressions = 0.0 if dollars <= 0 else dollars / p.CPM[channel] * 1000.0
                spend_rows.append(
                    [
                        day.isoformat(),
                        geo,
                        channel,
                        cents_to_dollars(cents),
                        f"{impressions:.2f}",
                        f"{clicks:.4f}",
                    ]
                )
    write_csv(
        observed / "spend.csv",
        ["week", "geo_id", "channel", "spend", "impressions", "clicks"],
        spend_rows,
    )
    sales_rows = []
    for g, geo in enumerate(geos):
        for t, day in enumerate(dates):
            sales_rows.append([day.isoformat(), geo, cents_to_dollars(int(sales[g, t]))])
    write_csv(observed / "sales.csv", ["week", "geo_id", "sales"], sales_rows)

    test_start = dates[p.TEST_START_INDEX].isoformat()
    test_end = dates[p.TEST_END_INDEX].isoformat()
    design_rows = []
    for g, geo in enumerate(geos):
        design_rows.append(
            [
                geo,
                "treatment" if treatment[g] else "control",
                p.TEST_CHANNEL,
                test_start,
                test_end,
                f"{weights[g]:.10f}",
            ]
        )
    write_csv(
        observed / "experiment.csv",
        ["geo_id", "assignment", "channel", "test_start", "test_end", "weight"],
        design_rows,
    )


def _write_answer(answer, dates, geos, treatment, baseline, noise, actual_contrib, effect, weights) -> None:
    rows = []
    arrays = {"baseline": baseline, "noise": noise, **actual_contrib}
    for g, geo in enumerate(geos):
        for t, day in enumerate(dates):
            for component in p.COMPONENTS:
                rows.append(
                    [day.isoformat(), geo, component, cents_to_dollars(int(arrays[component][g, t]))]
                )
    write_csv(answer / "components.csv", ["week", "geo_id", "component", "amount"], rows)

    effect_rows = []
    for g, geo in enumerate(geos):
        if not treatment[g]:
            continue
        for t, day in enumerate(dates):
            effect_rows.append([day.isoformat(), geo, cents_to_dollars(int(effect[g, t]))])
    write_csv(answer / "experiment_effect.csv", ["week", "geo_id", "effect"], effect_rows)

    payload = {
        "note": "Fictional retailer. These parameters generated the panel. They are not an estimate.",
        "seed": p.SEED,
        "start": p.START.isoformat(),
        "weeks": p.N_WEEKS,
        "baseline_weekly": p.BASELINE_WEEKLY,
        "season_amp": p.SEASON_AMP,
        "season_peak_week": p.SEASON_PEAK_WEEK,
        "trend_per_week": p.TREND_PER_WEEK,
        "noise_sd_frac": p.NOISE_SD_FRAC,
        "test_channel": p.TEST_CHANNEL,
        "test_start_index": p.TEST_START_INDEX,
        "test_end_index": p.TEST_END_INDEX,
        "channels": p.PARAMS,
        "weights": {geos[g]: float(weights[g]) for g in range(len(geos))},
    }
    answer.mkdir(parents=True, exist_ok=True)
    (answer / "parameters.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_journeys(observed, dates, baseline, noise, actual_contrib) -> None:
    """National converting paths. Revenue across paths equals national sales."""
    totals: dict[tuple[str, str], int] = {}
    for t, day in enumerate(dates):
        pools = {
            "baseline": int(baseline[:, t].sum() + noise[:, t].sum()),
        }
        if pools["baseline"] < 0:
            raise AssertionError(f"baseline plus noise is negative in {day}")
        for channel in p.CHANNELS:
            pools[channel] = int(actual_contrib[channel][:, t].sum())
        week = day.isoformat()
        for source, cents in pools.items():
            names = [name for name, _ in tracking.PATH_WEIGHTS[source]]
            weight_values = [weight for _, weight in tracking.PATH_WEIGHTS[source]]
            split = allocate_weighted(cents, names, weight_values)
            for path, path_cents in split.items():
                if path_cents == 0:
                    continue
                key = (week, path)
                totals[key] = totals.get(key, 0) + path_cents
    rows = [
        [week, path, cents_to_dollars(cents)]
        for (week, path), cents in sorted(totals.items())
    ]
    write_csv(observed / "journeys.csv", ["week", "path", "revenue"], rows)
