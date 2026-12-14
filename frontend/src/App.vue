<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts'

type Metric = {exchange:string; instrument:string; metric:string; event_ms:number; value:number; unit:string}
type Source = {source:string; last_attempt_ms:number; last_success_ms:number|null; error:string|null}
type Point = {event_ms:number; value:number; unit:string}
const intervalChoices = ['auto','15m','1h','4h'] as const
type IntervalKey = typeof intervalChoices[number]
const intervalLabels: Record<IntervalKey,string> = {auto:'自动','15m':'15 分钟','1h':'1 小时','4h':'4 小时'}
const autoIntervalMap: Record<number, Exclude<IntervalKey,'auto'>> = {4:'15m',24:'1h',168:'4h'}
const metrics = ref<Metric[]>([])
const sources = ref<Source[]>([])
const price = ref<Point[]>([])
const delta = ref<Point[]>([])
const interest = ref<Point[]>([])
const recentDelta = ref<Point[]>([])
const hours = ref<4|24|168>(24)
const interval = ref<IntervalKey>('auto')
const loading = ref(true)
const error = ref('')
const chartEl = ref<HTMLDivElement|null>(null)
let chart: echarts.ECharts | undefined
let timer: ReturnType<typeof setInterval> | undefined
const find = (metric:string, exchange='binance') => metrics.value.find(m=>m.metric===metric && m.exchange===exchange)
const currentPrice = computed(()=>find('price')?.value)
const currentOi = computed(()=>find('oi_usd')?.value)
const currentFunding = computed(()=>find('funding_latest')?.value)
const okxOi = computed(()=>find('oi_usd','okx')?.value)
const usdAbs = (n:number) => n>=1e9 ? `$${(n/1e9).toFixed(2)}B` : n>=1e6 ? `$${(n/1e6).toFixed(1)}M` : `$${Math.round(n).toLocaleString('en-US')}`
const formatUsd = (n?:number) => n===undefined ? '—' : (n<0?'-':'')+usdAbs(Math.abs(n))
const formatSignedUsd = (n:number) => (n>=0?'+':'-')+usdAbs(Math.abs(n))
const formatPrice = (n?:number) => n===undefined ? '—' : `$${n.toLocaleString('en-US',{maximumFractionDigits:0})}`
const freshness = (ms?:number) => !ms ? '等待采集' : new Date(ms).toLocaleString('zh-CN',{hour12:false})
const windowLabel = computed(()=> hours.value===168 ? '7 天' : `${hours.value} 小时`)
const windowTag = computed(()=> hours.value===168 ? '7D' : `${hours.value}H`)
const activeInterval = computed<Exclude<IntervalKey,'auto'>>(()=> interval.value==='auto' ? autoIntervalMap[hours.value] : interval.value)
const granularityNote = computed(()=>`展示粒度 ${intervalLabels[activeInterval.value]}${interval.value==='auto'?'（自动匹配窗口）':''} · 价格与持仓取区间末值 · 现货主动成交差为区间合计 · 采集缺口保留不插值`)
const buyPressure = computed(()=>recentDelta.value.reduce((a,p)=>a+p.value,0))
const oiTrend = computed(()=>interest.value.length>1 ? interest.value.at(-1)!.value-interest.value[0].value : undefined)
const priceTrend = computed(()=>price.value.length>1 ? (price.value.at(-1)!.value/price.value[0].value-1)*100 : undefined)
const hasEvidence = computed(()=>price.value.length>=3 && delta.value.length>=3 && interest.value.length>=2)
const headline = computed(()=>{
  if (!hasEvidence.value) return '正在积累可分析的数据'
  if (priceTrend.value! > 0 && buyPressure.value > 0 && oiTrend.value! > 0) return '现货买盘与持仓同步增加'
  if (priceTrend.value! > 0 && buyPressure.value <= 0 && oiTrend.value! > 0) return '价格上涨，现货买盘尚未跟随'
  if (priceTrend.value! < 0 && buyPressure.value < 0 && oiTrend.value! > 0) return '现货卖压与持仓同步增加'
  if (oiTrend.value! < 0) return '持仓下降，市场正在去杠杆'
  return '信号分歧，方向尚不明确'
})
const explanation = computed(()=> !hasEvidence.value
  ? '采集开始后，这里会解释价格、现货主动买卖与持仓的关系。数据不足时不生成涨跌判断。'
  : `近 ${windowLabel.value}价格 ${priceTrend.value!>=0?'+':''}${priceTrend.value!.toFixed(2)}%，现货近一小时主动成交差 ${formatSignedUsd(buyPressure.value)}，窗口内币安合约持仓变化 ${oiTrend.value===undefined?'—':formatSignedUsd(oiTrend.value)}。这些是市场状态描述，不构成未来收益预测。`)

