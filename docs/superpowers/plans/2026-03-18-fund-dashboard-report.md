# Fund Dashboard Report (HTML) Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate a local, self-contained HTML dashboard from a fund screening CSV, with an interactive scatter plot (3Y annualized return vs 3Y max drawdown), a sortable/filterable table, deterministic derived fields (drawdown percentile/tier + directory rank), and CSV export of filtered rows.

**Architecture:** A small Python library computes derived fields + builds a single HTML report embedding the data and lightweight JS for filtering/export. The report works offline and does not require a backend.

**Tech Stack:** Python 3, pandas; single-file HTML with inline CSS/JS; Plotly.js (vendored minified file in repo and inlined into HTML); pytest for deterministic computation tests; Node built-in test runner for JS semantics tests.

---

## Spec reference

- Design spec: `docs/superpowers/specs/2026-03-18-fund-dashboard-report-design.md`

## Scope check

Single subsystem: “CSV → local interactive HTML report”. No decomposition required.

## Planned file structure

**New**

- `fund_dashboard/__init__.py`: package entry; exports key functions.
- `fund_dashboard/io.py`: CSV load + numeric coercion helpers.
- `fund_dashboard/derive.py`: derived fields:
  - `dd_percentile`, `dd_tier`
  - `dir_rank`, `dir_count`
- `fund_dashboard/filtering.py`: shared filter parsing semantics (>= on negative drawdown).
- `fund_dashboard/report.py`: HTML assembly (template + embedded data + JS).
- `fund_dashboard/assets/dashboard.css`: minimal styling (dense, self-use) **(source template; will be inlined into output HTML)**.
- `fund_dashboard/assets/dashboard.js`: chart + table + export logic **(source template; will be inlined into output HTML)**.
- `fund_dashboard/assets/model.js`: pure functions for filtering/sorting/export (so we can unit test JS semantics).
- `fund_dashboard/vendor/plotly.min.js`: vendored Plotly.js (minified) **(inlined into output HTML)**.
- `generate_fund_dashboard.py`: CLI entrypoint (reads input CSV → writes HTML + optional filtered CSV export).
- `tests/test_derive.py`: percentile/tier/rank determinism tests.
- `tests/test_filtering.py`: threshold semantics tests (esp. drawdown >=).
- `js_tests/test_filtering.mjs`: JS unit tests for filter semantics (must match spec).
- `js_tests/test_export.mjs`: JS unit tests for CSV export (raw text + derived column append order + row order).
- `pytest.ini`: pytest configuration (optional but recommended).

**Modify**

- `.gitignore` (optional): add `.superpowers/` (if you decide to init git later).
- `FUND_TYPE_PIPELINE.md` (optional): add a section “Generate dashboard report”.

## Execution prerequisites (one-time)

- If not already installed in your venv:
  - `pandas`
  - `pytest` (tests)
  - `plotly` (if using fully self-contained plotly HTML generation)

> Note: repo is currently not a git repo. Steps that say “Commit” should be interpreted as “Commit if/when git is initialized”.

---

### Task 1: Create a minimal, testable core for derived fields

**Files:**
- Create: `fund_dashboard/__init__.py`
- Create: `fund_dashboard/derive.py`
- Test: `tests/test_derive.py`

- [ ] **Step 1: Write failing tests for `dd_percentile`**

```python
import pandas as pd

from fund_dashboard.derive import add_dd_percentile_and_tier


def test_dd_percentile_excludes_missing_from_n_and_marks_unknown():
    df = pd.DataFrame(
        {
            "目录": ["A", "A", "A", "A"],
            "基金代码": ["000001", "000002", "000003", "000004"],
            "近3年最大回撤(%)": [-10.0, -20.0, None, -20.0],
        }
    )
    out = add_dd_percentile_and_tier(df)

    # Missing drawdown -> null percentile + Unknown tier
    row_missing = out[out["基金代码"] == "000003"].iloc[0]
    assert pd.isna(row_missing["dd_percentile"])
    assert row_missing["dd_tier"] == "Unknown"

    # Percentiles computed with N=3 numeric values (not 4)
    # Sorted desc drawdown: -10 (best), -20/-20 (tied worst)
    # best rank0=0 => 0
    best = out[out["基金代码"] == "000001"].iloc[0]
    assert best["dd_percentile"] == 0
    assert best["dd_tier"] == "Low"
```

