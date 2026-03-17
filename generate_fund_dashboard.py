from __future__ import annotations

import argparse
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from fund_dashboard.derive import add_dd_percentile_and_tier, add_directory_rank
from fund_dashboard.io import LoadedData, load_csv_dual
from fund_dashboard.report import ReportPayload, build_html


DERIVED_APPEND_ORDER = ["dir_rank", "dir_count", "dd_percentile", "dd_tier"]


def _basename_no_ext(p: str) -> str:
    return Path(p).name.rsplit(".", 1)[0]


def _as_row_schema(*, loaded: LoadedData, derived_df: pd.DataFrame) -> list[dict[str, Any]]:
    raw = loaded.raw_df
    num = loaded.num_df

    # Keyed by stable identity: 目录|基金代码 (both come from raw)
    rows: list[dict[str, Any]] = []
    for i in range(len(raw)):
        raw_row = raw.iloc[i].to_dict()

        directory = raw_row.get("目录") or ""
        code = raw_row.get("基金代码") or ""
        key = f"{directory}|{code}"

        num_row: dict[str, Any] = {}
        for c in num.columns:
            v = num.iloc[i][c]
            num_row[c] = None if pd.isna(v) else float(v)

        drow = derived_df.iloc[i]
        derived = {
            "dir_rank": None if pd.isna(drow.get("dir_rank")) else int(drow["dir_rank"]),
            "dir_count": None if pd.isna(drow.get("dir_count")) else int(drow["dir_count"]),
            "dd_percentile": None if pd.isna(drow.get("dd_percentile")) else float(drow["dd_percentile"]),
            "dd_tier": str(drow.get("dd_tier")) if pd.notna(drow.get("dd_tier")) else "Unknown",
        }

        rows.append({"key": key, "raw": raw_row, "num": num_row, "derived": derived})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Input CSV path")
    ap.add_argument("--output", required=True, help="Output HTML path")
    args = ap.parse_args()

    loaded = load_csv_dual(args.input)

    # Derivations run on a merged frame that includes raw columns (for grouping) and numeric columns.
    merged = loaded.raw_df.copy()
    for c in loaded.num_df.columns:
        merged[c] = loaded.num_df[c]

    derived = add_directory_rank(add_dd_percentile_and_tier(merged))

    payload = ReportPayload(
        meta={
            "generatedAt": datetime.now().isoformat(timespec="seconds"),
            "inputPath": os.path.abspath(loaded.input_path),
            "inputBasename": _basename_no_ext(loaded.input_path),
        },
        columns=loaded.columns,
        rows=_as_row_schema(loaded=loaded, derived_df=derived),
    )

    html = build_html(payload)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    print(f"Saved: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

