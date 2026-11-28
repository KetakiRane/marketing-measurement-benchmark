"""The MetricFlow semantic layer, as dbt semantic models on the DuckDB marts.

Simple metrics (spend, clicks, impressions, sales) are the vocabulary
text-to-SQL is allowed to use. Incremental contribution is not a metric.
"""

from __future__ import annotations

import importlib
from pathlib import Path

import yaml

from mmbench.paths import SEMANTIC


def load_semantic(path: Path | None = None) -> dict:
    document = yaml.safe_load((path or SEMANTIC).read_text(encoding="utf-8"))
    models = document.get("semantic_models") or []
    metrics = document.get("metrics") or []
    if not models or not metrics:
        raise ValueError("semantic layer YAML has no models or metrics")
    names = [metric["name"] for metric in metrics]
    if len(names) != len(set(names)):
        raise ValueError("metric names are not unique")
    return {"models": [model["name"] for model in models], "metrics": names}


def metricflow_status() -> str:
    """Say whether the semantic manifest validated. Do not start a paid session."""
    try:
        importlib.import_module("metricflow")
    except Exception as exc:  # noqa: BLE001 — the status string is the result
        return f"not queried ({type(exc).__name__}: {exc})"
    manifest = SEMANTIC.parents[2] / "target" / "semantic_manifest.json"
    if manifest.exists():
        return (
            "dbt validated semantic_manifest.json. MetricFlow is installed. "
            "This run answers the metrics as SQL on the marts, not through MetricFlowEngine"
        )
    return "MetricFlow is installed. The semantic manifest was not written."
