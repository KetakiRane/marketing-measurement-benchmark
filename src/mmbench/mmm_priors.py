"""Priors are the ranges chosen before the fit.

A media mix model splits sales credit across ad channels from how spend moved over time.
Adstock is the leftover effect of past spend on later sales.
Saturation means extra spend adds less sales near the ceiling.
Half-saturation is the spend where the response is halfway to its ceiling.
A Hill curve is the bent shape of that response.
ROI is contribution divided by spend.
Seasonality is the regular holiday lift in sales and spend.

These are planning beliefs, not the parameters in the generator.

Carryover. Search and email are response channels: the click and the order
usually fall in the same week, so decay stays in 0.00–0.40 (search) and
0.00–0.30 (email). Social and display are remembered for a few weeks
(0.25–0.60 and 0.15–0.50). CTV is a brand impression; memory is allowed to
be long (0.45–0.85) and is not allowed to be instantaneous.

Saturation. The working point is assumed to sit near current spend, which
is the usual Robyn neighborhood: half-saturation at 0.5×, 1×, or 2× the
channel's own median positive adstock. The Hill slope is mild, moderate,
or strong (0.8, 1.2, 1.8). Nothing is forced through the origin as a
straight line, and nothing is a step function.

Level. Twelve pseudo-weeks pull each channel's average contribution toward
a round ROI: search 4, social 2, display 1, CTV 1.5, email 6. Twelve weeks
against three years of data is a weak pull. The data can overturn it. Media
coefficients stay non-negative: this brand does not buy media to suppress
sales. Seasonality is an intercept, a trend, and annual plus semiannual
Fourier terms, so a holiday is not forced into a media coefficient.

The fitting code reads spend and sales only.
"""

from __future__ import annotations

DECAY_BOUNDS = {
    "paid_search": (0.05, 0.40),
    "paid_social": (0.25, 0.60),
    "display": (0.15, 0.50),
    "ctv": (0.45, 0.85),
    "email": (0.00, 0.30),
}

SLOPES = (0.8, 1.2, 1.8)
HALF_SAT_MULTIPLIERS = (0.5, 1.0, 2.0)
DECAY_GRID = 5

PRIOR_ROI = {
    "paid_search": 4.0,
    "paid_social": 2.0,
    "display": 1.0,
    "ctv": 1.5,
    "email": 6.0,
}

# Modest shrinkage: 12 weeks of weight against 156 observed weeks.
PSEUDO_WEEKS = 12
N_SWEEPS = 3


def decay_grid(channel: str) -> list[float]:
    low, high = DECAY_BOUNDS[channel]
    if DECAY_GRID == 1:
        return [low]
    step = (high - low) / (DECAY_GRID - 1)
    return [low + i * step for i in range(DECAY_GRID)]
