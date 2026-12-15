# ATLAS / BTC — Market Radar

BTC 现货与永续合约市场研究工作台。用 Python 采集公开市场数据，保存在本地 SQLite；Vue 3 页面在同一时间轴展示价格、现货主动成交差和合约持仓。所有分析都描述**已观察到的市场状态**，不生成交易指令或未经验证的涨跌概率。

## 首版功能

- Binance BTCUSDT 现货：5 分钟价格、成交额与主动成交差；启动时回填最近 24 小时已完成的 K 线。
- Binance BTCUSDT U 本位永续：当前持仓量（BTC 数量 × 标记价的 USD 估算）、接口 `lastFundingRate`、账户多空比、合约主动成交差。
- OKX BTC-USDT-SWAP：公开的当前 USD 持仓量、预估资金费率与价格。
- 定时采样入库，记录来源、交易所、产品、原始响应、事件时间与收到时间；页面显示采集错误与时间。
- 不跨交易所直接合并 OI，不把账户多空比当作仓位金额比。

> 首版的 OI 是从启动时开始采样的；刚启动时无法展示完整的 4 小时或 24 小时 OI 趋势。强平事件、结算费率历史、真实历史回放和模型估算清算地图尚未实现。侧栏明确标注规划中的入口。

## 本地启动

