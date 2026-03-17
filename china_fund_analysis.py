from __future__ import annotations

import argparse
import json
import math
import os
import time
from dataclasses import dataclass
from datetime import datetime
from io import StringIO
from typing import Iterable

import pandas as pd

import akshare as ak
import requests
from bs4 import BeautifulSoup


UA_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Referer": "https://fund.eastmoney.com/",
}


def _norm_company(name: str | float | None) -> str | None:
    if name is None or (isinstance(name, float) and math.isnan(name)):
        return None
    s = str(name).strip()
    for suf in [
        "基金管理有限公司",
        "基金管理有限责任公司",
        "基金管理公司",
        "基金有限公司",
        "有限公司",
        "有限责任公司",
    ]:
        s = s.replace(suf, "")
    return s.replace(" ", "")


RANK_SYMBOLS = ["股票型", "混合型", "债券型", "指数型", "QDII", "FOF"]


@dataclass(frozen=True)
class Config:
    min_years: int = 3
    min_manager_years: float = 5.0
    manager_top_pct: float = 0.30  # interpreted as fund long-term top pct proxy
    min_star: float = 4.0
    min_score: float = 70.0
    fund_company_top_n: int = 20
    return_period: str = "近3年"
    score_period: str = "近3年"
    sharpe_period: str = "近3年"
    top_n_per_category: int = 10
    candidate_cap_per_category: int = 50


def _today_str() -> str:
    return datetime.now().strftime("%Y%m%d")


def _read_json(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)


def _safe_float(x) -> float | None:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    try:
        return float(x)
    except Exception:
        return None


def _with_retries(fn, *, tries: int = 4, base_sleep_s: float = 0.8, what: str = "request"):
    last_err = None
    for i in range(tries):
        try:
            return fn()
        except Exception as e:
            last_err = e
            time.sleep(base_sleep_s * (2**i))
    raise RuntimeError(f"{what} failed after {tries} tries: {last_err}") from last_err


def _fetch_rank_universe(symbols: Iterable[str]) -> pd.DataFrame:
    parts: list[pd.DataFrame] = []
    for s in symbols:
        df = _with_retries(lambda: ak.fund_open_fund_rank_em(symbol=s), what=f"rank {s}")
        df = df.copy()
        df["大类"] = s
        parts.append(df)
    uni = pd.concat(parts, ignore_index=True)
    uni.rename(columns={"基金简称": "基金名称"}, inplace=True)
    uni["基金代码"] = uni["基金代码"].astype(str).str.zfill(6)
    return uni


def _has_min_history(row: pd.Series, min_years: int) -> bool:
    # Eastmoney rank provides staged returns; if "近3年" exists, fund is at least ~3Y.
    # For "超过3年运营"，we treat "近3年" not-null as eligible.
    if min_years <= 1:
        return pd.notna(row.get("近1年"))
    if min_years <= 2:
        return pd.notna(row.get("近2年"))
    if min_years <= 3:
        return pd.notna(row.get("近3年"))
    # For >3Y we can only approximate with 近3年 in this pipeline.
    return pd.notna(row.get("近3年"))


def _fetch_fund_ratings() -> pd.DataFrame:
    def _fetch() -> pd.DataFrame:
        url = "https://fund.eastmoney.com/data/fundrating.html"
        r = requests.get(url, headers=UA_HEADERS, timeout=15)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, features="lxml")
        data_text = soup.find(name="div", attrs={"id": "fundinfo"}).find("script").string
        data_content = [
            item.split("|")
            for item in data_text.split("var")[6]
            .split("=")[1]
            .strip()
            .strip(";")
            .strip('"')
            .strip("|")
            .split("|_")
        ]
        temp_df = pd.DataFrame(data_content)
        temp_df.columns = [
            "基金代码",
            "基金名称",
            "类型",
            "基金经理",
            "-",
            "基金公司",
            "-",
            "5星评级家数",
            "-",
            "-",
            "招商证券",
            "-",
            "上海证券",
            "-",
            "晨星评级",
            "-",
            "济安金信",
            "-",
            "手续费",
            "-",
            "-",
            "-",
            "-",
            "-",
            "-",
            "-",
            "-",
        ]
        temp_df = temp_df[
            [
                "基金代码",
                "基金名称",
                "基金经理",
                "基金公司",
                "5星评级家数",
                "上海证券",
                "招商证券",
                "济安金信",
                "晨星评级",
                "手续费",
                "类型",
            ]
        ]
        temp_df["5星评级家数"] = pd.to_numeric(temp_df["5星评级家数"], errors="coerce")
        temp_df["上海证券"] = pd.to_numeric(temp_df["上海证券"], errors="coerce")
        temp_df["招商证券"] = pd.to_numeric(temp_df["招商证券"], errors="coerce")
        temp_df["济安金信"] = pd.to_numeric(temp_df["济安金信"], errors="coerce")
        temp_df["晨星评级"] = pd.to_numeric(temp_df["晨星评级"], errors="coerce")
        temp_df["手续费"] = (
            pd.to_numeric(temp_df["手续费"].astype(str).str.strip("%"), errors="coerce") / 100
        )
        temp_df["基金代码"] = temp_df["基金代码"].astype(str).str.zfill(6)
        return temp_df

    df = _with_retries(_fetch, what="fund ratings")
    df = df.rename(
        columns={
            "基金名称": "基金名称",
        }
    )
    return df


