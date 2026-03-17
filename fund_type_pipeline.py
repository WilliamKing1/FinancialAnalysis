from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pandas as pd

import akshare as ak


def _today_str() -> str:
    return datetime.now().strftime("%Y%m%d")


def _read_json(path: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def _zfill_code(code: Any) -> str:
    return str(code).strip().zfill(6)


@dataclass(frozen=True)
class RiskFilter:
    min_sharpe: float
    max_dd_floor: float  # e.g. -30 means drawdown must be >= -30
    min_cagr_3y: float


@dataclass(frozen=True)
class Weights:
    w_sharpe: float
    w_3y: float
    w_1y: float
    w_dd: float


def _calc_period_return(nav_df: pd.DataFrame, years: float) -> float | None:
    """
    nav_df: columns ['净值日期','单位净值'], sorted ascending
    Returns: CAGR(%) for years>=1, simple for <1 (not used here).
    """
    if nav_df is None or len(nav_df) < 10:
        return None
    latest_date = nav_df["净值日期"].iloc[-1]
    target_date = latest_date - pd.Timedelta(days=int(years * 365))
    # find last nav on or before target_date
    hist = nav_df[nav_df["净值日期"] <= target_date]
    if len(hist) == 0:
        return None
    start_nav = float(hist["单位净值"].iloc[-1])
    end_nav = float(nav_df["单位净值"].iloc[-1])
    if start_nav <= 0:
        return None
    if years <= 1:
        return (end_nav / start_nav - 1) * 100
    return ((end_nav / start_nav) ** (1 / years) - 1) * 100


def _calculate_max_drawdown(nav_values: pd.Series) -> float | None:
    if nav_values is None or len(nav_values) < 2:
        return None
    peak = nav_values.expanding(min_periods=1).max()
    dd = (nav_values - peak) / peak
    return float(dd.min())


def _calculate_sharpe_ratio(returns: pd.Series, risk_free_rate: float = 0.018) -> float | None:
    if returns is None or len(returns) < 2:
        return None
    std = returns.std()
    if std == 0 or pd.isna(std):
        return None
    excess = returns - risk_free_rate / 252
    return float((252**0.5) * excess.mean() / std)


def _compute_metrics_for_code(code: str, *, min_history_days: int) -> dict[str, Any] | None:
    try:
        df = ak.fund_open_fund_info_em(symbol=code, indicator="单位净值走势")
    except Exception:
        return None
    if df is None or len(df) < min_history_days:
        return None

    try:
        df = df.copy()
        df["净值日期"] = pd.to_datetime(df["净值日期"])
        df = df.sort_values("净值日期")
        df["日收益率"] = df["单位净值"].pct_change()
    except Exception:
        return None

    window_df = df.tail(756)  # ~3y trading days
    returns = window_df["日收益率"].dropna()
    sharpe = _calculate_sharpe_ratio(returns)
    max_dd = _calculate_max_drawdown(window_df["单位净值"])

    r1 = _calc_period_return(df, 1)
    r3 = _calc_period_return(df, 3)

    return {
        "近1年收益(%)": None if r1 is None else round(r1, 2),
        "近3年年化(%)": None if r3 is None else round(r3, 2),
        "近3年最大回撤(%)": None if max_dd is None else round(max_dd * 100, 2),
        "夏普比率": None if sharpe is None else round(sharpe, 2),
        "数据天数": int(len(df)),
    }


def _get_manager_info_func():
    """
    Reuse the installed fund-screener skill's manager extractor if available.
    Falls back to None if skill isn't present.
    """
    skill_dir = os.path.expanduser("~/.agents/skills/fund-screener")
    try:
        import sys

        sys.path.insert(0, skill_dir)
        from fund_screener import get_fund_manager_info  # type: ignore

        def _mgr(code: str) -> str | None:
            info = get_fund_manager_info(code)
            if isinstance(info, dict):
                return info.get("基金经理") or info.get("姓名")
            return None

        return _mgr
    except Exception:
        return lambda _code: None


def build_candidates(
    *,
    config: dict[str, Any],
    out_dir: str,
    out_stem: str,
    force: bool,
) -> str:
    _ensure_dir(out_dir)
    out_path = os.path.join(out_dir, f"{out_stem}_{_today_str()}.csv")
    if os.path.exists(out_path) and not force:
        return out_path

    per_type = int(config["candidates"]["per_type"])
    delay = float(config["candidates"]["request_delay_s"])
    min_history_days = int(config["candidates"]["min_history_days"])
    types = list(config["types"])

    rows: list[dict[str, Any]] = []
    for t in types:
        pool = []
        # Use the skill's get_funds_by_type rules if present; otherwise fallback to fund rank filtering is out-of-scope.
        try:
            import sys

            skill_dir = os.path.expanduser("~/.agents/skills/fund-screener")
            sys.path.insert(0, skill_dir)
            from fund_screener import get_funds_by_type  # type: ignore

            pool = get_funds_by_type(t, max_funds=per_type)
        except Exception:
            pool = []

        if not pool:
            continue

        for i, (code, name, _ftype) in enumerate(pool, 1):
            code = _zfill_code(code)
            m = _compute_metrics_for_code(code, min_history_days=min_history_days)
            if not m:
                time.sleep(delay)
                continue
            rows.append(
                {
                    "目录": t,
                    "基金代码": code,
                    "基金名称": str(name),
                    **m,
                }
            )
            time.sleep(delay)

    df = pd.DataFrame(rows)
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    return out_path


def _risk_filter_for_type(config: dict[str, Any], t: str) -> RiskFilter:
    rf = config["risk_filters_relaxed_by_type"].get(t)
    if not rf:
        # reasonable default
        return RiskFilter(min_sharpe=0.7, max_dd_floor=-35.0, min_cagr_3y=-2.0)
    return RiskFilter(
        min_sharpe=float(rf["min_sharpe"]),
        max_dd_floor=float(rf["max_dd_floor"]),
        min_cagr_3y=float(rf["min_cagr_3y"]),
    )


def _weights_for_type(profile_cfg: dict[str, Any], t: str) -> Weights:
    w = profile_cfg.get(t) or profile_cfg.get("_default") or {}
    return Weights(
        w_sharpe=float(w.get("w_sharpe", 1.0)),
        w_3y=float(w.get("w_3y", 0.02)),
        w_1y=float(w.get("w_1y", 0.008)),
        w_dd=float(w.get("w_dd", 0.03)),
    )


def rank_profiles(
    *,
    config: dict[str, Any],
    candidates_csv: str,
    out_dir: str,
    top_n: int = 10,
) -> list[str]:
    _ensure_dir(out_dir)
    df = pd.read_csv(candidates_csv, dtype={"基金代码": str})
    df["基金代码"] = df["基金代码"].astype(str).str.zfill(6)
    for c in ["近1年收益(%)", "近3年年化(%)", "近3年最大回撤(%)", "夏普比率"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    mgr_fn = _get_manager_info_func()

    out_paths: list[str] = []
    for profile_name, profile_cfg in config["profiles"].items():
        parts: list[pd.DataFrame] = []
        for t, g in df.groupby("目录", sort=False):
            rf = _risk_filter_for_type(config, t)
            gg = g.dropna(subset=["夏普比率", "近3年最大回撤(%)"]).copy()
            gg = gg[gg["夏普比率"] >= rf.min_sharpe]
            gg = gg[gg["近3年最大回撤(%)"] >= rf.max_dd_floor]
            if "近3年年化(%)" in gg.columns:
                gg = gg[gg["近3年年化(%)"].fillna(-999) >= rf.min_cagr_3y]

            if len(gg) == 0:
                continue

            w = _weights_for_type(profile_cfg, t)
            gg["profile"] = profile_name
            gg["w_sharpe"] = w.w_sharpe
            gg["w_3y"] = w.w_3y
            gg["w_1y"] = w.w_1y
            gg["w_dd"] = w.w_dd
            gg["筛选规则"] = (
                f"Sharpe>={rf.min_sharpe}, 3YMaxDD>={rf.max_dd_floor}%, 3YCAGR>={rf.min_cagr_3y}%"
            )

            gg["评分"] = (
                w.w_sharpe * gg["夏普比率"].fillna(0)
                + w.w_3y * gg["近3年年化(%)"].fillna(0)
                + w.w_1y * gg["近1年收益(%)"].fillna(0)
                + w.w_dd * gg["近3年最大回撤(%)"].fillna(0)
            )
            gg = gg.sort_values(
                by=["评分", "夏普比率", "近3年最大回撤(%)", "近3年年化(%)", "近1年收益(%)"],
                ascending=[False, False, False, False, False],
            ).head(top_n)

            # fill managers for just the selected rows
            gg.insert(3, "基金经理", [mgr_fn(c) for c in gg["基金代码"].tolist()])
            parts.append(gg)

        out = pd.concat(parts, ignore_index=True) if parts else df.head(0)
        out_path = os.path.join(out_dir, f"按类型Top{top_n}_{profile_name}_评分排序_{_today_str()}.csv")
        out.to_csv(out_path, index=False, encoding="utf-8-sig")
        out_paths.append(out_path)

    return out_paths


def main() -> None:
    p = argparse.ArgumentParser(description="Fund type pipeline: candidates -> filters -> profile scoring")
    p.add_argument("--config", default="configs/fund_type_pipeline.json", help="JSON config path")
    p.add_argument("--out", default=None, help="Output directory (override config)")
    p.add_argument("--force-candidates", action="store_true", help="Recompute candidates even if today's CSV exists")
    p.add_argument("--top", type=int, default=10, help="Top N per type per profile")
    args = p.parse_args()

    cfg = _read_json(args.config)
    out_dir = args.out or cfg.get("outputs_dir", "outputs")

    candidates_csv = build_candidates(
        config=cfg,
        out_dir=out_dir,
        out_stem="按类型候选池_全量指标",
        force=bool(args.force_candidates),
    )
    outs = rank_profiles(config=cfg, candidates_csv=candidates_csv, out_dir=out_dir, top_n=int(args.top))

    print("Candidates:", candidates_csv)
    for pth in outs:
        print("Wrote:", pth)


if __name__ == "__main__":
    main()

