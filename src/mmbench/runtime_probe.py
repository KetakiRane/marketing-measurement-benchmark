"""Record which of the planned tools actually import on this machine."""

from __future__ import annotations

import importlib
import shutil
import sys
from importlib.metadata import PackageNotFoundError, version

from mmbench.semantic import metricflow_status


def _version(module: str, distribution: str | None = None) -> str:
    if distribution:
        try:
            return version(distribution)
        except PackageNotFoundError:
            pass
    try:
        imported = importlib.import_module(module)
    except Exception as exc:  # noqa: BLE001
        return f"unavailable ({type(exc).__name__})"
    return str(getattr(imported, "__version__", "imported"))


def probe() -> dict:
    r_bin = shutil.which("Rscript")
    return {
        "python": sys.version.split()[0],
        "dbt": _version("dbt", "dbt-core"),
        "dagster": _version("dagster"),
        "duckdb": _version("duckdb"),
        "metricflow": metricflow_status(),
        "meridian": _version("meridian"),
        "r": r_bin or "not installed, so Robyn and GeoLift were not run",
    }
