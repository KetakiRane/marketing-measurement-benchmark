"""dbt on DuckDB rebuilds the panel and the answer-key identity test passes."""

from pathlib import Path

from mmbench.generate import generate
from mmbench.warehouse import dbt_build


def test_dbt_build_checks_the_identity(tmp_path: Path):
    data = tmp_path / "data"
    generate(data / "observed", data / "answer_key")
    db_path = dbt_build(data)
    assert db_path.exists()