- [ ] **Step 2: Add failing tests for tie handling (average positions)**

```python
def test_dd_percentile_ties_use_average_position():
    df = pd.DataFrame(
        {
            "目录": ["A", "A", "A"],
            "基金代码": ["1", "2", "3"],
            "近3年最大回撤(%)": [-10.0, -20.0, -20.0],
        }
    )
    out = add_dd_percentile_and_tier(df).set_index("基金代码")
    # N=3 numeric. Positions: -10 at 0; the two -20 occupy [1,2] => rank0=1.5
    assert out.loc["2", "dd_percentile"] == 100 * (1.5 / (3 - 1))
    assert out.loc["3", "dd_percentile"] == 100 * (1.5 / (3 - 1))
```

- [ ] **Step 2.5: Add failing test for N=1 edge case**

```python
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
```

- [ ] **Step 3: Add failing tests for directory ranking (`dir_rank`)**

```python
from fund_dashboard.derive import add_directory_rank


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

    # Same score -> higher 3y annualized wins
    assert out.loc["000001", "dir_rank"] == 1
    assert out.loc["000002", "dir_rank"] == 2

    # Missing score ranked after numeric score rows
    assert out.loc["000003", "dir_rank"] == 3
    assert out.loc["000003", "dir_count"] == 3
```

- [ ] **Step 4: Implement minimal `fund_dashboard/derive.py` to pass tests**
  - Implement:
    - `add_dd_percentile_and_tier(df: pd.DataFrame) -> pd.DataFrame`
    - `add_directory_rank(df: pd.DataFrame) -> pd.DataFrame`
  - Follow the spec definitions exactly:
    - `dd_percentile` computed per-directory on numeric drawdown only
    - Ties use average position \([a,b] -> (a+b)/2\)
    - Tier thresholds: Low/Medium/High using unrounded percentile
    - `dir_rank` computed per-directory over full dataset (not filtered subset)
    - Missing `评分` ranks after numeric, then by 3Y annualized desc, drawdown desc, then code asc
    - Missing tie-breakers (`近3年年化(%)`, `近3年最大回撤(%)`) are treated as \(-\\infty\) within ranking comparisons (worse than any numeric value)
    - **Final stability rule**: for *all* ranking comparisons (including numeric-`评分` ties), use `基金代码` asc as the final tie-breaker to ensure deterministic ranks.

- [ ] **Step 5: Run tests**

Run: `pytest -q`  
Expected: PASS

- [ ] **Step 6: Commit (optional)**

```bash
git add fund_dashboard tests
git commit -m "feat: add deterministic derived metrics for dashboard"
```

---

### Task 2: Define filter semantics as reusable functions

**Files:**
- Create: `fund_dashboard/filtering.py`
- Test: `tests/test_filtering.py`

- [ ] **Step 1: Write failing tests for threshold semantics**

```python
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
```

- [ ] **Step 2: Implement `apply_thresholds`**
  - Parse a dict of predicates (e.g., `col__ge`, `col__le`)
  - Coerce numeric comparisons safely (non-numeric -> excluded for that predicate)
  - Ensure semantics match spec acceptance criteria

- [ ] **Step 3: Run tests**

Run: `pytest -q`  
Expected: PASS

- [ ] **Step 4: Commit (optional)**

```bash
git add fund_dashboard/filtering.py tests/test_filtering.py
git commit -m "feat: add reusable filtering semantics for dashboard"
```

---

### Task 2.5: Preserve raw CSV text while supporting numeric parsing

