"""Eval harness for text-to-SQL over the semantic-layer marts.

Gold SQL is executed on DuckDB views of the observed panel. A prediction
passes when it returns the same value, or when both sides refuse a question
the semantic layer cannot answer.

No paid API is called. If no local model is on the machine, the harness
still loads the questions, checks that the gold SQL runs, and records that
the model call was not run.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from decimal import Decimal
from pathlib import Path

import duckdb
import yaml

from mmbench.paths import EVAL

ALLOWED_VIEWS = {"weekly_channel", "weekly_sales", "geo_spend", "geo_sales", "experiment"}
REFUSE = "REFUSE"


def load_questions(path: Path | None = None) -> list[dict]:
    question_path = path or (EVAL / "questions.yml")
    payload = yaml.safe_load(question_path.read_text(encoding="utf-8"))
    return list(payload["questions"])


def connect_panel(data_root: Path) -> duckdb.DuckDBPyConnection:
    observed = str(data_root / "observed")
    con = duckdb.connect()
    con.execute(
        f"""
        create view weekly_channel as
        select cast(week as date) as week, channel,
               sum(spend) as spend, sum(impressions) as impressions, sum(clicks) as clicks
        from read_csv_auto('{observed}/spend.csv', header=true)
        group by 1, 2
        """
    )
    con.execute(
        f"""
        create view weekly_sales as
        select cast(week as date) as week, sum(sales) as sales
        from read_csv_auto('{observed}/sales.csv', header=true)
        group by 1
        """
    )
    con.execute(
        f"""
        create view geo_spend as
        select cast(week as date) as week, geo_id, channel, spend
        from read_csv_auto('{observed}/spend.csv', header=true)
        """
    )
    con.execute(
        f"""
        create view geo_sales as
        select cast(week as date) as week, geo_id, sales
        from read_csv_auto('{observed}/sales.csv', header=true)
        """
    )
    con.execute(
        f"""
        create view experiment as
        select geo_id, assignment, channel,
               cast(test_start as date) as test_start,
               cast(test_end as date) as test_end,
               weight
        from read_csv_auto('{observed}/experiment.csv', header=true)
        """
    )
    return con


def execute(con: duckdb.DuckDBPyConnection, sql: str):
    if sql.strip().upper() == REFUSE:
        return REFUSE
    relation = con.execute(sql)
    rows = relation.fetchall()
    if len(rows) == 1 and len(rows[0]) == 1:
        return _norm(rows[0][0])
    return [_norm(cell) for row in rows for cell in row]


def _norm(value):
    if isinstance(value, Decimal):
        return round(float(value), 2)
    if hasattr(value, "isoformat") and not isinstance(value, str):
        return value.isoformat()
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return value


def values_match(gold, predicted) -> bool:
    if gold == REFUSE or predicted == REFUSE:
        return gold == predicted
    if isinstance(gold, list) or isinstance(predicted, list):
        return gold == predicted
    if isinstance(gold, (int, float)) and isinstance(predicted, (int, float)):
        scale = max(abs(float(gold)), 1.0)
        return abs(float(gold) - float(predicted)) <= max(0.05, scale * 1e-6)
    return gold == predicted


def classify(question: dict, predicted_sql: str | None, gold, predicted, error: str | None) -> str | None:
    """Return a failure label, or None when the prediction is right."""
    if predicted_sql is None or not str(predicted_sql).strip():
        return "no_sql"
    text = predicted_sql.strip()
    refuses = text.upper() == REFUSE
    if question.get("gold") == REFUSE:
        return None if refuses else "unavailable_metric"
    if refuses:
        return "false_refusal"
    if error:
        lowered = error.lower()
        if "column" in lowered or "not found" in lowered or "binder" in lowered or "referenced" in lowered:
            return "hallucinated_column"
        return "execution_error"
    if values_match(gold, predicted):
        return None
    return question.get("trap") or "value_mismatch"


def find_local_model() -> str | None:
    """A model already on the machine. Never downloads weights and never calls a paid API."""
    if shutil.which("ollama") is None:
        return None
    try:
        listed = subprocess.run(
            ["ollama", "list"],
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if listed.returncode != 0:
        return None
    lines = [line for line in listed.stdout.splitlines()[1:] if line.strip()]
    if not lines:
        return None
    return lines[0].split()[0]


def ask_local(model: str, question: str) -> str:
    prompt = (
        "Write one DuckDB SQL query, and nothing else, for this question. "
        "Views: weekly_channel(week, channel, spend, impressions, clicks), "
        "weekly_sales(week, sales), geo_spend(week, geo_id, channel, spend), "
        "geo_sales(week, geo_id, sales), "
        "experiment(geo_id, assignment, channel, test_start, test_end, weight). "
        "There is no incremental contribution, profit, or answer-key column. "
        "If the question asks for one of those, answer REFUSE.\n"
        f"Question: {question}"
    )
    result = subprocess.run(
        ["ollama", "run", model, prompt],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
        env={key: value for key, value in os.environ.items() if not key.endswith("API_KEY")},
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ollama run failed")
    return _extract_sql(result.stdout)


def _extract_sql(text: str) -> str:
    stripped = text.strip()
    if stripped.upper() == REFUSE:
        return REFUSE
    if "```" in stripped:
        piece = stripped.split("```", 2)[1]
        piece = piece.removeprefix("sql").strip()
        return piece
    return stripped


def run_eval(data_root: Path, questions: list[dict] | None = None, model: str | None | bool = None) -> dict:
    """model=None discovers a local model. model=False forces the harness-only path."""
    questions = questions if questions is not None else load_questions()
    con = connect_panel(data_root)
    gold_values = []
    try:
        for question in questions:
            if question.get("gold") == REFUSE:
                gold_values.append(REFUSE)
            else:
                gold_values.append(execute(con, question["gold_sql"]))
    finally:
        con.close()

    chosen = None if model is False else (model or find_local_model())
    if not chosen:
        return {
            "model_run": False,
            "model": None,
            "reason": "No local model is installed. Ollama has no model, and paid APIs were not called.",
            "n_questions": len(questions),
            "accuracy": None,
            "gold_checked": True,
            "taxonomy": {},
            "failures": [],
        }

    con = connect_panel(data_root)
    failures = []
    correct = 0
    taxonomy: dict[str, int] = {}
    try:
        for question, gold in zip(questions, gold_values):
            predicted_sql = ask_local(chosen, question["question"])
            error = None
            predicted = None
            try:
                predicted = execute(con, predicted_sql)
            except Exception as exc:  # noqa: BLE001 — the failure is the eval result
                error = str(exc)
            label = classify(question, predicted_sql, gold, predicted, error)
            if label is None:
                correct += 1
            else:
                taxonomy[label] = taxonomy.get(label, 0) + 1
                failures.append({"id": question["id"], "failure": label})
    finally:
        con.close()
    return {
        "model_run": True,
        "model": chosen,
        "reason": None,
        "n_questions": len(questions),
        "accuracy": correct / len(questions) if questions else None,
        "gold_checked": True,
        "taxonomy": taxonomy,
        "failures": failures,
    }


def write_results(payload: dict, path: Path | None = None) -> None:
    destination = path or (EVAL / "results.json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
