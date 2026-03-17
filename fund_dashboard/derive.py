from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd


DDTier = Literal["Low", "Medium", "High", "Unknown"]


@dataclass(frozen=True)
class _RankRow:
    code: str
    score: float | None
    cagr3: float | None
    dd3: float | None


def _to_float(x) -> float | None:
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    if pd.isna(v):
        return None
    return v


def add_dd_percentile_and_tier(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adds:
      - dd_percentile: within-directory drawdown risk percentile (0 best / 100 worst)
      - dd_tier: Low/Medium/High/Unknown

    Spec-aligned rules:
      - percentile computed per `目录` over rows with numeric `近3年最大回撤(%)`
      - ordering: drawdown desc (closer to 0 is better)
      - ties: average position [a,b] -> (a+b)/2 (0-based)
      - N=1 -> 0
      - tiering uses unrounded dd_percentile:
          Low: [0,33], Medium: (33,66], High: (66,100]
      - missing/non-numeric drawdown -> dd_percentile null, dd_tier "Unknown"
    """
    if "目录" not in df.columns or "近3年最大回撤(%)" not in df.columns:
        raise KeyError("Required columns: 目录, 近3年最大回撤(%)")

    out = df.copy()
    out["dd_percentile"] = pd.NA
    out["dd_tier"] = "Unknown"

    # We compute per group and write back by index.
    for _, g in out.groupby("目录", dropna=False, sort=False):
        dd = pd.to_numeric(g["近3年最大回撤(%)"], errors="coerce")
        numeric_mask = dd.notna()
        idx_numeric = g.index[numeric_mask].tolist()
        if not idx_numeric:
            continue

        dd_numeric = dd.loc[idx_numeric]
        # sort drawdown descending (e.g. -10 better than -25)
        order = dd_numeric.sort_values(ascending=False, kind="mergesort")
        # positions are 0..N-1 in this ordered series (stable)
        positions = pd.Series(range(len(order)), index=order.index, dtype="float64")

        # average position for ties: group by drawdown value in the ordered list
        # Note: order is already sorted desc, so ties are contiguous.
        dd_values = order.values
        i = 0
        while i < len(dd_values):
            j = i
            while j + 1 < len(dd_values) and dd_values[j + 1] == dd_values[i]:
                j += 1
            if j > i:
                avg_pos = (i + j) / 2.0
                positions.loc[order.index[i : j + 1]] = avg_pos
            i = j + 1

        N = len(order)
        if N == 1:
            pct = pd.Series({order.index[0]: 0.0})
        else:
            pct = 100.0 * (positions / float(N - 1))

        out.loc[pct.index, "dd_percentile"] = pct

        # Tiering uses unrounded percentile.
        def _tier(p: float) -> DDTier:
            if p <= 33:
                return "Low"
            if p <= 66:
                return "Medium"
            return "High"

        tiers = pct.apply(lambda p: _tier(float(p)))
        out.loc[tiers.index, "dd_tier"] = tiers.astype("object")

    return out


def add_directory_rank(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adds:
      - dir_rank: 1..N within each `目录` for the full dataset (independent of filters)
      - dir_count: group size

    Ranking keys per spec:
      1) 评分 desc (missing/non-numeric after numeric)
      2) 近3年年化(%) desc (missing treated as -inf)
      3) 近3年最大回撤(%) desc (missing treated as -inf; drawdown negative => higher is better)
      4) 基金代码 asc (final stable tie-breaker for determinism)
    """
    required = ["目录", "基金代码"]
    for c in required:
        if c not in df.columns:
            raise KeyError(f"Required column: {c}")

    out = df.copy()
    out["dir_rank"] = pd.NA
    out["dir_count"] = pd.NA

    has_score = "评分" in out.columns
    has_cagr3 = "近3年年化(%)" in out.columns
    has_dd3 = "近3年最大回撤(%)" in out.columns

    for _, g in out.groupby("目录", dropna=False, sort=False):
        rows: list[_RankRow] = []
        for idx, row in g.iterrows():
            code = str(row["基金代码"])
            score = _to_float(row["评分"]) if has_score else None
            cagr3 = _to_float(row["近3年年化(%)"]) if has_cagr3 else None
            dd3 = _to_float(row["近3年最大回撤(%)"]) if has_dd3 else None
            rows.append(_RankRow(code=code, score=score, cagr3=cagr3, dd3=dd3))

        def _key(r: _RankRow):
            score_missing = r.score is None
            # For numeric scores: sort desc => use negative.
            score_part = float("-inf") if r.score is None else float(r.score)

            # Tie-breakers: missing treated as -inf, and sort desc.
            cagr_part = float("-inf") if r.cagr3 is None else float(r.cagr3)
            dd_part = float("-inf") if r.dd3 is None else float(r.dd3)

            # We want:
            # - numeric scores first
            # - then score desc, cagr desc, dd desc
            # - then code asc
            return (
                1 if score_missing else 0,
                -score_part if not score_missing else 0.0,
                -cagr_part,
                -dd_part,
                r.code,
            )

        rows_sorted = sorted(rows, key=_key)
        code_to_rank = {r.code: i + 1 for i, r in enumerate(rows_sorted)}
        count = len(rows_sorted)

        out.loc[g.index, "dir_count"] = count
        out.loc[g.index, "dir_rank"] = g["基金代码"].astype(str).map(code_to_rank)

    return out

