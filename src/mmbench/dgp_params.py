"""True data-generating parameters for a fictional retailer.

Measurement methods must not import this module. The generator writes the
resulting dollar contributions to the answer key, and the scorecard reads
that key. The numbers below were chosen as a realistic media mix and then
left alone: they are not fitted to any method.
"""

from datetime import date

from mmbench.channels import CHANNELS

SEED = 7
N_GEOS = 40
N_WEEKS = 156
START = date(2022, 1, 3)  # Monday. 156 weeks ends 2024-12-23.

BASELINE_WEEKLY = 500_000.0
SEASON_AMP = 0.12
SEASON_PEAK_WEEK = 47
TREND_PER_WEEK = 0.0008
NOISE_SD_FRAC = 0.025

# A holdout sets one channel's spend to zero in some places.
# Hold out paid social in 10 of 40 districts for these week indexes, inclusive.
TEST_CHANNEL = "paid_social"
TEST_START_INDEX = 120
TEST_END_INDEX = 127
N_TREATMENT = 10

# Adstock is the leftover effect of past spend on this week's sales.
# decay: geometric adstock A_t = spend_t + decay * A_{t-1}
# Saturation means extra spend adds less sales near the ceiling.
# Half-saturation is the spend where the response is halfway to its ceiling.
# slope, half_sat: Hill saturation on the adstock, half_sat in national dollars
# beta: weekly contribution at full saturation, national dollars
# spend_base: typical national weekly budget before seasonality and flighting
# q4: extra share of spend at the week-48 peak
# flight: if set, the channel is on for this many weeks of every 12, and also
# during the week-48 holiday window
PARAMS = {
    "paid_search": {
        "decay": 0.18,
        "slope": 1.35,
        "half_sat": 70_000.0,
        "beta": 320_000.0,
        "spend_base": 42_000.0,
        "q4": 0.45,
        "flight": None,
    },
    "paid_social": {
        "decay": 0.42,
        "slope": 1.15,
        "half_sat": 55_000.0,
        "beta": 125_000.0,
        "spend_base": 30_000.0,
        "q4": 0.25,
        "flight": None,
    },
    "display": {
        "decay": 0.33,
        "slope": 1.05,
        "half_sat": 40_000.0,
        "beta": 40_000.0,
        "spend_base": 18_000.0,
        "q4": 0.20,
        "flight": None,
    },
    "ctv": {
        "decay": 0.68,
        "slope": 1.25,
        "half_sat": 90_000.0,
        "beta": 115_000.0,
        "spend_base": 65_000.0,
        "q4": 0.10,
        "flight": 6,
    },
    "email": {
        "decay": 0.08,
        "slope": 1.60,
        "half_sat": 8_000.0,
        "beta": 110_000.0,
        "spend_base": 4_500.0,
        "q4": 0.05,
        "flight": None,
    },
}

# Observed delivery, not contribution. Clicks are what a last-click system
# would count. They are not an input to the sales equation.
CPC = {
    "paid_search": 1.25,
    "paid_social": 0.70,
    "display": 0.35,
    "ctv": 8.00,
    "email": 0.04,
}
CPM = {
    "paid_search": 18.0,
    "paid_social": 6.0,
    "display": 3.0,
    "ctv": 28.0,
    "email": 0.50,
}

COMPONENTS = ("baseline", "noise", *CHANNELS)