需要 Python 3.11+、Node.js 20+；采集进程需要能够访问 Binance 和 OKX 的公开 API。

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.market:app --host 127.0.0.1 --port 8000
```

另开终端：

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 http://localhost:5173。前端开发服务器代理 `/api` 到本地 Python 服务。可以通过 `RADAR_DB=/path/to/radar.db` 指定 SQLite 文件。接口包括 `/api/health`、`/api/overview`、`/api/history?metric=price&hours=24`。运行 `npm run build` 验证前端构建。

## 数据口径

- `spot_delta = 2 × 主动买入报价币成交额 − 总报价币成交额`，单位 USDT；这不是链上交易所净流入。
- Binance `oi_usd` 使用当前 BTC OI × 标记价，标记为 `USD-est`；OKX 使用接口 `oiUsd`。两个数分别展示。
- Binance `funding_latest` 保留 `premiumIndex.lastFundingRate` 原字段，OKX `funding_estimate` 保留其接口当前值；两者不直接混算，历史结算费率需另外采集。
- 采集断档、超时及访问限制只记录状态，不用插值生成历史信号。

## 目录

```text
backend/app/market.py      采集、SQLite、只读 API
frontend/src/App.vue       页面与图表
frontend/src/style.css     深色视觉体系与响应式布局
```

## 下一阶段

1. 对历史 OI、多空比、结算资金费率做带数据出处的补录；校验 Binance 公开档案的时间标签。
2. 增加 WebSocket 强平事件采集与订单簿流动性图，明确标注可见数据的覆盖范围。
3. 实现历史时刻回放与按时间滚动的 4 小时、24 小时信号验证；再考虑估算清算地图。

MIT License。交易所数据的使用与再分发遵守各数据源条款。

## 导入 BTC 分析报告

首页「分析报告」支持选择 JSON 文件或粘贴文本。单份最多 1 MiB，校验并预览后点击「确认保存」。历史按报告时间排序，页面使用北京时间。数据保存在同一个 RADAR_DB 文件的新表 analysis_reports 中。原行情页仍可通过「市场总览」访问。仅查看和保存报告时可在启动后端前设置 `export RADAR_POLL=0`。

最小示例（演示数据）：

```json
{
  "schema_version": "1.0",
  "report_id": "btc-example-001",
  "asset": "BTC",
  "kind": "historical_review",
  "as_of": "2026-12-15T22:16:00+08:00",
  "observations": {
    "spot": {"price_usd": 45405.4, "depth_1pct_usd": {"bid": null, "ask": null}},
    "derivatives": {
      "oi_usd": null, "oi_change_1h_pct": null, "funding_rate_pct": null,
      "net_taker_15m_usd": {"spot": null, "futures": null},
      "reported_liquidations_1h_usd": {"long": null, "short": null}
    }
  },
  "analysis": {"bias": "neutral", "confidence": "low", "summary": "演示用历史快照"}
}
```

可追加来源、观测时间和其他数据，整份 JSON 按内容保存。可选 observations.heatmap 采用 unit 为 displayed_intensity_M、window 为 24h 的结构，snapshots 每项包含 at 时间及 upper、lower 数组，元素为 [价格, 模型强度M]。模型强度不可当作真实爆仓金额。报告 ID 唯一，修订版请使用新编号。

本地 API 使用 application/json，请勿将无鉴权的本地服务直接开放到公网。
- POST /api/reports/validate 只校验
- POST /api/reports 保存，重复编号返回 409
- GET /api/reports 返回历史摘要，GET /api/reports/{report_id} 读取原报告

在 backend 目录执行 `python -m unittest test_reports` 验证。

## JSON 2.0 指标卡片

保留 1.0 的 observations、analysis 和报告元数据。旧报告无需转换。新版使用新的 report_id、schema_version 为 "2.0" 并添加顶层 indicators 对象。至少提供 spot_price，引用 spot.price_usd。修订报告可通过 revision.supersedes 指向旧 ID，evaluation_eligible 设为 false，防止回测时重复统计。

```json
{
  "indicators": {
    "spot_price": {
      "title": "现货参考价", "unit": "USD",
      "data_refs": {"快照": "spot.price_usd"},
      "status": "available", "change": null,
      "signal": "neutral", "confidence": "low",
      "analysis": "仅有价格快照。", "risk": "无法从单点推断趋势。"
    }
  }
}
```

data_refs 的路径从 observations 开始，用点分隔，数组下标从 0 起。原始数据只存一份。内置卡沿用原有字段和排版，扩展卡以路径对应的值显示数据，建议引用标量。change 可填写相对上一份报告的变化，无对照时为 null。signal 可用 bullish、bearish、neutral、mixed、unknown，confidence 可用 high、medium、low、unknown。status 可用 available、partial、missing。缺失时用空 data_refs、unknown 方向和置信度，说明缺失原因和风险。

内置 ID 为 spot_price、price_change、oi、oi_change、funding、basis、flow_spot、flow_futures、depth_bid、depth_ask、imbalance、liquidations_long、liquidations_short、accounts、top_accounts、top_positions、taker_ratio_24h、spot_walls、wallet_events、heatmap。扩展指标使用独立的英文标识符，示例包括 support、resistance、spot_cvd、futures_cvd、wallet_positions。

## JSON 2.1 分组研判

2.1 继续使用 2.0 的 observations 和 indicators。顶层 group_analysis 包含八个对象，分别为 market_price、capital_flow、open_interest、funding_basis、long_short、orderbook、liquidation、whales。各组使用下列格式：

```json
{
  "signal": "mixed",
  "confidence": "medium",
  "summary": "近端卖墙较大，整体买盘较厚。",
  "risk": "挂单可能撤回。",
  "change": null,
  "key_levels": {"support": [44950], "resistance": [45110]}
}
```

前四项必填，方向和置信度沿用 2.0 枚举。change 和 key_levels 可省略，价位为正数美元。缺少整组数据时使用 unknown，并说明缺失原因。价格卡优先显示 market_price 的价位，再取 orderbook 或原指标。合约挂单使用 observations.derivatives.walls_usd，格式与现货相同。现货和合约净主动成交分别读取 derivatives.net_taker_周期_usd 的 spot 和 futures。清算强度与真实爆仓金额分区显示。

1.0、2.0 仍可导入，无需迁移数据库。分组页面仅显示有数据的模块，2.0 起可展开单项分析。顶部覆盖数按报告实际提交的 indicators 统计，部分采集计入覆盖并另行标明。旧报告没有分组研判时不会自动生成结论。

## JSON 2.2 日内报告

手动导入流程与 1 MiB 限制不变。1.0、2.0、2.1 仍可读取，无需数据库迁移。新报告设置 `schema_version` 为 `"2.2"`，使用唯一 report_id。保留 2.1 的八组研判，liquidation 只写模型热力图，增加同格式的 actual_liquidations（已报告清算）和 price_absorption（分价成交吸收）。无观测时写 unknown 并说明原因。没有数据的卡片自动隐藏。覆盖率按 indicators 统计，新增指标也应提供相应 data_refs 或标 missing。

可选的 analysis.market_regime 使用文本字段 state、trend、demand、leverage、support、liquidation、reversal。forecasts 按需提供 15m、1h、4h、24h、3-7d，每项包含 horizon、base、bull、bear。研判由报告提供，平台不生成交易信号。

### observations 扩展

下表各键均为可选数组。每行另含 venue（平台或明确的汇总范围）和 at（含时区的 ISO 时间，不能晚于 as_of）。金额用 USD，百分比用百分数，时间窗 window 可选 5m、15m、30m、1h、4h、24h，market 取 spot 或 futures。问号表示可省略，缺失时省略字段，不用 0 占位。保留原始来源、交易对和统计范围的说明。不同平台与汇总值分别展示。

| 键 | 行字段 |
| --- | --- |
| oi_by_exchange | oi_usd, oi_btc |
| oi_price_alignment | window, price_pct, oi_pct（美元）, change_usd, change_btc?, btc_pct?, reading? |
| cvd_series | interval_min, price, spot_buy, spot_sell, futures_buy, futures_sell |
| cvd_divergence | window, reading |
| liquidation_series | interval_min, price, long, short, oi_usd |
| funding_history_stats | interval_hours, settled_pct, settled_at, predicted_pct?, next_at?, p7?, p30?, streak_hours?（正负号代表费率方向） |
| basis_structure | perp_pct, quarterly_annual_pct?, expiry?（有季度年化时必填） |
| depth_levels | market, distance_pct, bid, ask |
| wall_changes | market, side（bid 或 ask）, price, previous_usd, current_usd, age_min? |
| price_absorption | market, window, price, buy_usd, sell_usd, reaction, reading |

每个平台的序列必须按已完成周期的结束时间升序排列，间隔为固定正整数分钟，缺口、重复和重叠会被拒绝。CVD 从所选窗口第一根开始累计各期主动买减主动卖，切换窗口会重置起点。缺少连续观测时仅使用 derivatives.net_taker_周期_usd。实际爆仓沿用 derivatives.reported_liquidations_周期_usd 的 long、short。热力图在同一份报告的 heatmap.snapshots 内按同价位比较，百分比距离以报告现货价为准。精简榜单只代表上榜样本，退出榜单无法证明发生清算。

在 backend 目录执行以下命令可生成纯模拟测试样例并运行校验。请在测试库使用样例。

```bash
python -c 'import json, test_report22; print(json.dumps(test_report22.fixture(), ensure_ascii=False, indent=2))' > demo22.json
python -m unittest test_reports test_report22
```

## 从项目同步分析报告

报告页点击「同步报告」即可把项目中的公开报告导入当前 SQLite 库。勾选「每分钟同步」后立即同步，报告页可见时每 60 秒同步一次，切回页面也会检查。开关默认关闭，选择保存在当前浏览器。查看旧报告时不会自动跳回最新一份。关闭页面后无后台定时任务。

后端 POST /api/reports/sync 默认读取 airlsen/agent-market-radar 的 feat/btc-report-import 分支 docs/btc-reports/index.json 与新增 JSON，服务器需能访问 raw.githubusercontent.com。远端索引不可用时会明确提示并尝试部署目录。设置 RADAR_REPORT_SOURCE=local 可仅读取本地目录，此时部署需包含 docs/btc-reports 并自行更新文件。静态文件缓存可能延迟更新。无需向浏览器提供访问令牌。

目录公开，仅收录公开市场研判，禁止包含个人账户、私人仓位、聊天记录和密钥。报告名为 report_id 加 .json，索引 version 为 1，reports 按编号映射原始文件字节的 SHA-256 小写十六进制值。报告和索引必须在同一次提交更新，保留历史条目，不改写旧报告。每次按编号倒序最多处理 20 份，存在待处理项时可再次点击。复用 2.2 校验，逐份核对后入库，重复项跳过，冲突保留数据库原文。同步不删除本地历史。更新项目后需重新构建前端并重启后端。
