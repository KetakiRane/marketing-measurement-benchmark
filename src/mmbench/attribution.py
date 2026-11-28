"""Last non-direct click attribution.

Credit goes to the last channel on the path that is not `direct`. A path
that is only direct stays unattributed. The method never sees which channel
actually produced the sale. It reports credited revenue as the channel's
contribution, which is what a last-click report calls "revenue driven."
"""

from __future__ import annotations

import pandas as pd

from mmbench.channels import CHANNELS


def credit_channel(path: str) -> str | None:
    parts = [part.strip() for part in path.split(">") if part.strip()]
    non_direct = [part for part in parts if part != "direct"]
    if not non_direct:
        return None
    return non_direct[-1]


def estimate(journeys: pd.DataFrame) -> dict:
    if not {"path", "revenue"}.issubset(journeys.columns):
        raise ValueError("journeys need path and revenue columns")
    credited = {channel: 0.0 for channel in CHANNELS}
    unattributed = 0.0
    for path, revenue in zip(journeys["path"].astype(str), journeys["revenue"].astype(float)):
        channel = credit_channel(path)
        if channel is None:
            unattributed += float(revenue)
        elif channel in credited:
            credited[channel] += float(revenue)
        else:
            unattributed += float(revenue)
    return {
        "method": "attribution",
        "channel_contributions": credited,
        "unattributed": unattributed,
        "credited_total": sum(credited.values()),
    }
