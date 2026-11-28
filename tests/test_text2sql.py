"""The eval harness scores a fixture model and refuses questions the layer cannot answer."""

from pathlib import Path

import duckdb

from mmbench.generate import generate
from mmbench.text2sql import classify, connect_panel, execute, load_questions, run_eval


def test_gold_sql_runs_and_treatment_spend_is_zero(tmp_path: Path):
    data = tmp_path / "data"
    generate(data / "observed", data / "answer_key")
    questions = load_questions()
    assert len(questions) >= 20
    con = connect_panel(data)
    try:
        for question in questions:
            sql = question.get("gold_sql", "")
            assert "answer_key" not in sql
            if question.get("gold") == "REFUSE":
                assert "gold_sql" not in question
                continue
            execute(con, sql)
        held = next(q for q in questions if q["id"] == "treatment_social_spend_during_test")
        assert execute(con, held["gold_sql"]) == 0
    finally:
        con.close()


def test_failure_taxonomy_on_a_fixture_model(tmp_path: Path):
    data = tmp_path / "data"
    generate(data / "observed", data / "answer_key")
    questions = load_questions()
    by_id = {question["id"]: question for question in questions}
    con = connect_panel(data)
    try:
        gold_sales = execute(con, by_id["sales_2023"]["gold_sql"])
    finally:
        con.close()

    wrong_window = "select round(sum(sales), 2) from weekly_sales"
    label = classify(by_id["sales_2023"], wrong_window, gold_sales, 0, None)
    assert label == "wrong_time_window"

    refused = classify(by_id["incremental_ctv"], "select 1", "REFUSE", 1, None)
    assert refused == "unavailable_metric"
    accepted = classify(by_id["incremental_ctv"], "REFUSE", "REFUSE", "REFUSE", None)
    assert accepted is None

    missing = classify(
        by_id["total_sales"],
        "select sum(incremental_contribution) from weekly_sales",
        1,
        None,
        'Binder Error: Referenced column "incremental_contribution" not found',
    )
    assert missing == "hallucinated_column"

    result = run_eval(data, model=False)
    assert result["model_run"] is False
    assert result["accuracy"] is None
    assert result["gold_checked"] is True
    assert result["n_questions"] == len(questions)


def test_execute_refuse_without_a_database():
    con = duckdb.connect()
    try:
        assert execute(con, "REFUSE") == "REFUSE"
    finally:
        con.close()