**Files:**
- Create: `fund_dashboard/io.py`
- Test: (covered indirectly by JS export tests + Python derive/filter tests)

- [ ] **Step 1: Define a “raw vs parsed” row model**
  - Read CSV with `dtype=str` to preserve **raw cell text** for every original column.
  - Create a second “parsed” view for numeric operations (filtering/sorting/charting) by coercing only the numeric metric columns:
    - `近1年收益(%)`, `近3年年化(%)`, `近3年最大回撤(%)`, `夏普比率`, `评分`, `w_sharpe`, `w_3y`, `w_1y`, `w_dd`
  - Keep both available in the in-memory model (e.g., `raw_df` + `parsed_df` keyed by `基金代码` + `目录`).

- [ ] **Step 2: Add a tiny smoke check script (optional)**
  - Confirm that `"28.59"` stays `"28.59"` in raw and becomes `28.59` in parsed.

- [ ] **Step 3: Commit (optional)**

```bash
git add fund_dashboard/io.py
git commit -m "feat: preserve raw csv text alongside parsed numeric columns"
```

---

### Task 3: Build the HTML report skeleton (chart + table + tooltips)

**Files:**
- Create: `fund_dashboard/report.py`
- Create: `fund_dashboard/assets/dashboard.css`
- Create: `fund_dashboard/assets/dashboard.js`
- Create: `generate_fund_dashboard.py`

- [ ] **Step 1: Decide “offline mode” strategy for Plotly**
  - Decision (lock it in): **output is a single self-contained HTML file** that embeds:
    - dataset JSON
    - CSS (inline `<style>`)
    - JS (inline `<script>`)
    - Plot library: **inline vendored `fund_dashboard/vendor/plotly.min.js`** (single-file, offline)
  - Implementation constraint: `fund_dashboard/assets/*.css|js` exist as readable sources, but `fund_dashboard/report.py` MUST inline them into the final HTML output.

- [ ] **Step 1.2: Vendor Plotly.js once**
  - Add `fund_dashboard/vendor/plotly.min.js` to the repo (pinned version in filename or a note at top).
  - Verify dashboard works offline (airplane mode) using the generated HTML.

- [ ] **Step 2: Implement a first “static but correct” HTML**
  - Reads CSV → computes derived fields → writes HTML with:
    - Title + dataset metadata
    - Placeholder chart container
    - Sticky global controls (structure only; wired in later):
      - `目录` multi-select
      - `profile` multi-select
      - numeric thresholds for `评分`, `夏普比率`, `近3年最大回撤(%)`, `近3年年化(%)`, optional `近1年收益(%)`
      - Reset + Export buttons
    - Table rendering all rows with **default visible columns** and **default sort**
  - No interactivity yet; aim for correct structure.

- [ ] **Step 2.2: Lock the Python→JSON→JS row schema (contract)**
  - Embed:
    - `window.__DASHBOARD_COLUMNS__ = [...]` (original CSV header columns in exact input order)
    - `window.__DASHBOARD_ROWS__ = [...]` where each element is:

```js
{
  "key": "目录|基金代码",              // stable row key
  "raw": { /* all original CSV columns as raw cell text */ },
  "num": { /* parsed numeric values for selected numeric columns (Number or null) */ },
  "derived": {
    "dir_rank": 1,
    "dir_count": 10,
    "dd_percentile": 12.5,          // Number or null
    "dd_tier": "Low"                // "Low"|"Medium"|"High"|"Unknown"
  }
}
```

  - `raw` must include every original CSV column exactly as read (for export).
  - `num` must include at minimum:
    - `近1年收益(%)`, `近3年年化(%)`, `近3年最大回撤(%)`, `夏普比率`, `评分`
  - Chart uses `num.近3年年化(%)` (Y) and `num.近3年最大回撤(%)` (X); rows missing either are excluded from chart but remain in table.
  - Sorting/filtering uses `num` values; tooltip/table display uses formatted `num` + `derived`, plus identity fields from `raw`.

