import pandas as pd

from fund_dashboard.filtering import apply_thresholds


def test_drawdown_threshold_ge_keeps_closer_to_zero():
    df = pd.DataFrame(
        {
            "基金代码": ["1", "2", "3"],
            "近3年最大回撤(%)": [-10.0, -20.0, -15.0],
        }
    )
    out = apply_thresholds(df, {"近3年最大回撤(%)__ge": -15.0})
    assert out["基金代码"].tolist() == ["1", "3"]


def test_missing_numeric_fails_predicate():
    df = pd.DataFrame(
        {
            "基金代码": ["1", "2", "3"],
            "评分": ["2.0", None, "not-a-number"],
        }
    )
    out = apply_thresholds(df, {"评分__ge": 1.0})
    assert out["基金代码"].tolist() == ["1"]

