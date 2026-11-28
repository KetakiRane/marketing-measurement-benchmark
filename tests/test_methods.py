"""The three methods, on small panels where the right answer is obvious."""

from datetime import date, timedelta

import numpy as np
import pandas as pd

from mmbench.attribution import credit_channel, estimate as attribute
from mmbench.geo import estimate as geo_estimate
from mmbench.mmm import fit as fit_mmm
from mmbench.score import wape


def test_last_non_direct_click():
    assert credit_channel("ctv > paid_search") == "paid_search"
    assert credit_channel("paid_search > direct") == "paid_search"
    assert credit_channel("direct") is None
    result = attribute(
        pd.DataFrame(
            {
                "path": ["ctv > paid_search", "email", "direct"],
                "revenue": [100.0, 50.0, 40.0],
            }
        )
    )
    assert result["channel_contributions"]["paid_search"] == 100.0
    assert result["channel_contributions"]["email"] == 50.0
    assert result["channel_contributions"]["ctv"] == 0.0
    assert result["unattributed"] == 40.0


def test_did_recovers_a_noiseless_holdout():
    weeks = [date(2022, 1, 3) + timedelta(weeks=i) for i in range(10)]
    rows = []
    for week in weeks:
        # Equal districts. Treatment drops by 20 in the last two weeks.
        treat = 80.0 if week >= weeks[8] else 100.0
        rows.append({"week": week, "geo_id": "T", "sales": treat})
        rows.append({"week": week, "geo_id": "C", "sales": 100.0})
    sales = pd.DataFrame(rows)
    spend_rows = []
    for week in weeks:
        for geo, dollars in (("T", 0.0 if week >= weeks[8] else 50.0), ("C", 50.0)):
            spend_rows.append({"week": week, "geo_id": geo, "channel": "paid_social", "spend": dollars})
            spend_rows.append({"week": week, "geo_id": geo, "channel": "paid_search", "spend": 10.0})
    design = pd.DataFrame(
        [
            {"geo_id": "T", "assignment": "treatment", "channel": "paid_social", "test_start": weeks[8], "test_end": weeks[9], "weight": 0.5},
            {"geo_id": "C", "assignment": "control", "channel": "paid_social", "test_start": weeks[8], "test_end": weeks[9], "weight": 0.5},
        ]
    )
    result = geo_estimate(sales, pd.DataFrame(spend_rows), design)
    assert result["window_estimate"] == 40.0
    assert result["powered_on_prior"] in (True, False)


def test_mmm_recovers_a_flighted_channel():
    weeks = [date(2022, 1, 3) + timedelta(weeks=i) for i in range(60)]
    spend = np.array([1000.0 if (i // 10) % 2 == 0 else 0.0 for i in range(60)])
    # True decay 0.4 is inside the paid_social prior. Slope 1.2 is on the grid.
    # Half-saturation near the operating adstock, contribution large versus the baseline.
    from mmbench.mmm import hill_series

    media = hill_series(spend, decay=0.4, slope=1.2, half_sat=2500.0)
    sales = 1000.0 + 8000.0 * media
    frame_spend = pd.DataFrame({"week": weeks, "channel": "paid_social", "spend": spend})
    # The fitter expects every channel. The others spend nothing.
    extras = []
    for channel in ("paid_search", "display", "ctv", "email"):
        extras.append(pd.DataFrame({"week": weeks, "channel": channel, "spend": np.zeros(60)}))
    weekly_spend = pd.concat([frame_spend, *extras], ignore_index=True)
    weekly_sales = pd.DataFrame({"week": weeks, "sales": sales})
    # Shrinkage toward the social ROI prior will pull a one-channel toy.
    # The flighting is strong enough that the recovered dollars should land
    # on the same side of the truth, within a wide band.
    result = fit_mmm(weekly_spend, weekly_sales)
    true = float((8000.0 * media).sum())
    got = result["channel_contributions"]["paid_social"]
    assert got > 0
    assert abs(got - true) / true < 0.35


def test_missing_channel_counts_as_a_full_miss():
    assert wape({"a": 100.0}, {"a": 100.0, "b": 100.0}, ["a", "b"]) == 0.5