async function fetchJson<T>(url:string):Promise<T> { const r=await fetch(url); if(!r.ok) throw new Error(`请求失败 ${r.status}`); return r.json() }
async function refresh(){
  try {
    const iv = activeInterval.value
    const [overview,p,d,o,recent] = await Promise.all([
      fetchJson<{metrics:Metric[];sources:Source[]}>('/api/overview'),
      fetchJson<{points:Point[]}>(`/api/history?metric=price&hours=${hours.value}&interval=${iv}`),
      fetchJson<{points:Point[]}>(`/api/history?metric=spot_delta&hours=${hours.value}&interval=${iv}`),
      fetchJson<{points:Point[]}>(`/api/history?metric=oi_usd&hours=${hours.value}&interval=${iv}`),
      fetchJson<{points:Point[]}>(`/api/history?metric=spot_delta&hours=1&interval=raw`),
    ])
    metrics.value=overview.metrics; sources.value=overview.sources
    price.value=p.points; delta.value=d.points; interest.value=o.points; recentDelta.value=recent.points
    error.value=''; draw()
  } catch(e) { error.value=e instanceof Error?e.message:'数据加载失败' }
  finally { loading.value=false }
}
function draw(){
  if(!chartEl.value) return
  chart ||= echarts.init(chartEl.value)
  const axis=(v:number)=>new Date(v).toLocaleString('zh-CN',{hour:'2-digit',minute:'2-digit',month:'numeric',day:'numeric'})
  chart.setOption({
    animationDuration:450, backgroundColor:'transparent',
    grid:[{left:56,right:48,top:24,height:'49%'},{left:56,right:48,top:'68%',height:'19%'}],
    tooltip:{trigger:'axis',axisPointer:{type:'cross'},backgroundColor:'#141e2f',borderWidth:0,textStyle:{color:'#f0f5fa'},valueFormatter:(v:unknown)=>typeof v==='number'?v.toLocaleString('en-US',{maximumFractionDigits:2}):String(v)},
    legend:{data:['BTC 现货','持仓量','现货主动成交差'],bottom:0,textStyle:{color:'#8290a4',fontSize:11},itemWidth:12,itemHeight:4},
    xAxis:[0,1].map(i=>({type:'time',gridIndex:i,axisLine:{lineStyle:{color:'#273244'}},axisTick:{show:false},axisLabel:{show:i===1,color:'#7e8ba0',formatter:axis,hideOverlap:true},splitLine:{show:false}})),
    yAxis:[{type:'value',gridIndex:0,scale:true,position:'left',axisLabel:{color:'#8290a4',formatter:(v:number)=>'$'+Math.round(v/1000)+'k'},splitLine:{lineStyle:{color:'#202a39'}}},{type:'value',gridIndex:0,scale:true,position:'right',axisLabel:{color:'#8290a4',formatter:(v:number)=>(v/1e9).toFixed(1)+'B'},splitLine:{show:false}},{type:'value',gridIndex:1,axisLabel:{color:'#8290a4',formatter:(v:number)=>(v/1e6).toFixed(0)+'M'},splitLine:{lineStyle:{color:'#202a39'}}}],
    series:[
      {name:'BTC 现货',type:'line',xAxisIndex:0,yAxisIndex:0,data:price.value.map(p=>[p.event_ms,p.value]),symbol:'none',smooth:0.25,lineStyle:{width:2.5,color:'#81e3b4'},areaStyle:{color:new echarts.graphic.LinearGradient(0,0,0,1,[{offset:0,color:'rgba(103,220,160,.22)'},{offset:1,color:'rgba(103,220,160,0)' }])}},
      {name:'持仓量',type:'line',xAxisIndex:0,yAxisIndex:1,data:interest.value.map(p=>[p.event_ms,p.value]),symbol:'none',lineStyle:{width:1.5,color:'#9388ef'},connectNulls:false},
      {name:'现货主动成交差',type:'bar',xAxisIndex:1,yAxisIndex:2,data:delta.value.map(p=>[p.event_ms,p.value]),barMaxWidth:9,itemStyle:{color:(p:{value:number[]})=>p.value[1]>=0?'#4fcfa0':'#ec8e8e'}}
    ]
  },true)
}
const resize=()=>chart?.resize()
watch([hours,interval],refresh)
onMounted(()=>{refresh();timer=setInterval(refresh,60000);window.addEventListener('resize',resize)})
onUnmounted(()=>{if(timer)clearInterval(timer);window.removeEventListener('resize',resize);chart?.dispose()})
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <div class="brand"><div class="brand-icon">◈</div><div><strong>ATLAS<span> / BTC</span></strong><small>MARKET INTELLIGENCE</small></div></div>
      <div class="side-label">WORKSPACE</div>
      <div class="nav-item active"><span class="nav-glyph">▦</span> 市场总览 <span class="nav-arrow">↗</span></div>
      <div class="nav-item disabled"><span class="nav-glyph">⌁</span> 历史回放 <span class="soon">规划中</span></div>
      <div class="nav-item disabled"><span class="nav-glyph">◌</span> 清算事件 <span class="soon">规划中</span></div>
      <div class="side-bottom"><span class="online-dot"></span> 公开市场数据<br><small>仅供研究 · 不提供交易指令</small></div>
    </aside>
    <main class="main">
      <header class="topbar"><div class="breadcrumbs">研究工作台 <span>/</span> <b>BTC 市场总览</b></div><div class="top-right"><span class="live-dot"></span> 自动刷新 · 60 秒 <button class="refresh" @click="refresh">↻ 刷新</button></div></header>
      <div class="content">
        <div class="page-heading"><div><div class="eyebrow">MARKET OVERVIEW <span class="eyebrow-line"></span> BTC / USDT</div><h1>看清行情背后的力量<span class="title-dot">.</span></h1><p>现货买卖、合约持仓与杠杆成本，同一时间轴观察。</p></div><div class="asset-tag"><span class="bitcoin">₿</span><div><b>Bitcoin</b><small>BTC / USDT</small></div></div></div>
        <div v-if="error" class="error-banner">数据连接异常：{{ error }}。下方显示最近一次已保存的数据。</div>
        <section class="hero"><div class="hero-copy"><div class="section-kicker"><span class="pulse"></span> 当前市场状态 · {{ windowTag }} WINDOW</div><h2>{{ headline }}</h2><p>{{ explanation }}</p><div class="hero-foot">基于已保存的公开数据 <span>·</span> {{ hasEvidence?'描述性分析':'数据积累中' }}</div></div><div class="hero-decoration"><div class="ring ring-one"></div><div class="ring ring-two"></div><div class="ring ring-three"></div><div class="ring-center">₿</div></div></section>
        <section class="metrics">
          <div class="metric-card"><div class="metric-top">BTC 现货价格 <span>BINANCE</span></div><strong>{{ formatPrice(currentPrice) }}</strong><div class="metric-foot">{{ freshness(find('price')?.event_ms) }} <span class="tiny-dot"></span> USDT</div></div>
          <div class="metric-card"><div class="metric-top">现货主动成交差 <span>近 1 小时</span></div><strong :class="buyPressure<0?'negative':'positive'">{{ recentDelta.length ? formatSignedUsd(buyPressure) : '—' }}</strong><div class="metric-foot">主动买入 − 主动卖出 <span class="tiny-dot"></span> 币安现货</div></div>
          <div class="metric-card"><div class="metric-top">合约持仓量 <span>BINANCE</span></div><strong>{{ formatUsd(currentOi) }}</strong><div class="metric-foot">{{ freshness(find('oi_usd')?.event_ms) }} <span class="tiny-dot"></span> USD 估算</div></div>
          <div class="metric-card"><div class="metric-top">最新资金费率 <span>BINANCE</span></div><strong>{{ currentFunding===undefined?'—':(currentFunding*100).toFixed(4)+'%' }}</strong><div class="metric-foot">premiumIndex.lastFundingRate <span class="tiny-dot"></span> 交易所接口</div></div>
        </section>
        <section class="chart-panel"><div class="panel-heading"><div><div class="eyebrow muted">MARKET STRUCTURE</div><h3>价格与参与度</h3><p>观察价格、合约持仓及现货主动成交是否同步。</p></div><div class="panel-controls"><div class="control-row"><span class="control-label">窗口</span><div class="segmented"><button v-for="h in [4,24,168] as const" :key="h" :class="{selected:hours===h}" @click="hours=h">{{ h===168?'7 天':h+' 小时' }}</button></div></div><div class="control-row"><span class="control-label">展示粒度</span><div class="segmented"><button v-for="iv in intervalChoices" :key="iv" :class="{selected:interval===iv}" @click="interval=iv">{{ intervalLabels[iv] }}</button></div></div></div></div><p class="granularity-note">{{ granularityNote }}</p><div v-if="loading" class="chart-placeholder">正在加载公开市场数据…</div><div v-else-if="!price.length" class="chart-placeholder">暂无价格数据 · 请检查采集状态</div><div ref="chartEl" class="chart" :class="{hidden:loading||!price.length}"></div></section>
        <section class="lower-grid"><div class="mini-panel"><div class="eyebrow muted">CROSS EXCHANGE</div><h3>交易所对照</h3><div class="exchange-row"><span><i class="exchange-mark binance-mark">◆</i> Binance · BTCUSDT 永续</span><b>{{ formatUsd(currentOi) }}</b></div><div class="exchange-row"><span><i class="exchange-mark okx-mark">⬡</i> OKX · BTC-USDT-SWAP</span><b>{{ formatUsd(okxOi) }}</b></div><p class="panel-note">按交易所分别显示，不将不同口径的持仓量直接相加。</p></div><div class="mini-panel"><div class="eyebrow muted">DATA HEALTH</div><h3>数据采集状态</h3><div v-if="!sources.length" class="health-row">等待首次采集</div><div v-for="source in sources" :key="source.source" class="health-row"><span><i :class="source.error?'status-error':'status-good'"></i>{{ source.source }}</span><small>{{ source.error?source.error:freshness(source.last_success_ms||undefined) }}</small></div><p class="panel-note">数据中断期间保留缺口，不使用插值制造信号。</p></div></section>
        <footer>ATLAS / BTC <span>·</span> 公开数据研究工具 <span>·</span> 市场状态不等于未来价格预测</footer>
      </div>
    </main>
  </div>
</template>