- [ ] **Step 2.3: Define the set relationship explicitly (prevents ambiguity)**
  - Table row set = rows passing `state.filters` (even if missing chart axes).
  - Chart point set = table row set restricted to rows where both X and Y numeric values are present.
  - Export row set = **table row set**, ordered by the current table sort.

  Defaults (must match spec):
  - Table default sort: `评分` desc
  - Default visible columns:
    - `基金代码`
    - `基金名称` + `基金经理` (stacked)
    - `近3年年化(%)`
    - `近3年最大回撤(%)`
    - `近1年收益(%)`
    - `夏普比率`
    - `评分`

- [ ] **Step 3: Add hover tooltip content (matches spec)**
  - Ensure tooltip includes:
    - identity + key metrics
    - `dd_percentile` as `P{n}` (rounded display)
    - `dd_tier`
    - `#k / N` directory rank

- [ ] **Step 4: Add table sorting + search**
  - Implement client-side sorting for numeric columns.
  - Implement search box for code/name/manager.
  - Add column visibility toggles (spec requirement).

- [ ] **Step 4.2: Introduce a single source-of-truth UI state model**
  - Create a JS `state` object that holds:
    - `filters` (directory/profile/search/numeric thresholds)
    - `sort` (column + direction; default `评分` desc)
    - `visibleColumns`
    - `selection` (optional clicked point; box/lasso brush is explicitly deferred unless added later)
  - Ensure chart rendering, table rendering, and export all derive from the same `state` + data model.
  - Define missing numeric sort behavior (deterministic):
    - Missing numeric values sort to bottom for desc and top for asc (pick one and lock it; recommend bottom always).
    - Stable final tie-breaker for equal keys: `基金代码` asc.

- [ ] **Step 4.5: Wire up sticky global controls**
  - `目录` and `profile` multi-select filter both chart + table
  - Numeric thresholds apply to parsed numeric values:
    - For `近3年最大回撤(%) >=`, keep values closer to 0 (less negative)
  - Reset restores default filters + default sort
  - Export triggers “current filtered rows” export (see Task 4)
  - Ensure missing/non-numeric values are handled consistently:
    - For a predicate on a column, if the row’s parsed numeric value is missing, the row does **not** pass that predicate.

- [ ] **Step 4.6: Add JS unit tests for filtering semantics (UI truth)**
  - Implement pure functions in `fund_dashboard/assets/model.js`:
    - `applyFilters(rows, filters)`
    - `applySort(rows, sort)`
    - `buildExportCsv(rows, columnOrder, derivedAppendOrder)`
  - Add `js_tests/test_filtering.mjs` using Node’s built-in test runner to validate:
    - drawdown `>=` keeps values closer to 0
    - missing numeric fails predicate
  - Run:

```bash
node --test js_tests/test_filtering.mjs
```

Expected: PASS

- [ ] **Step 5: Add row expand (“details”)**
  - Expanded panel must include:
    - the same fields as tooltip (repeat)
    - `筛选规则`, `profile`, and weights columns if present

- [ ] **Step 6: Add risk tier coloring**
  - Use unrounded `dd_percentile` for tier thresholds.
  - Apply tier style to point outline/glow (not background fill).

- [ ] **Step 6.5: Implement number formatting rules (spec alignment)**
  - Implement a shared formatter module/function used by both tooltip + table cells:
    - Percent columns: 2 decimals + `%`
    - Sharpe: 2 decimals
    - Score: 3 decimals (fixed)
    - Clamp values with abs < 0.005% to `0.00%` (avoid `-0.00%`)
    - `dd_percentile` display: rounded integer `P{n}`; tiering uses unrounded numeric

- [ ] **Step 6.7: Add parse-quality warning banner**
  - Compute parse-failure rates for the numeric columns that matter to UX:
    - Chart axes: `近3年年化(%)`, `近3年最大回撤(%)`
    - Filters/sort: `评分`, `夏普比率`, optional `近1年收益(%)`
  - Define “many parse failures” as: **> 10%** of rows have non-numeric values in any of these columns.
  - Render a small banner at top of report summarizing:
    - which columns have high failure rates
    - counts like `12/50 rows failed to parse 近3年最大回撤(%)`

