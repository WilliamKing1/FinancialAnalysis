# Fund Dashboard Report (HTML) — Design

Date: 2026-03-18  
Status: In review  
Audience: Self-use (fast exploration + precise filtering)

## Goal

Turn an input CSV (e.g., `按类型Top10_放宽版_均衡评分排序.csv`) into a **professional, friendly, local HTML dashboard** that makes it easy to:

- Quickly spot attractive funds by balancing **return** and **drawdown**
- Understand *why* a fund ranks highly (metrics + derived cues)
- Filter, compare, and export a shortlist

## Non-goals

- Building a hosted web app / multi-user system
- Persisting user state to a server
- Providing investment advice; this is presentation + exploration only

## Input Data

Primary input CSV columns (current shape):

- Identity: `目录`, `基金代码`, `基金名称`, `基金经理`
- Rules/metadata: `筛选规则`, `profile`
- Metrics: `近1年收益(%)`, `近3年年化(%)`, `近3年最大回撤(%)`, `夏普比率`
- Scoring: `评分` and weight columns `w_sharpe`, `w_3y`, `w_1y`, `w_dd`

Assumptions:

- Percent columns are already numeric percentages (e.g., 28.59 means 28.59%).
- Drawdown is negative (e.g., -16.51 means -16.51% max drawdown).
- `评分` is a sortable numeric composite score (higher is better).

## UX Overview (Chosen Direction)

Chosen layout: **Dashboard C, simplified** = **Main chart + Detail table only**.

### Top: Global Controls (sticky header)

- Dataset context: file name + row count + generation timestamp (if available)
- Filters:
  - `目录` multi-select
  - `profile` multi-select
  - Threshold sliders/inputs (quick filters):
    - `评分 >=`
    - `夏普比率 >=`
    - `近3年最大回撤(%) >=` (drawdown is negative; **higher / closer to 0 is better**, e.g. `-12 >= -20`)
    - `近3年年化(%) >=`
    - `近1年收益(%) >=` (optional)
  - Search box: fund code / name / manager
- Actions:
  - Reset filters
  - Export current filtered rows (CSV)

### Middle: Main Chart (primary exploration surface)

Default axes:

- **Y**: `近3年年化(%)` (higher is better)
- **X**: `近3年最大回撤(%)` (closer to 0 is better)

Encoding:

- Point size: `评分` (optionally toggle to fixed size)
- **Risk coloring**: based on drawdown percentile **within the same `目录`** (see “Derived Fields”)
  - Use color class or outline/glow to emphasize risk tier without conflicting with other encodings.

Interactions:

- Hover tooltip (rich, compact)
- Click to “lock” selection (keeps tooltip; highlights row in table)
- Box/lasso select (optional; if supported by chosen chart lib) to create a selection set that filters/highlights the table

### Bottom: Detail Table (precision filtering + export)

Default sort: `评分` desc.

Capabilities:

- Sort any numeric column
- Column visibility toggles
- Full-text search (code/name/manager)
- Row expand (accordion) for the “extra context” bundle (below)

Visible default columns:

- `基金代码`
- `基金名称` + `基金经理` (stacked)
- `近3年年化(%)`
- `近3年最大回撤(%)`
- `近1年收益(%)`
- `夏普比率`
- `评分`

## Tooltip + Row Expand (User-chosen defaults)

Both tooltip and row expand MUST include these defaults:

1) **近1年 & 近3年同时展示**  
2) **风险提示（回撤分位 / 颜色分级）**  
3) **同目录排名（口径：全量同目录）**

### “同目录排名” definition

- Rank is computed **within all rows of the same `目录` in the full dataset**, regardless of current filters.
- Ranking key: `评分` desc (tie-breaker: higher `近3年年化(%)`, then **higher** `近3年最大回撤(%)` (i.e., closer to 0)).

Tooltip should show:

- Fund identity (name, code, manager, directory)
- `近1年收益(%)`, `近3年年化(%)`, `近3年最大回撤(%)`, `夏普比率`, `评分`
- Drawdown percentile (e.g., P20) + risk tier label (e.g., Low/Med/High)
- Directory rank: `#k / N`

Row expand should add:

- Same tooltip content (repeated for scannability)
- Optional “details” blocks (collapsible):
  - `筛选规则` (full text)
  - `profile`
  - Scoring weights (`w_sharpe`, `w_3y`, `w_1y`, `w_dd`) and (if implemented) contribution breakdown

## Derived Fields & Computations

All derived fields must be reproducible from the CSV at render time.

### 1) Drawdown risk percentile (`dd_percentile`)

For each `目录`, compute a **within-directory drawdown risk percentile** from `近3年最大回撤(%)` (negative numbers; closer to 0 is lower risk) over rows in that directory **with a numeric `近3年最大回撤(%)`** (exclude missing/non-numeric from the percentile calculation; i.e., \(N\) counts only numeric drawdown rows).

- **Ordering**: sort drawdown **descending** (e.g., \(-10\%\) is better than \(-25\%\)).
- **Missing drawdown**: set `dd_percentile = null` and `dd_tier = "Unknown"`; exclude from chart if drawdown is required for the X axis.
- **Ties**: use **average position** of the tied block in the sorted list:
  - If tied rows occupy 0-based positions \([a, b]\) inclusive, then `rank0 = (a + b) / 2` (may be fractional).

