from pathlib import Path

import pandas as pd

from fund_dashboard.io import load_csv_dual


def test_load_csv_dual_preserves_header_order_and_raw_text(tmp_path: Path):
    p = tmp_path / "x.csv"
    p.write_text("b,a\n2,1\n", encoding="utf-8")

    loaded = load_csv_dual(p)
    assert loaded.columns == ["b", "a"]
    assert loaded.raw_df.loc[0, "b"] == "2"
    assert loaded.raw_df.loc[0, "a"] == "1"


def test_load_csv_dual_creates_numeric_view(tmp_path: Path):
    p = tmp_path / "x.csv"
    p.write_text("评分,基金代码\n2.5,000001\nnot-a-number,000002\n", encoding="utf-8")

    loaded = load_csv_dual(p)
    assert loaded.num_df.loc[0, "评分"] == 2.5
    assert pd.isna(loaded.num_df.loc[1, "评分"])

