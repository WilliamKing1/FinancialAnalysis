// Dashboard runtime. Inlined into generated HTML.
// Depends on window.DashboardModel.

function $(id) {
  return document.getElementById(id);
}

function clampNegZeroPercent(x) {
  // Avoid -0.00%
  if (x == null || Number.isNaN(x)) return null;
  if (Math.abs(x) < 0.005) return 0;
  return x;
}

function fmtPercent(x) {
  const v = clampNegZeroPercent(x);
  if (v == null || Number.isNaN(v)) return "—";
  return `${v.toFixed(2)}%`;
}

function fmtSharpe(x) {
  if (x == null || Number.isNaN(x)) return "—";
  return Number(x).toFixed(2);
}

function fmtScore(x) {
  if (x == null || Number.isNaN(x)) return "—";
  return Number(x).toFixed(3);
}

function ddTierDot(tier) {
  const t = tier || "Unknown";
  const cls = t.toLowerCase();
  return `<span class="pill"><span class="dot ${cls}"></span>${t}</span>`;
}

function ddPercentileLabel(p) {
  if (p == null || Number.isNaN(p)) return "—";
  return `P${Math.round(Number(p))}`;
}

function computeParseBanner(rows) {
  // "many parse failures" > 10% in any key numeric column
  const cols = [
    "近3年年化(%)",
    "近3年最大回撤(%)",
    "评分",
    "夏普比率",
    "近1年收益(%)",
  ];
  const total = rows.length || 1;
  const bad = {};
  for (const c of cols) {
    let fail = 0;
    for (const r of rows) {
      const v = r.num?.[c];
      if (v == null || Number.isNaN(v)) fail += 1;
    }
    const rate = fail / total;
    if (rate > 0.1) bad[c] = { fail, total, rate };
  }
  return bad;
}

function parseNumericPred(id, col, op, state) {
  const el = $(id);
  const s = el.value.trim();
  if (!s) {
    delete state.filters.numeric[col];
    return;
  }
  const v = Number(s);
  if (Number.isNaN(v)) {
    delete state.filters.numeric[col];
    return;
  }
  state.filters.numeric[col] = { op, value: v };
}

function readMultiSelect(el) {
  return Array.from(el.selectedOptions).map((o) => o.value);
}

function downloadText(filename, text) {
  const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

function nowStamp() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(
    d.getMinutes()
  )}${pad(d.getSeconds())}`;
}

function buildTooltipHtml(r) {
  const raw = r.raw || {};
  const num = r.num || {};
  const d = r.derived || {};
  const rank = d.dir_rank != null && d.dir_count != null ? `#${d.dir_rank} / ${d.dir_count}` : "—";

  return `
    <div style="font-size:12px;line-height:1.35">
      <div style="font-weight:700;margin-bottom:2px">${raw["基金名称"] ?? "—"}</div>
      <div style="color:rgba(255,255,255,.70)">${raw["基金代码"] ?? "—"}｜${raw["基金经理"] ?? "—"}｜${raw["目录"] ?? "—"}</div>
      <div style="margin-top:8px;display:grid;grid-template-columns: 1fr 1fr; gap:4px 10px;">
        <div><span style="color:rgba(255,255,255,.65)">近1年</span> ${fmtPercent(num["近1年收益(%)"])}</div>
        <div><span style="color:rgba(255,255,255,.65)">3Y年化</span> ${fmtPercent(num["近3年年化(%)"])}</div>
        <div><span style="color:rgba(255,255,255,.65)">回撤(3Y)</span> ${fmtPercent(num["近3年最大回撤(%)"])}</div>
        <div><span style="color:rgba(255,255,255,.65)">夏普</span> ${fmtSharpe(num["夏普比率"])}</div>
        <div><span style="color:rgba(255,255,255,.65)">评分</span> ${fmtScore(num["评分"])}</div>
        <div><span style="color:rgba(255,255,255,.65)">同目录</span> ${rank}</div>
      </div>
      <div style="margin-top:8px;display:flex;gap:8px;align-items:center">
        ${ddTierDot(d.dd_tier)}
        <span class="pill">${ddPercentileLabel(d.dd_percentile)}</span>
      </div>
    </div>
  `;
}

