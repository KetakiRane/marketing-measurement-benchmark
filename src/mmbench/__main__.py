"""One command: generate, warehouse, three methods, score."""

from __future__ import annotations

from dagster import materialize

from mmbench.definitions import (
    attribution_estimate,
    geo_estimate,
    mmm_estimate,
    scorecard,
    semantic_layer,
    synthetic_panel,
    text_to_sql_eval,
    warehouse_tables,
)


def main() -> None:
    result = materialize(
        [
            synthetic_panel,
            warehouse_tables,
            semantic_layer,
            attribution_estimate,
            geo_estimate,
            mmm_estimate,
            text_to_sql_eval,
            scorecard,
        ]
    )
    if not result.success:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