- [ ] **Step 7: Manual verification**

Run:

```bash
.venv/bin/python generate_fund_dashboard.py \
  --input "按类型Top10_放宽版_均衡评分排序.csv" \
  --output "outputs/fund_dashboard__balanced.html"
```

Expected:
- HTML opens locally
- Chart shows points (X drawdown, Y 3Y annualized), excluding rows missing X/Y
- Tooltip content matches spec
- Table shows rows and can sort/search
  - Rows missing X/Y remain visible in table (as `—`) but are not plotted

- [ ] **Step 8: Commit (optional)**

```bash
git add fund_dashboard generate_fund_dashboard.py
git commit -m "feat: generate interactive HTML dashboard report"
```

---

### Task 4: Export filtered rows to CSV (matching table order)

**Files:**
- Create: `fund_dashboard/export.py` (or implement in `report.py`/JS if export is client-only)
- Test: `js_tests/test_export.mjs`

- [ ] **Step 1: Write failing export tests**
  - Ensure exported CSV:
    - Contains exactly the filtered rows
    - Includes all original columns + derived columns appended in order
    - Preserves current table sort order
  - Ensure derived columns are appended in this exact order:
    - `dir_rank`, `dir_count`, `dd_percentile`, `dd_tier`
  - Ensure the export header order is:
    - **All original CSV columns in the exact order they appear in the input CSV header**
    - then derived columns appended in the exact order above
  - Ensure export uses **raw cell text** for original columns (no `%` suffixes or UI rounding applied).
  - Define CSV escaping rules (must match tests):
    - UTF-8
    - `\n` line endings
    - RFC4180-style quoting: if a cell contains comma, quote, or newline, wrap in double quotes and escape `"` as `""`
  - Add a JS fixture row that includes tricky text to validate escaping:
    - fund name containing comma
    - manager name containing quotes
    - a rule string containing a newline

- [ ] **Step 2: Implement export**
  - Decision (lock it in): export happens **in-browser** using the same `state` + `model.js` functions that drive the table.
    - JS builds CSV from the **raw-row model** for original columns + derived columns from computed fields.
    - File naming: `<input_basename>__filtered__YYYYMMDD-HHMMSS.csv`
    - Export row order source-of-truth: the current rendered table row list (after applying `state.filters` and `state.sort`).

- [ ] **Step 2.5: Add JS unit tests for export**
  - Add `js_tests/test_export.mjs` to validate:
    - output includes all original columns in original raw cell text (no formatting added)
    - derived columns appended in order: `dir_rank`, `dir_count`, `dd_percentile`, `dd_tier`
    - row order matches the current sort state
    - CSV escaping matches the defined rules (fixture row round-trips)
  - Run:

```bash
node --test js_tests/test_export.mjs
```

Expected: PASS

- [ ] **Step 3: Run tests**

Run: `pytest -q`  
Expected: PASS

- [ ] **Step 4: Commit (optional)**

```bash
git add fund_dashboard tests
git commit -m "feat: export filtered dashboard rows to CSV"
```

---

### Task 5: Documentation & ergonomics

**Files:**
- Modify: `FUND_TYPE_PIPELINE.md`
- Create (optional): `README.md` section or `docs/dashboard.md`

- [ ] **Step 1: Add a “Generate dashboard” section**
  - Command to produce HTML for each profile output CSV.
  - Notes about offline/cdn mode (if applicable).

- [ ] **Step 2: Add screenshots (optional)**
  - Keep lightweight; if included, store under `docs/assets/`.

- [ ] **Step 3: Commit (optional)**

```bash
git add FUND_TYPE_PIPELINE.md docs
git commit -m "docs: add instructions for generating dashboard report"
```

