## Fund type pipeline (按基金类型筛选 + 三档风险偏好)

这个脚本把我们这次的流程固化成“配置驱动”的一键跑法：

- **按类型**（纯债/固收+/偏债混合/股票/指数…）构建候选池
- **计算指标**：近1年收益、近3年年化、近3年最大回撤、夏普
- **按类型风控门槛过滤**
- **按风险偏好档位评分排序**：保守 / 均衡 / 进取
- 导出 CSV（包含每条基金的评分、以及该档位实际使用的权重系数）

### 依赖

建议在虚拟环境内运行：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -U pip
.venv/bin/python -m pip install akshare pandas numpy requests beautifulsoup4 lxml
```

> 说明：基金经理字段会优先复用已安装的 `fund-screener` skill（`~/.agents/skills/fund-screener`）的解析逻辑；如果没有安装，该列会为空，但不影响指标计算与排序。

### 配置

配置文件：`configs/fund_type_pipeline.json`

你通常只需要改：

- `candidates.per_type`: 每个类型候选数（越大越接近全市场，但越慢）
- `risk_filters_relaxed_by_type`: 各类型门槛（夏普、回撤、3年年化）
- `profiles`: 三档（或更多档）各类型的权重系数

### 运行

```bash
.venv/bin/python fund_type_pipeline.py --config configs/fund_type_pipeline.json
```

强制重算候选池：

```bash
.venv/bin/python fund_type_pipeline.py --config configs/fund_type_pipeline.json --force-candidates
```

输出目录可覆盖：

```bash
.venv/bin/python fund_type_pipeline.py --out outputs --config configs/fund_type_pipeline.json
```

## 生成“筛选仪表盘”HTML 报告（自己看 / 探索 + 精筛）

当你已经产出了某个档位的 Top10 CSV（例如 `按类型Top10_放宽版_均衡评分排序.csv`）后，可以把它转换成一个本地可打开的单文件 HTML 报告：

- 主图：近3年年化(%) vs 近3年最大回撤(%)
- 明细表：可排序 / 筛选 / 搜索 / 列显隐 / 行展开
- 风险提示：回撤分位（同目录内）+ 分级
- 导出：按“当前筛选 + 当前排序”的结果导出 CSV（保留原始列顺序 + 追加派生列）

生成命令：

```bash
.venv/bin/python generate_fund_dashboard.py \
  --input "按类型Top10_放宽版_均衡评分排序.csv" \
  --output "outputs/fund_dashboard__balanced.html"
```

打开方式：

- 直接双击打开 `outputs/fund_dashboard__balanced.html`
- 或者用浏览器打开该文件