**Percentile formula** (N = group size, best drawdown has `rank0 = 0`):

\[
dd\_percentile =
\begin{cases}
0 & N = 1 \\\\
100 \\times \\frac{rank0}{N - 1} & N > 1
\end{cases}
\]

**Interpretation**: `dd_percentile = 0` is **best / lowest risk** in its directory; `100` is **worst / highest risk**.

**Tier mapping (fixed thresholds)**:

- Low: \(0 \\le dd\\_percentile \\le 33\)
- Medium: \(33 < dd\\_percentile \\le 66\)
- High: \(66 < dd\\_percentile \\le 100\)

### 2) Directory rank (full dataset)

Within each directory, compute rank by:

1) `评分` desc
2) `近3年年化(%)` desc
3) `近3年最大回撤(%)` desc (closer to 0)

Expose `dir_rank` and `dir_count`.

Missing values:

- If `评分` is missing/non-numeric: rank these rows **after all numeric-`评分` rows** within the directory, and **order them among themselves** by `近3年年化(%)` desc, then `近3年最大回撤(%)` desc, then `基金代码` asc (as a stable final tie-breaker).
- For tie-breaker fields with missing values: treat missing as \(-\\infty\) for `近3年年化(%)` and \(-\\infty\) for `近3年最大回撤(%)` (i.e., worse than any numeric value).

## Visual Design Principles

- Prioritize **comparability** and **signal over decoration**
- Keep a clean, dense layout (self-use), but:
  - Use consistent number formatting
  - Use subtle color only for risk tier
  - Use tooltips/expanders to avoid wide tables

Number formatting:

- Percentages: show with 2 decimals, append `%`
- Sharpe: 2 decimals
- Score: 3 decimals (fixed)
- Ensure negative drawdown displays with a leading `-`
- Drawdown risk percentile display: round to nearest integer and show as `P{n}` (e.g., `P20`), where **lower is safer** (`P0` best)
- Tiering uses the unrounded `dd_percentile` value; rounding applies to display only.
- Avoid `-0.00%`: clamp values with absolute value < 0.005% to `0.00%`

## Error Handling & Data Quality

- Missing values:
  - If a metric is missing, keep the row but show `—` and exclude from chart if required by axes.
- Non-numeric parsing:
  - Coerce numeric columns; warn in-page with a small banner if many rows fail parsing.

## Export

Export **exactly the currently filtered rows** to a new CSV.

- **Columns**:
  - Include **all original CSV columns** in their original raw cell text.
  - Append derived columns at the end in this order: `dir_rank`, `dir_count`, `dd_percentile`, `dd_tier`.
- **Encoding/format**:
  - UTF-8 (no presentation formatting; do not add `%` suffixes or thousands separators).
  - Preserve raw numeric text as-is; derived numeric fields must be plain numbers (`dd_percentile` may be fractional).
- **File name**: `<input_basename>__filtered__YYYYMMDD-HHMMSS.csv` (local time).

## Implementation Notes (constraints for later planning)

- Must work as a local artifact (open via file or local server).
- Avoid heavy build systems if possible; prioritize a single HTML output + assets.
- Data size is small (order ~50 rows) so in-browser transforms are fine.

## Acceptance Criteria

- **Rendering**
  - Given the CSV, the HTML renders a scatter plot with X = `近3年最大回撤(%)` and Y = `近3年年化(%)` and a table containing the same row set.
- **Filtering semantics**
  - Numeric threshold filters keep rows where the parsed numeric value satisfies the predicate.
  - For `近3年最大回撤(%) >=`, because values are negative, the filter keeps rows with drawdown **closer to 0** (less negative), e.g. threshold `-15` keeps `-10` but excludes `-20`.
- **Export row order**
  - Exported CSV row order matches the **current table order** (after sort), not the original file order.
- **Tooltip defaults**
  - Hovering any plotted point shows: identity (name/code/manager/目录) + `近1年收益(%)`, `近3年年化(%)`, `近3年最大回撤(%)`, `夏普比率`, `评分` + `dd_percentile` displayed as `P{n}` + `dd_tier` + directory rank as `#k / N`.
- **Row expand defaults**
  - Expanding any table row shows the same defaults as the tooltip, plus `筛选规则`, `profile`, and weight columns (`w_sharpe`, `w_3y`, `w_1y`, `w_dd`) if present in the CSV.
- **Percentile + tier correctness**
  - For a given `目录` group of size N, `dd_percentile` is computed exactly per the formula in “Derived Fields”.
  - `dd_tier` maps from `dd_percentile` using the fixed thresholds.
  - Rows with missing/non-numeric `近3年最大回撤(%)` have `dd_percentile = null` and `dd_tier = "Unknown"`, and **do not affect** other rows’ \(N\) or percentiles within the same `目录`.
- **Ranking invariance**
  - Applying filters must **not change** any row’s `dir_rank`/`dir_count` values shown in tooltip/expand (they remain based on the full dataset).
- **Export correctness**
  - Exported CSV contains **exactly the filtered rows** and includes all original columns + appended derived columns (`dir_rank`, `dir_count`, `dd_percentile`, `dd_tier`) with no UI formatting.

