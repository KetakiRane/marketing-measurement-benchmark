"""Repository paths. The answer key and the observed panel live in different folders."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OBSERVED = DATA / "observed"
ANSWER_KEY = DATA / "answer_key"
DBT = ROOT / "dbt"
FINDINGS = ROOT / "findings"
EVAL = ROOT / "eval"
SEMANTIC = DBT / "models" / "semantic" / "_semantic.yml"
