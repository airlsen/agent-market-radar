# ATLAS / BTC — Market Radar

BTC 现货与永续合约市场研究工作台。用 Python 采集公开市场数据，保存在本地 SQLite；Vue 3 页面在同一时间轴展示价格、现货主动成交差和合约持仓。所有分析都描述**已观察到的市场状态**，不生成交易指令或未经验证的涨跌概率。

## 首版功能

- Binance BTCUSDT 现货：5 分钟价格、成交额与主动成交差；启动时回填最近 24 小时已完成的 K 线。
- Binance BTCUSDT U 本位永续：当前持仓量（BTC 数量 × 标记价的 USD 估算）、接口 `lastFundingRate`、账户多空比、合约主动成交差。
- OKX BTC-USDT-SWAP：公开的当前 USD 持仓量、预估资金费率与价格。
- 「价格与参与度」图支持 4 小时、24 小时、7 天窗口下的 15 分钟 / 1 小时 / 4 小时展示粒度（默认按窗口自动匹配，可手动切换）。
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

浏览器打开 http://localhost:5173。前端开发服务器代理 `/api` 到本地 Python 服务。可以通过 `RADAR_DB=/path/to/radar.db` 指定 SQLite 文件。接口包括 `/api/health`、`/api/overview`、`/api/history?metric=price&hours=24`。`/api/history` 的 `hours` 支持 1、4、24、168；`interval` 支持 `raw`（默认，返回原始采样点）、`15m`、`1h`、`4h`（返回按区间汇总的点）。运行 `npm run build` 验证前端构建。

## 数据口径

- `spot_delta = 2 × 主动买入报价币成交额 − 总报价币成交额`，单位 USDT；这不是链上交易所净流入。
- 展示汇总口径（`interval=15m/1h/4h`）：价格、资金费率、持仓等存量指标取区间内最后一个采样值，`spot_delta`、`spot_volume`、`perp_delta` 等流量指标为区间合计；采集缺口保留，不插值。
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