def _fetch_company_rank_topn(top_n: int) -> pd.DataFrame:
    def _fetch() -> pd.DataFrame:
        url = "https://fund.eastmoney.com/Company/home/gspmlist"
        r = requests.get(url, params={"fundType": "0"}, headers=UA_HEADERS, timeout=15)
        r.raise_for_status()
        temp_df = pd.read_html(StringIO(r.text))[0]
        if "相关链接" in temp_df.columns:
            del temp_df["相关链接"]
        if "天相评级" in temp_df.columns:
            del temp_df["天相评级"]
        temp_df.columns = [
            "序号",
            "基金公司",
            "成立时间",
            "全部管理规模",
            "全部基金数",
            "全部经理数",
        ]
        expanded_df = temp_df["全部管理规模"].astype(str).str.split(" ", expand=True)
        temp_df["全部管理规模"] = expanded_df.iloc[:, 0].str.replace(",", "")
        temp_df["更新日期"] = expanded_df.iloc[:, 1]
        temp_df["全部管理规模"] = pd.to_numeric(temp_df["全部管理规模"], errors="coerce")
        temp_df["全部基金数"] = pd.to_numeric(temp_df["全部基金数"], errors="coerce")
        temp_df["全部经理数"] = pd.to_numeric(temp_df["全部经理数"], errors="coerce")
        temp_df["成立时间"] = pd.to_datetime(temp_df["成立时间"], errors="coerce").dt.date
        return temp_df

    df = _with_retries(_fetch, what="fund company rank")
    df["基金公司_norm"] = df["基金公司"].apply(_norm_company)
    return df.head(top_n).copy()


def _fetch_manager_table() -> pd.DataFrame:
    df = _with_retries(lambda: ak.fund_manager_em(), what="fund manager table")
    df = df.rename(
        columns={
            "姓名": "基金经理",
            "所属公司": "基金公司",
            "现任基金代码": "基金代码",
            "累计从业时间": "经理从业年限",
            "现任基金最佳回报": "经理现任最佳回报(%)",
        }
    )
    df["基金代码"] = df["基金代码"].astype(str).str.zfill(6)
    # A fund can have multiple managers; aggregate to one row per fund code.
    df = (
        df.groupby("基金代码", as_index=False)
        .agg(
            {
                "经理从业年限": "max",
                "经理现任最佳回报(%)": "max",
                "基金经理": lambda s: ",".join(pd.unique(s.dropna().astype(str))),
            }
        )
        .reset_index(drop=True)
    )
    return df


def _calc_manager_top_pct(manager_df: pd.DataFrame) -> pd.DataFrame:
    # Build a per-manager score proxy: max "best return" among their current funds.
    exploded = manager_df.assign(基金经理=manager_df["基金经理"].astype(str).str.split(","))\
        .explode("基金经理")
    tmp = (
        exploded.groupby("基金经理", as_index=False)["经理现任最佳回报(%)"]
        .max()
        .rename(columns={"经理现任最佳回报(%)": "经理现任最佳回报max(%)"})
    )
    tmp["经理现任最佳回报分位(越小越好)"] = tmp["经理现任最佳回报max(%)"].rank(
        method="average", ascending=False, pct=True
    )
    return tmp


def _xq_analysis_cached(code: str, cache: dict, timeout: float = 10.0) -> pd.DataFrame:
    if code in cache:
        return pd.DataFrame(cache[code])
    df = _with_retries(
        lambda: ak.fund_individual_analysis_xq(code, timeout=timeout),
        what=f"xq analysis {code}",
        tries=2,
        base_sleep_s=1.0,
    )
    cache[code] = df.to_dict(orient="records")
    return df


def _extract_xq_metrics(xq_df: pd.DataFrame, score_period: str, sharpe_period: str) -> dict:
    def pick(period: str, col: str) -> float | None:
        sub = xq_df.loc[xq_df["周期"] == period, col]
        if sub.empty:
            return None
        return _safe_float(sub.iloc[0])

    return {
        f"{score_period}-风险收益评分": pick(score_period, "较同类风险收益比"),
        f"{sharpe_period}-年化夏普": pick(sharpe_period, "年化夏普比率"),
        f"{sharpe_period}-最大回撤": pick(sharpe_period, "最大回撤"),
    }


