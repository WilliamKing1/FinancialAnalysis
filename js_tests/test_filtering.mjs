import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";

function loadModel() {
  const modelPath = path.resolve(process.cwd(), "fund_dashboard/assets/model.js");
  const src = fs.readFileSync(modelPath, "utf-8");
  globalThis.window = {};
  vm.runInThisContext(src, { filename: modelPath });
  assert.ok(window.DashboardModel, "window.DashboardModel should be defined");
  return window.DashboardModel;
}

test("drawdown >= keeps closer-to-zero (less negative)", () => {
  const m = loadModel();
  const rows = [
    { key: "A|1", raw: { 目录: "A", 基金代码: "1" }, num: { "近3年最大回撤(%)": -10 } },
    { key: "A|2", raw: { 目录: "A", 基金代码: "2" }, num: { "近3年最大回撤(%)": -20 } },
    { key: "A|3", raw: { 目录: "A", 基金代码: "3" }, num: { "近3年最大回撤(%)": -15 } },
  ];
  const state = {
    filters: { dirs: [], profiles: [], search: "", numeric: { "近3年最大回撤(%)": { op: "ge", value: -15 } } },
  };
  const out = m.filterRows(rows, state);
  assert.deepEqual(
    out.map((r) => r.raw["基金代码"]),
    ["1", "3"]
  );
});

test("missing parsed numeric fails predicate", () => {
  const m = loadModel();
  const rows = [
    { key: "A|1", raw: { 目录: "A", 基金代码: "1" }, num: { 评分: 2.0 } },
    { key: "A|2", raw: { 目录: "A", 基金代码: "2" }, num: { 评分: null } },
    { key: "A|3", raw: { 目录: "A", 基金代码: "3" }, num: { 评分: NaN } },
  ];
  const state = { filters: { dirs: [], profiles: [], search: "", numeric: { 评分: { op: "ge", value: 1.0 } } } };
  const out = m.filterRows(rows, state);
  assert.deepEqual(out.map((r) => r.raw["基金代码"]), ["1"]);
});

