import pandas as pd

from fund_dashboard.derive import add_dd_percentile_and_tier, add_directory_rank


def test_dd_percentile_excludes_missing_from_n_and_marks_unknown():
    df = pd.DataFrame(
        {
            "目录": ["A", "A", "A", "A"],
            "基金代码": ["000001", "000002", "000003", "000004"],
            "近3年最大回撤(%)": [-10.0, -20.0, None, -20.0],
        }
    )
    out = add_dd_percentile_and_tier(df)

    row_missing = out[out["基金代码"] == "000003"].iloc[0]
    assert pd.isna(row_missing["dd_percentile"])
    assert row_missing["dd_tier"] == "Unknown"

    best = out[out["基金代码"] == "000001"].iloc[0]
    assert best["dd_percentile"] == 0
    assert best["dd_tier"] == "Low"


def test_dd_percentile_ties_use_average_position():
    df = pd.DataFrame(
        {
            "目录": ["A", "A", "A"],
            "基金代码": ["1", "2", "3"],
            "近3年最大回撤(%)": [-10.0, -20.0, -20.0],
        }
    )
    out = add_dd_percentile_and_tier(df).set_index("基金代码")
    assert out.loc["2", "dd_percentile"] == 100 * (1.5 / (3 - 1))
    assert out.loc["3", "dd_percentile"] == 100 * (1.5 / (3 - 1))


def test_dd_percentile_n_equals_1_is_zero_and_low_tier():
    df = pd.DataFrame(
        {
            "目录": ["A"],
            "基金代码": ["1"],
            "近3年最大回撤(%)": [-12.34],
        }
    )
    out = add_dd_percentile_and_tier(df).iloc[0]
    assert out["dd_percentile"] == 0
    assert out["dd_tier"] == "Low"


def test_directory_rank_is_full_dataset_and_deterministic():
    df = pd.DataFrame(
        {
            "目录": ["X", "X", "X"],
            "基金代码": ["000002", "000001", "000003"],
            "评分": [2.0, 2.0, None],
            "近3年年化(%)": [10.0, 12.0, 99.0],
            "近3年最大回撤(%)": [-20.0, -25.0, -1.0],
        }
    )
    out = add_directory_rank(df).set_index("基金代码")
    assert out.loc["000001", "dir_rank"] == 1
    assert out.loc["000002", "dir_rank"] == 2
    assert out.loc["000003", "dir_rank"] == 3
    assert out.loc["000003", "dir_count"] == 3


def test_directory_rank_missing_tiebreakers_treated_as_neg_inf_and_stable_by_code():
    df = pd.DataFrame(
        {
            "目录": ["X", "X", "X", "X"],
            "基金代码": ["000002", "000001", "000003", "000004"],
            "评分": [1.0, 1.0, 1.0, 1.0],
            "近3年年化(%)": [None, None, None, None],
            "近3年最大回撤(%)": [None, None, None, None],
        }
    )
    out = add_directory_rank(df).sort_values("dir_rank")
    assert out["基金代码"].tolist() == ["000001", "000002", "000003", "000004"]

