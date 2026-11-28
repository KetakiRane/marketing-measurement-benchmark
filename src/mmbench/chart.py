"""One figure: how far each method missed the true contribution."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from mmbench.channels import CHANNELS


def write_chart(card: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    labels = [channel.replace("_", "\n") for channel in CHANNELS]
    attribution = [_pct(card["percent_error"]["attribution"][channel]) for channel in CHANNELS]
    mmm = [_pct(card["percent_error"]["mmm"][channel]) for channel in CHANNELS]
    geo = []
    for channel in CHANNELS:
        value = card["percent_error"]["geo"][channel]
        geo.append(np.nan if value is None else value * 100.0)

    x = np.arange(len(CHANNELS))
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6))

    axes[0].bar(x, attribution, color="#c2410c")
    axes[0].axhline(0, color="#111111", linewidth=0.6)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, fontsize=8)
    axes[0].set_ylabel("Percent error")
    axes[0].set_title("Attribution")

    width = 0.36
    axes[1].bar(x - width / 2, mmm, width, color="#1d4ed8", label="MMM")
    axes[1].bar(x + width / 2, geo, width, color="#047857", label="Geo read-through")
    axes[1].axhline(0, color="#111111", linewidth=0.6)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels, fontsize=8)
    axes[1].set_title("MMM and geo read-through")
    axes[1].legend(frameon=False, fontsize=8)

    fig.suptitle("Percent miss versus true 3-year incremental contribution", fontsize=12)
    fig.text(
        0.01,
        0.01,
        "Geo has a bar only for the held-out channel. The other four count as misses in WAPE. Positive means over-credited.",
        fontsize=8,
        color="#333333",
    )
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    fig.savefig(path, dpi=140)
    plt.close(fig)


def _pct(value: float | None) -> float:
    if value is None:
        return float("nan")
    return value * 100.0