function buildExpandedHtml(r) {
  const raw = r.raw || {};
  const num = r.num || {};
  const d = r.derived || {};
  const w = {
    w_sharpe: raw["w_sharpe"],
    w_3y: raw["w_3y"],
    w_1y: raw["w_1y"],
    w_dd: raw["w_dd"],
  };
  const rank = d.dir_rank != null && d.dir_count != null ? `#${d.dir_rank} / ${d.dir_count}` : "—";

  return `
    <div class="kv">
      <div class="key">目录内排名</div><div>${rank}</div>
      <div class="key">风险分位</div><div>${ddPercentileLabel(d.dd_percentile)} · ${d.dd_tier ?? "Unknown"}</div>
      <div class="key">近1年收益</div><div>${fmtPercent(num["近1年收益(%)"])}</div>
      <div class="key">近3年年化</div><div>${fmtPercent(num["近3年年化(%)"])}</div>
      <div class="key">近3年回撤</div><div>${fmtPercent(num["近3年最大回撤(%)"])}</div>
      <div class="key">夏普比率</div><div>${fmtSharpe(num["夏普比率"])}</div>
      <div class="key">评分</div><div>${fmtScore(num["评分"])}</div>
      <div class="key">profile</div><div>${raw["profile"] ?? "—"}</div>
      <div class="key">权重</div><div class="mono">w_sharpe=${w.w_sharpe ?? "—"}, w_3y=${w.w_3y ?? "—"}, w_1y=${w.w_1y ?? "—"}, w_dd=${w.w_dd ?? "—"}</div>
      <div class="key">筛选规则</div><div class="mono">${(raw["筛选规则"] ?? "—").toString().replaceAll("\n", "<br/>")}</div>
    </div>
  `;
}

function renderTable({ columns, rows, state }) {
  const table = $("table");
  const thead = table.querySelector("thead");
  const tbody = table.querySelector("tbody");

  // compute visible columns
  const visible = new Set(state.visibleColumns);

  const colDefs = [
    { key: "基金代码", label: "代码", kind: "text" },
    { key: "基金名称", label: "基金 / 经理", kind: "name" },
    { key: "近3年年化(%)", label: "3Y年化", kind: "percent" },
    { key: "近3年最大回撤(%)", label: "回撤(3Y)", kind: "percent" },
    { key: "近1年收益(%)", label: "近1年", kind: "percent" },
    { key: "夏普比率", label: "夏普", kind: "sharpe" },
    { key: "评分", label: "评分", kind: "score" },
  ].filter((c) => visible.has(c.key));

  // header
  thead.innerHTML = "";
  const trh = document.createElement("tr");
  for (const c of colDefs) {
    const th = document.createElement("th");
    th.className = "sortable";
    th.textContent = c.label;
    th.onclick = () => {
      if (state.sort.col === c.key) {
        state.sort.dir = state.sort.dir === "desc" ? "asc" : "desc";
      } else {
        state.sort.col = c.key;
        state.sort.dir = "desc";
      }
      window.__render();
    };
    const ind = document.createElement("span");
    ind.className = "sort-ind";
    if (state.sort.col === c.key) ind.textContent = state.sort.dir === "desc" ? "▼" : "▲";
    th.appendChild(ind);
    trh.appendChild(th);
  }
  thead.appendChild(trh);

  // body
  tbody.innerHTML = "";
  for (const r of rows) {
    const tr = document.createElement("tr");
    tr.dataset.key = window.DashboardModel.rowKey(r);
    for (const c of colDefs) {
      const td = document.createElement("td");
      if (c.kind === "text") {
        td.innerHTML = `<span class="mono">${r.raw?.["基金代码"] ?? "—"}</span>`;
      } else if (c.kind === "name") {
        td.innerHTML = `<div style="font-weight:700">${r.raw?.["基金名称"] ?? "—"}</div><div class="muted">${r.raw?.["基金经理"] ?? "—"}｜${r.raw?.["目录"] ?? "—"}</div>`;
      } else if (c.kind === "percent") {
        td.textContent = fmtPercent(r.num?.[c.key]);
      } else if (c.kind === "sharpe") {
        td.textContent = fmtSharpe(r.num?.[c.key]);
      } else if (c.kind === "score") {
        td.textContent = fmtScore(r.num?.[c.key]);
      }
      tr.appendChild(td);
    }
    tbody.appendChild(tr);

    // expand row
    const tr2 = document.createElement("tr");
    const td2 = document.createElement("td");
    td2.colSpan = colDefs.length;
    td2.style.paddingTop = "0";
    td2.style.paddingBottom = "10px";
    td2.innerHTML = `
      <details>
        <summary>展开详情</summary>
        ${buildExpandedHtml(r)}
      </details>
    `;
    tr2.appendChild(td2);
    tbody.appendChild(tr2);
  }
}