def run(config: Config, out_dir: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    os.makedirs(out_dir, exist_ok=True)

    # 1) Universe
    uni = _fetch_rank_universe(RANK_SYMBOLS)
    uni = uni[uni["基金代码"].notna()].copy()
    uni["基金代码"] = uni["基金代码"].astype(str).str.zfill(6)
    for c in ["近1年", "近2年", "近3年", "近5年", "成立来"]:
        if c in uni.columns:
            uni[c] = pd.to_numeric(uni[c], errors="coerce")
    uni = uni[uni.apply(lambda r: _has_min_history(r, config.min_years), axis=1)].copy()

    # 2) Ratings (stars) + companies
    rating_df = _fetch_fund_ratings()
    company_top = _fetch_company_rank_topn(config.fund_company_top_n)
    company_top_set = set(company_top["基金公司_norm"].dropna().astype(str).tolist())

    merged = uni.merge(
        rating_df[
            [
                "基金代码",
                "基金经理",
                "基金公司",
                "类型",
                "5星评级家数",
                "晨星评级",
                "上海证券",
                "招商证券",
                "济安金信",
            ]
        ],
        on="基金代码",
        how="left",
        suffixes=("", "_rating"),
    )

    merged["晨星评级"] = pd.to_numeric(merged["晨星评级"], errors="coerce")
    merged["基金公司_norm"] = merged["基金公司"].apply(_norm_company)
    merged = merged[merged["基金公司_norm"].astype(str).isin(company_top_set)].copy()
    merged = merged[merged["晨星评级"] >= config.min_star].copy()

    # 3) Manager constraints
    mgr_df = _fetch_manager_table()
    mgr_rank_df = _calc_manager_top_pct(mgr_df)
    # map each fund code to the best (lowest) manager pct among its managers
    mgr_pct = (
        mgr_df.assign(基金经理=mgr_df["基金经理"].astype(str).str.split(","))
        .explode("基金经理")
        .merge(mgr_rank_df[["基金经理", "经理现任最佳回报分位(越小越好)"]], on="基金经理", how="left")
        .groupby("基金代码", as_index=False)["经理现任最佳回报分位(越小越好)"]
        .min()
    )
    mgr_df = mgr_df.merge(mgr_pct, on="基金代码", how="left")

    merged = merged.merge(
        mgr_df[
            [
                "基金代码",
                "经理从业年限",
                "经理现任最佳回报(%)",
                "经理现任最佳回报分位(越小越好)",
            ]
        ],
        on="基金代码",
        how="left",
    )
    merged["经理从业年限"] = pd.to_numeric(merged["经理从业年限"], errors="coerce")
    merged = merged[merged["经理从业年限"] >= config.min_manager_years].copy()
    # Proxy for "长期排名前30%": use fund's 近3年收益在同大类内的分位
    merged["基金长期收益分位(越小越好)"] = merged.groupby("大类")[config.return_period].rank(
        method="average", ascending=False, pct=True
    )
    merged = merged[merged["基金长期收益分位(越小越好)"] <= config.manager_top_pct].copy()

    if merged.empty:
        empty_top = pd.DataFrame(
            columns=[
                "大类",
                "基金代码",
                "基金名称",
                "基金公司",
                "基金经理",
                "综合得分",
            ]
        )
        out_path = os.path.join(
            out_dir,
            f"按大类Top10_近3年收益_夏普_评分_公司Top{config.fund_company_top_n}_{_today_str()}.csv",
        )
        empty_top.to_csv(out_path, index=False, encoding="utf-8-sig")
        full_path = os.path.join(out_dir, f"候选池_全量明细_{_today_str()}.csv")
        empty_top.to_csv(full_path, index=False, encoding="utf-8-sig")
        return empty_top, empty_top

    # 4) XQ metrics (score + sharpe) with cache
    cache_path = os.path.join(out_dir, "xq_analysis_cache.json")
    xq_cache = _read_json(cache_path)

    enriched_rows = []
    for cat, g in merged.groupby("大类", dropna=False):
        g = g.sort_values(by=[config.return_period], ascending=False).head(
            config.candidate_cap_per_category
        )
        for _, row in g.iterrows():
            code = str(row["基金代码"]).zfill(6)
            try:
                xq_df = _xq_analysis_cached(code, xq_cache, timeout=20.0)
                metrics = _extract_xq_metrics(
                    xq_df, score_period=config.score_period, sharpe_period=config.sharpe_period
                )
            except Exception:
                metrics = {
                    f"{config.score_period}-风险收益评分": None,
                    f"{config.sharpe_period}-年化夏普": None,
                    f"{config.sharpe_period}-最大回撤": None,
                }
            enriched_rows.append({**row.to_dict(), **metrics})
            # Danjuan endpoints can rate-limit; keep a conservative pace.
            time.sleep(0.8)

    _write_json(cache_path, xq_cache)

    enriched = pd.DataFrame(enriched_rows)
    enriched[f"{config.score_period}-风险收益评分"] = pd.to_numeric(
        enriched[f"{config.score_period}-风险收益评分"], errors="coerce"
    )
    enriched[f"{config.sharpe_period}-年化夏普"] = pd.to_numeric(
        enriched[f"{config.sharpe_period}-年化夏普"], errors="coerce"
    )
    enriched = enriched[enriched[f"{config.score_period}-风险收益评分"] >= config.min_score].copy()

    # 5) Composite ranking (return + sharpe factors)
    enriched["因子_收益"] = enriched[config.return_period].rank(
        method="average", ascending=False, pct=True
    )
    enriched["因子_夏普"] = enriched[f"{config.sharpe_period}-年化夏普"].rank(
        method="average", ascending=False, pct=True
    )
    # higher is better; composite = mean of factor percentiles (invert pct ranks)
    enriched["综合得分"] = (1 - enriched["因子_收益"] + 1 - enriched["因子_夏普"]) / 2

    # Output top10 per category
    top_parts = []
    for cat, g in enriched.groupby("大类", dropna=False):
        g = g.sort_values(by=["综合得分"], ascending=False).head(config.top_n_per_category)
        top_parts.append(g)
    top_df = pd.concat(top_parts, ignore_index=True) if top_parts else enriched.head(0)

    # Add company rank number for readability
    top_df = top_df.merge(
        company_top[["序号", "基金公司", "全部管理规模", "更新日期"]].rename(
            columns={
                "序号": "基金公司规模排名",
                "全部管理规模": "基金公司全部管理规模",
                "更新日期": "基金公司规模更新日期",
            }
        ),
        on="基金公司",
        how="left",
    )

    cols = [
        "大类",
        "基金代码",
        "基金名称",
        "基金公司",
        "基金公司规模排名",
        "基金经理",
        "经理从业年限",
        "经理现任最佳回报(%)",
        "经理现任最佳回报分位(越小越好)",
        "基金长期收益分位(越小越好)",
        "晨星评级",
        "5星评级家数",
        config.return_period,
        f"{config.score_period}-风险收益评分",
        f"{config.sharpe_period}-年化夏普",
        f"{config.sharpe_period}-最大回撤",
        "综合得分",
    ]
    cols = [c for c in cols if c in top_df.columns]
    top_out = top_df[cols].copy()

    out_path = os.path.join(out_dir, f"按大类Top10_近3年收益_夏普_评分_公司Top{config.fund_company_top_n}_{_today_str()}.csv")
    top_out.to_csv(out_path, index=False, encoding="utf-8-sig")

    full_path = os.path.join(out_dir, f"候选池_全量明细_{_today_str()}.csv")
    enriched.to_csv(full_path, index=False, encoding="utf-8-sig")

    return top_out, enriched


def main() -> None:
    p = argparse.ArgumentParser(description="China Fund Analysis: multi-factor fund screener")
    p.add_argument("--out", default="outputs", help="Output directory")
    p.add_argument("--min-years", type=int, default=3, help="Minimum operating years (approx via staged returns)")
    p.add_argument("--min-manager-years", type=float, default=5.0, help="Minimum manager experience years")
    p.add_argument("--manager-top-pct", type=float, default=0.30, help="Manager proxy ranking top pct (<=)")
    p.add_argument("--min-star", type=float, default=4.0, help="Min Morningstar stars from Eastmoney rating page")
    p.add_argument("--min-score", type=float, default=70.0, help="Min XQ risk-return score")
    p.add_argument("--company-top", type=int, default=20, help="Top-N fund companies by AUM rank")
    p.add_argument("--top", type=int, default=10, help="Top-N funds per category to output")
    p.add_argument(
        "--candidate-cap",
        type=int,
        default=50,
        help="Max candidates per category to fetch XQ metrics for (speed knob)",
    )
    args = p.parse_args()

    cfg = Config(
        min_years=args.min_years,
        min_manager_years=args.min_manager_years,
        manager_top_pct=args.manager_top_pct,
        min_star=args.min_star,
        min_score=args.min_score,
        fund_company_top_n=args.company_top,
        top_n_per_category=args.top,
        candidate_cap_per_category=args.candidate_cap,
    )
    top_df, _ = run(cfg, args.out)
    print(top_df)


if __name__ == "__main__":
    main()

