from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


NUMERIC_COLUMNS = [
    "近1年收益(%)",
    "近3年年化(%)",
    "近3年最大回撤(%)",
    "夏普比率",
    "评分",
    "w_sharpe",
    "w_3y",
    "w_1y",
    "w_dd",
]


@dataclass(frozen=True)
class LoadedData:
    input_path: str
    columns: list[str]  # original CSV header order
    raw_df: pd.DataFrame  # all columns preserved as raw strings (or NA)
    num_df: pd.DataFrame  # numeric-coerced view for NUMERIC_COLUMNS (Number or NA)


def load_csv_dual(path: str | Path) -> LoadedData:
    """
    Load a CSV preserving:
      - raw cell text for *all* columns (for export)
      - parsed numeric columns for filtering/sorting/charting

    Contract:
      - `columns` preserves the exact input header order.
      - `raw_df` retains all original columns as read (dtype=str) with NA where missing.
      - `num_df` has the same index as raw_df, and includes numeric columns coerced with errors="coerce".
    """
    p = Path(path)
    raw = pd.read_csv(p, dtype=str, keep_default_na=True)
    cols = list(raw.columns)

    # Create a numeric view with only the numeric columns that exist in the input.
    num_cols = [c for c in NUMERIC_COLUMNS if c in raw.columns]
    num = pd.DataFrame(index=raw.index)
    for c in num_cols:
        num[c] = pd.to_numeric(raw[c], errors="coerce")

    return LoadedData(input_path=str(p), columns=cols, raw_df=raw, num_df=num)