function renderChart({ rows, state }) {
  const chartEl = $("chart");
  // Chart row set = table filtered set restricted to numeric x/y
  const plotted = rows.filter((r) => {
    const x = r.num?.["近3年最大回撤(%)"];
    const y = r.num?.["近3年年化(%)"];
    return x != null && !Number.isNaN(x) && y != null && !Number.isNaN(y);
  });

  const xs = plotted.map((r) => r.num["近3年最大回撤(%)"]);
  const ys = plotted.map((r) => r.num["近3年年化(%)"]);
  const sizes = plotted.map((r) => {
    const s = r.num?.["评分"];
    return s == null || Number.isNaN(s) ? 10 : 8 + Math.min(22, Math.max(0, s * 6));
  });
  const texts = plotted.map((r) => buildTooltipHtml(r));
  const keys = plotted.map((r) => window.DashboardModel.rowKey(r));

  // Risk tier as outline color
  const colors = plotted.map((r) => {
    const t = r.derived?.dd_tier ?? "Unknown";
    if (t === "Low") return "rgba(34,197,94,0.95)";
    if (t === "Medium") return "rgba(245,158,11,0.95)";
    if (t === "High") return "rgba(239,68,68,0.95)";
    return "rgba(148,163,184,0.85)";
  });

  const trace = {
    type: "scatter",
    mode: "markers",
    x: xs,
    y: ys,
    customdata: keys,
    hovertemplate: "%{text}<extra></extra>",
    text: texts,
    marker: {
      size: sizes,
      color: "rgba(255,255,255,0.06)",
      line: { color: colors, width: 2 },
    },
  };

  const layout = {
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    margin: { l: 55, r: 18, t: 12, b: 55 },
    xaxis: {
      title: "近3年最大回撤(%)（越接近 0 越好）",
      gridcolor: "rgba(255,255,255,0.06)",
      zerolinecolor: "rgba(255,255,255,0.10)",
    },
    yaxis: {
      title: "近3年年化(%)（越高越好）",
      gridcolor: "rgba(255,255,255,0.06)",
      zerolinecolor: "rgba(255,255,255,0.10)",
    },
    font: { color: "rgba(255,255,255,0.88)" },
    hoverlabel: { bgcolor: "rgba(15,23,42,0.96)", bordercolor: "rgba(255,255,255,0.12)" },
  };

  const config = { displayModeBar: true, responsive: true };

  window.Plotly.react(chartEl, [trace], layout, config);

  chartEl.on("plotly_click", (ev) => {
    const k = ev?.points?.[0]?.customdata;
    state.selection.clicked = k || null;
    highlightSelection(state.selection.clicked);
  });
}

function highlightSelection(key) {
  const tbody = $("table").querySelector("tbody");
  for (const tr of Array.from(tbody.querySelectorAll("tr"))) {
    if (!tr.dataset.key) continue;
    tr.style.background = tr.dataset.key === key ? "rgba(59,130,246,0.10)" : "";
  }
}

function renderColumnToggles(state) {
  const root = $("colToggles");
  const cols = [
    "基金代码",
    "基金名称",
    "近3年年化(%)",
    "近3年最大回撤(%)",
    "近1年收益(%)",
    "夏普比率",
    "评分",
  ];
  root.innerHTML = "";
  for (const c of cols) {
    const id = `col_${c}`;
    const wrap = document.createElement("label");
    wrap.innerHTML = `<input type="checkbox" id="${id}"/> <span>${c}</span>`;
    const cb = wrap.querySelector("input");
    cb.checked = state.visibleColumns.includes(c);
    cb.onchange = () => {
      if (cb.checked) {
        if (!state.visibleColumns.includes(c)) state.visibleColumns.push(c);
      } else {
        state.visibleColumns = state.visibleColumns.filter((x) => x !== c);
      }
      window.__render();
    };
    root.appendChild(wrap);
  }
}

