"""The README quotes the scorecard, so a rerun that moves the numbers has to update the prose."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_readme_quotes_the_scorecard():
    summary = json.loads((ROOT / "findings" / "summary.json").read_text(encoding="utf-8"))
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert summary["winner"] == "mmm"
    assert "22.0%" in readme
    assert "146.3%" in readme
    assert "83.2%" in readme
    assert readme.startswith("# marketing-measurement-benchmark\n")
