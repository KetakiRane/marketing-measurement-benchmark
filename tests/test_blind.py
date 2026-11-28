"""Methods do not import the generator, the tracking model, or the answer key."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "src" / "mmbench"
METHOD_FILES = ("attribution.py", "geo.py", "mmm.py", "mmm_priors.py")
FORBIDDEN = {"mmbench.dgp_params", "mmbench.tracking", "mmbench.generate", "mmbench.score"}


def test_methods_do_not_import_the_answer():
    for name in METHOD_FILES:
        source = (ROOT / name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
        overlap = imported & FORBIDDEN
        assert not overlap, f"{name} imports {overlap}"
        assert "answer_key" not in source
        assert "dgp_params" not in source
        assert "experiment_effect" not in source


def test_marts_do_not_read_the_answer_key():
    marts = Path(__file__).resolve().parents[1] / "dbt" / "models" / "marts"
    for path in marts.glob("*.sql"):
        text = path.read_text(encoding="utf-8")
        assert "answer_key" not in text
        assert "stg_components" not in text


def test_default_profile_is_duckdb():
    text = (Path(__file__).resolve().parents[1] / "dbt" / "profiles.yml").read_text(encoding="utf-8")
    assert "type: duckdb" in text
    assert "snowflake" not in text.lower()
