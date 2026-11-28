"""dbt on DuckDB, then the frames the methods read.

Staging models read the CSV panel. Marts are what attribution, the geo
test, and the mix model see. The answer key is loaded only into the audit
models that check the identity.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd

from mmbench.paths import DBT


def dbt_build(data_root: Path) -> Path:
    _dbt("build", data_root)
    return DBT / "target" / "mmbench.duckdb"


def dbt_docs(data_root: Path) -> None:
    _dbt("docs", data_root, "generate")


def _dbt(command: str, data_root: Path, *extra: str) -> None:
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), env.get("PATH", "")])
    subprocess.run(
        [
            "dbt",
            command,
            *extra,
            "--project-dir",
            str(DBT),
            "--profiles-dir",
            str(DBT),
            "--vars",
            json.dumps({"data_root": str(data_root)}),
        ],
        check=True,
        env=env,
        cwd=str(DBT),
    )


def load_frames(db_path: Path) -> dict[str, pd.DataFrame]:
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        frames = {
            "weekly_channel": con.execute("select * from fct_weekly_channel").df(),
            "weekly_sales": con.execute("select * from fct_weekly_sales").df(),
            "journeys": con.execute("select * from fct_journeys").df(),
            "geo_sales": con.execute("select * from fct_geo_sales").df(),
            "geo_spend": con.execute("select * from fct_geo_spend").df(),
            "experiment": con.execute("select * from fct_experiment").df(),
        }
    finally:
        con.close()
    return frames
