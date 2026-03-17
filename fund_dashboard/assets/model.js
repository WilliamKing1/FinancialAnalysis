// Pure functions for filtering/sorting/export. Inlined into generated HTML.
// Exposed as window.DashboardModel.

function normalizeString(x) {
  if (x == null) return "";
  return String(x).toLowerCase();
}

function rowKey(row) {
  return row?.key ?? `${row?.raw?.["目录"] ?? ""}|${row?.raw?.["基金代码"] ?? ""}`;
}

function filterRows(rows, state) {
  const filters = state?.filters ?? {};
  const dirSet = filters.dirs?.length ? new Set(filters.dirs) : null;
  const profileSet = filters.profiles?.length ? new Set(filters.profiles) : null;
  const q = normalizeString(filters.search ?? "").trim();

  const numPreds = filters.numeric ?? {};
  const numericKeys = Object.keys(numPreds);

  return rows.filter((r) => {
    if (dirSet && !dirSet.has(r.raw?.["目录"])) return false;
    if (profileSet && !profileSet.has(r.raw?.["profile"])) return false;

    if (q) {
      const hay =
        normalizeString(r.raw?.["基金代码"]) +
        " " +
        normalizeString(r.raw?.["基金名称"]) +
        " " +
        normalizeString(r.raw?.["基金经理"]);
      if (!hay.includes(q)) return false;
    }

    // numeric predicates: row fails predicate if missing parsed numeric
    for (const nk of numericKeys) {
      const pred = numPreds[nk]; // {op, value}
      if (!pred) continue;
      const v = r.num?.[nk];
      if (v == null || Number.isNaN(v)) return false;
      const t = pred.value;
      if (pred.op === "ge" && !(v >= t)) return false;
      if (pred.op === "gt" && !(v > t)) return false;
      if (pred.op === "le" && !(v <= t)) return false;
      if (pred.op === "lt" && !(v < t)) return false;
    }

    return true;
  });
}

function cmpNullsLast(a, b) {
  const an = a == null || Number.isNaN(a);
  const bn = b == null || Number.isNaN(b);
  if (an && bn) return 0;
  if (an) return 1;
  if (bn) return -1;
  if (a < b) return -1;
  if (a > b) return 1;
  return 0;
}

function sortRows(rows, state) {
  const sort = state?.sort ?? { col: "评分", dir: "desc" };
  const dir = sort?.dir === "asc" ? "asc" : "desc";
  const col = sort?.col ?? "评分";

  const out = [...rows];
  out.sort((ra, rb) => {
    // numeric sorts when possible
    const av = ra.num?.[col];
    const bv = rb.num?.[col];

    let c = cmpNullsLast(av, bv);
    if (c === 0) {
      // stable tie-breaker: 基金代码 asc
      const ac = String(ra.raw?.["基金代码"] ?? "");
      const bc = String(rb.raw?.["基金代码"] ?? "");
      if (ac < bc) c = -1;
      else if (ac > bc) c = 1;
      else c = 0;
    }
    return dir === "asc" ? c : -c;
  });
  return out;
}

function csvEscapeCell(s) {
  const v = s == null ? "" : String(s);
  if (v.includes('"') || v.includes(",") || v.includes("\n")) {
    return `"${v.replaceAll('"', '""')}"`;
  }
  return v;
}

function buildCsv({ columns, rows, derivedAppend }) {
  const header = [...columns, ...derivedAppend];
  const lines = [];
  lines.push(header.map(csvEscapeCell).join(","));

  for (const r of rows) {
    const cells = [];
    for (const c of columns) {
      cells.push(csvEscapeCell(r.raw?.[c]));
    }
    for (const d of derivedAppend) {
      const dv = r.derived?.[d];
      cells.push(csvEscapeCell(dv == null ? "" : dv));
    }
    lines.push(cells.join(","));
  }
  return lines.join("\n") + "\n";
}

window.DashboardModel = {
  normalizeString,
  rowKey,
  filterRows,
  sortRows,
  csvEscapeCell,
  buildCsv,
};