function render() {
  const rowsAll = window.__DASHBOARD_ROWS__ || [];
  const columns = window.__DASHBOARD_COLUMNS__ || [];
  const meta = window.__DASHBOARD_META__ || {};

  const state = window.__STATE__;
  const filtered = window.DashboardModel.filterRows(rowsAll, state);
  const sorted = window.DashboardModel.sortRows(filtered, state);

  $("datasetInfo").textContent = `${meta.inputBasename ?? "input"} · rows=${rowsAll.length} · filtered=${sorted.length}`;

  // parse banner
  const bad = computeParseBanner(rowsAll);
  const warn = $("warn");
  const badCols = Object.keys(bad);
  if (badCols.length) {
    warn.style.display = "block";
    const parts = badCols.map((c) => `${c}: ${bad[c].fail}/${bad[c].total}`);
    warn.innerHTML = `<strong>解析警告</strong>：部分数值列解析失败率较高（>10%）。${parts.join(" · ")}`;
  } else {
    warn.style.display = "none";
  }

  renderColumnToggles(state);
  renderChart({ rows: sorted, state });
  renderTable({ columns, rows: sorted, state });

  if (state.selection.clicked) highlightSelection(state.selection.clicked);
}

function initDashboard() {
  const rows = window.__DASHBOARD_ROWS__ || [];

  // initialize state
  window.__STATE__ = {
    filters: { dirs: [], profiles: [], search: "", numeric: {} },
    sort: { col: "评分", dir: "desc" },
    visibleColumns: [
      "基金代码",
      "基金名称",
      "近3年年化(%)",
      "近3年最大回撤(%)",
      "近1年收益(%)",
      "夏普比率",
      "评分",
    ],
    selection: { clicked: null },
  };

  // populate filter options
  const dirs = Array.from(new Set(rows.map((r) => r.raw?.["目录"]).filter(Boolean))).sort();
  const profiles = Array.from(new Set(rows.map((r) => r.raw?.["profile"]).filter(Boolean))).sort();

  const dirSel = $("dirSelect");
  dirSel.innerHTML = dirs.map((d) => `<option value="${d}">${d}</option>`).join("");
  const profSel = $("profileSelect");
  profSel.innerHTML = profiles.map((p) => `<option value="${p}">${p}</option>`).join("");

  // wire events
  dirSel.onchange = () => {
    window.__STATE__.filters.dirs = readMultiSelect(dirSel);
    window.__render();
  };
  profSel.onchange = () => {
    window.__STATE__.filters.profiles = readMultiSelect(profSel);
    window.__render();
  };

  $("search").oninput = (e) => {
    window.__STATE__.filters.search = e.target.value ?? "";
    window.__render();
  };

  const bindNum = (id, col, op) => {
    $(id).oninput = () => {
      parseNumericPred(id, col, op, window.__STATE__);
      window.__render();
    };
  };
  bindNum("minScore", "评分", "ge");
  bindNum("minSharpe", "夏普比率", "ge");
  bindNum("minCagr3", "近3年年化(%)", "ge");
  bindNum("minR1", "近1年收益(%)", "ge");
  // drawdown is negative, >= keeps closer to 0
  bindNum("minDd3", "近3年最大回撤(%)", "ge");

  $("resetBtn").onclick = () => {
    window.__STATE__.filters = { dirs: [], profiles: [], search: "", numeric: {} };
    window.__STATE__.sort = { col: "评分", dir: "desc" };
    window.__STATE__.selection = { clicked: null };
    // reset inputs
    dirSel.selectedIndex = -1;
    profSel.selectedIndex = -1;
    $("search").value = "";
    for (const id of ["minScore", "minSharpe", "minCagr3", "minR1", "minDd3"]) $(id).value = "";
    window.__render();
  };

  $("exportBtn").onclick = () => {
    const columns = window.__DASHBOARD_COLUMNS__ || [];
    const derivedAppend = ["dir_rank", "dir_count", "dd_percentile", "dd_tier"];
    const filtered = window.DashboardModel.filterRows(rows, window.__STATE__);
    const sorted = window.DashboardModel.sortRows(filtered, window.__STATE__);
    const csv = window.DashboardModel.buildCsv({ columns, rows: sorted, derivedAppend });
    const base = window.__DASHBOARD_META__?.inputBasename ?? "input";
    downloadText(`${base}__filtered__${nowStamp()}.csv`, csv);
  };

  window.__render = render;
  window.__render();
}

window.initDashboard = initDashboard;

