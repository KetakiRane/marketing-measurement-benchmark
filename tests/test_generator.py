"""The known components sum to the sales the generator wrote down."""

from pathlib import Path

from mmbench.generate import generate


def _cents(path: Path, value_column: str) -> dict[tuple, int]:
    import pandas as pd

    frame = pd.read_csv(path)
    grouped = frame.groupby(["week", "geo_id"])[value_column].sum()
    return {key: int(round(value * 100)) for key, value in grouped.items()}


def test_components_sum_to_sales(tmp_path: Path):
    observed = tmp_path / "observed"
    answer = tmp_path / "answer_key"
    generate(observed, answer)

    sales = _cents(observed / "sales.csv", "sales")
    components = _cents(answer / "components.csv", "amount")
    assert sales.keys() == components.keys()
    assert sales == components

    import pandas as pd

    national_sales = int(round(pd.read_csv(observed / "sales.csv")["sales"].sum() * 100))
    national_components = int(round(pd.read_csv(answer / "components.csv")["amount"].sum() * 100))
    journeys = int(round(pd.read_csv(observed / "journeys.csv")["revenue"].sum() * 100))
    assert national_sales == national_components == journeys


def test_holdout_zeros_only_the_test_channel(tmp_path: Path):
    import pandas as pd

    observed = tmp_path / "observed"
    answer = tmp_path / "answer_key"
    generate(observed, answer)
    spend = pd.read_csv(observed / "spend.csv", parse_dates=["week"])
    design = pd.read_csv(observed / "experiment.csv", parse_dates=["test_start", "test_end"])
    start = design["test_start"].iloc[0]
    end = design["test_end"].iloc[0]
    channel = design["channel"].iloc[0]
    treat = set(design.loc[design["assignment"] == "treatment", "geo_id"])
    window = spend[(spend["week"] >= start) & (spend["week"] <= end) & (spend["channel"] == channel)]
    assert window.loc[window["geo_id"].isin(treat), "spend"].sum() == 0
    assert window.loc[~window["geo_id"].isin(treat), "spend"].sum() > 0

    effect = pd.read_csv(answer / "experiment_effect.csv", parse_dates=["week"])
    pre = effect[effect["week"] < start]["effect"].sum()
    assert abs(pre) < 0.001
    assert effect[(effect["week"] >= start) & (effect["week"] <= end)]["effect"].sum() > 0


def test_observed_files_have_no_contribution_column(tmp_path: Path):
    observed = tmp_path / "observed"
    generate(observed, tmp_path / "answer_key")
    for path in observed.glob("*.csv"):
        header = path.read_text(encoding="utf-8").splitlines()[0]
        assert "contribution" not in header
        assert "beta" not in header
        assert "answer" not in header
