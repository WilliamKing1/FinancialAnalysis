from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from plotly.offline import get_plotlyjs


@dataclass(frozen=True)
class ReportPayload:
    meta: dict
    columns: list[str]
    rows: list[dict]


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def build_html(payload: ReportPayload) -> str:
    """
    Build a single self-contained HTML document:
      - Inlines CSS + JS
      - Inlines Plotly.js
      - Embeds data as window.__DASHBOARD_* globals
    """
    root = Path(__file__).resolve().parent
    css = _read_text(root / "assets" / "dashboard.css")
    model_js = _read_text(root / "assets" / "model.js")
    dash_js = _read_text(root / "assets" / "dashboard.js")

    plotly_js = get_plotlyjs()

    meta_json = json.dumps(payload.meta, ensure_ascii=False)
    cols_json = json.dumps(payload.columns, ensure_ascii=False)
    rows_json = json.dumps(payload.rows, ensure_ascii=False)

    return f"""<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Fund Dashboard Report</title>
    <style>{css}</style>
  </head>
  <body>
    <div class="sticky">
      <div class="container header">
        <h1>基金筛选仪表盘（3Y年化 vs 3Y回撤）</h1>
        <div class="subtitle" id="datasetInfo"></div>

        <div id="warn" class="warn"></div>

        <div class="controls">
          <div class="panel">
            <div class="label">目录（多选）</div>
            <select id="dirSelect" multiple></select>
          </div>

          <div class="panel">
            <div class="label">profile（多选）</div>
            <select id="profileSelect" multiple></select>
          </div>

          <div class="panel">
            <div class="label">阈值（>=）</div>
            <div class="grid3">
              <input id="minScore" type="number" step="0.01" placeholder="评分 ≥" />
              <input id="minSharpe" type="number" step="0.01" placeholder="夏普 ≥" />
              <input id="minCagr3" type="number" step="0.01" placeholder="3Y年化(%) ≥" />
            </div>
            <div style="height:8px"></div>
            <div class="grid2">
              <input id="minDd3" type="number" step="0.01" placeholder="3Y回撤(%) ≥（更接近0更好）" />
              <input id="minR1" type="number" step="0.01" placeholder="近1年(%) ≥（可选）" />
            </div>
            <div class="subtitle" style="margin-top:6px;">
              注：回撤为负数，条件 <span class="mono">>=</span> 会保留更接近 0 的回撤（例如 -12 >= -20）。
            </div>
          </div>

          <div class="panel">
            <div class="label">搜索</div>
            <input id="search" type="text" placeholder="基金代码 / 名称 / 经理" />
            <div style="height:10px"></div>
            <div class="label">列显示</div>
            <div id="colToggles" class="col-toggle"></div>
          </div>

          <div class="btn-row">
            <button id="resetBtn">重置</button>
            <button id="exportBtn">导出当前筛选 CSV</button>
          </div>
        </div>
      </div>
    </div>

    <div class="container">
      <div id="chart"></div>

      <div class="table-wrap">
        <table id="table">
          <thead></thead>
          <tbody></tbody>
        </table>
      </div>
      <div class="subtitle" style="margin-top:10px;">
        Tooltip/详情默认包含：近1年 & 近3年同时展示、回撤分位风险提示、同目录全量排名。
      </div>
    </div>

    <script>{plotly_js}</script>
    <script>
      window.__DASHBOARD_META__ = {meta_json};
      window.__DASHBOARD_COLUMNS__ = {cols_json};
      window.__DASHBOARD_ROWS__ = {rows_json};
    </script>
    <script>{model_js}</script>
    <script>{dash_js}</script>
    <script>window.initDashboard();</script>
  </body>
</html>
"""

