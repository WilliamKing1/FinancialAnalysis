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

test("CSV export preserves header order + derived append order and escapes cells", () => {
  const m = loadModel();

  const columns = ["目录", "基金代码", "基金名称", "基金经理", "筛选规则"];
  const derivedAppend = ["dir_rank", "dir_count", "dd_percentile", "dd_tier"];

  const rows = [
    {
      key: "A|000001",
      raw: {
        目录: "A",
        基金代码: "000001",
        基金名称: 'Name,With,Comma',
        基金经理: 'He said "Hi"',
        筛选规则: "line1\nline2",
      },
      derived: { dir_rank: 1, dir_count: 10, dd_percentile: 12.5, dd_tier: "Low" },
    },
  ];

  const csv = m.buildCsv({ columns, rows, derivedAppend });

  const expectedHeader = "目录,基金代码,基金名称,基金经理,筛选规则,dir_rank,dir_count,dd_percentile,dd_tier\n";
  assert.ok(csv.startsWith(expectedHeader));

  const expectedRow =
    'A,000001,"Name,With,Comma","He said ""Hi""","line1\nline2",1,10,12.5,Low\n';
  assert.equal(csv, expectedHeader + expectedRow);
});

