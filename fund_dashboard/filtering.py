from __future__ import annotations

from typing import Any

import pandas as pd


def apply_thresholds(df: pd.DataFrame, predicates: dict[str, Any]) -> pd.DataFrame:
    """
    Apply simple numeric threshold predicates to a DataFrame.

    Predicates format:
      - "<col>__ge": value
      - "<col>__gt": value
      - "<col>__le": value
      - "<col>__lt": value

    Rules:
      - Comparisons are performed on parsed numeric values (pd.to_numeric(errors="coerce")).
      - If a row's value is missing/non-numeric for a predicate column, it FAILS that predicate.
      - Predicates are AND'ed together.

    This function defines the authoritative semantics used by the dashboard.
    """
    out = df.copy()
    mask = pd.Series(True, index=out.index)

    for key, raw_val in predicates.items():
        if "__" not in key:
            raise ValueError(f"Invalid predicate key: {key!r}")
        col, op = key.rsplit("__", 1)
        if col not in out.columns:
            # If the column doesn't exist, nothing can pass this predicate.
            return out.iloc[0:0].copy()

        try:
            val = float(raw_val)
        except Exception as e:
            raise ValueError(f"Predicate value for {key!r} must be numeric: {raw_val!r}") from e

        s = pd.to_numeric(out[col], errors="coerce")
        ok = s.notna()

        if op == "ge":
            ok &= s >= val
        elif op == "gt":
            ok &= s > val
        elif op == "le":
            ok &= s <= val
        elif op == "lt":
            ok &= s < val
        else:
            raise ValueError(f"Unsupported predicate op: {op!r}")

        mask &= ok

    return out.loc[mask].copy()

