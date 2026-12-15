<script setup lang="ts">
import {computed} from 'vue'
import {type Report,type Group,type Data,definitions,labels,referenced,num} from './shared'
import MarketSummary from './MarketSummary.vue'
import MarketPrice from './MarketPrice.vue'
import CapitalFlow from './CapitalFlow.vue'
import OpenInterest from './OpenInterest.vue'
import FundingBasis from './FundingBasis.vue'
import LongShort from './LongShort.vue'
import OrderBook from './OrderBook.vue'
import Liquidation from './Liquidation.vue'
import Absorption from './Absorption.vue'
import ActualLiquidations from './ActualLiquidations.vue'
import Whales from './Whales.vue'
import IndicatorNote from '../../IndicatorNote.vue'
const props=defineProps<{r:Report;preview:boolean}>()
const components={market_price:MarketPrice,capital_flow:CapitalFlow,open_interest:OpenInterest,
 funding_basis:FundingBasis,long_short:LongShort,orderbook:OrderBook,liquidation:Liquidation,whales:Whales,price_absorption:Absorption,actual_liquidations:ActualLiquidations}
const items=computed(()=>props.r.schema_version==='1.0'?{}:props.r.indicators||{})
const extra=['spot_cvd','futures_cvd','spot_trades','oi_btc','funding_percentile','wallet_positions','futures_walls']
const groups=computed(()=>{
 const r=props.r
 const d=r.observations.derivatives||{}
 const s=r.observations.spot
 const modern=r.schema_version==='2.2'
 const has=(...keys:string[])=>modern && keys.some(k=>r.observations[k]?.length)
 const actual=Object.keys(d).some(k=>k.startsWith('reported_liquidations_')&&d[k])
 const visible:Record<Group,unknown>={
  market_price:true,capital_flow:has("cvd_series","cvd_divergence")||Object.keys(d).some(k=>k.startsWith('net_taker_')&&d[k]),
  open_interest:has('oi_by_exchange','oi_price_alignment')||d.oi_usd!=null||d.oi_changes||d.oi_change_1h_pct!=null,
  funding_basis:has('funding_history_stats','basis_structure')||d.funding_rate_pct!=null||Object.values<Data>(d.exchanges||{}).some(v=>v?.perp_basis_pct!=null),
  long_short:Object.values<Data>(d.exchanges||{}).some(e=>['accounts','top_accounts','top_positions','taker_ratio_24h'].some(k=>e?.[k]!=null)),orderbook:has('wall_changes','depth_levels')||s.depth_1pct_usd||s.walls_usd?.length||d.walls_usd?.length||s.imbalance_pct!=null,
  liquidation:r.observations.heatmap?.snapshots?.length||(!modern&&actual),
  actual_liquidations:modern&&(actual||has('liquidation_series')),
  price_absorption:has('price_absorption'),
  whales:r.observations.wallet_activity?.events?.length
 }
 return (Object.keys(definitions) as Group[]).map(id=>{
  const [title,...keys]=definitions[id]
  if(!modern&&id==='liquidation'){
   keys.push(...definitions.actual_liquidations.slice(1))
  }
  const notes=keys.filter(k=>items.value[k]&&items.value[k].status!=='missing')
  const insights=modern||r.schema_version==='2.1'?r.group_analysis?.[id]:undefined
  const rows=notes.filter(k=>extra.includes(k)&&
   !(has('cvd_series')&&['spot_cvd','futures_cvd'].includes(k))&&
   !(has('funding_history_stats')&&k==='funding_percentile')&&!(k==='futures_walls'&&d.walls_usd?.length))
   .flatMap(k=>referenced(r,k).map(row=>({...row,title:items.value[k].title})))
  return {id,title:!modern&&id==='liquidation'?'清算与爆仓':title,notes,insights,rows}
 }).filter(g=>visible[g.id]||(!['actual_liquidations','price_absorption'].includes(g.id)&&g.notes.length))
})
</script>
<template>
<MarketSummary :r="r" :preview="preview" :items="Object.values(items)"/>
<div class="groups" :class="{modern:r.schema_version==='2.2'}">
<section v-for="g in groups" :key="g.id" class="indicator" :data-group="g.id">
 <h3>{{g.title}} <small v-if="g.insights && g.insights.signal!=='unknown'" :class="g.insights.signal">{{labels[g.insights.signal]}} · 置信度 {{labels[g.insights.confidence]}}</small></h3>
 <div class="figures">
  <component :is="components[g.id]" :r="r"/>
  <div class="line" v-for="(row,i) in g.rows" :key="i"><span>{{row.title}} · {{row.label}}</span>{{typeof row.value==='number'?num(row.value):row.value}}</div>
 </div>
 <div v-if="g.insights" class="insight">
  <small v-if="g.insights.change">{{g.insights.change}}</small>
  <p>{{g.insights.summary}}</p>
  <div class="caution">风险　{{g.insights.risk}}</div>
 </div>
 <p v-else-if="g.id==='orderbook' && r.analysis.orderbook_analysis?.summary">{{r.analysis.orderbook_analysis?.summary}}</p>
 <details v-if="g.notes.length">
  <summary>单项分析 · {{g.notes.length}}</summary>
  <div v-for="k in g.notes" :key="k" class="detail"><b>{{items[k].title}}</b><IndicatorNote :item="items[k]"/></div>
 </details>
</section>
</div>
</template>
<style>
.archive article{font-variant-numeric:tabular-nums}
.archive .groups{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-bottom:16px}
.archive .indicator,.archive .lead{min-width:0;padding:20px;background:#121e2c;border-radius:15px}
.archive .lead{background:linear-gradient(120deg,#193635,#132233);margin-bottom:16px}
.archive article small{color:#9caec1;font-size:12px;font-weight:400}
.archive article h3,.archive .line{display:flex;justify-content:space-between;gap:8px;align-items:baseline;flex-wrap:wrap}
.archive article h3{font-size:16px;margin:0 0 14px}
.archive article h2{font-size:20px;margin:8px 0}
.archive .line{padding:5px 0}
.archive .line span{color:#a3b7ca}
.archive .stats{display:flex;flex-wrap:wrap;gap:10px 20px;margin:10px 0}
.archive .stats b{display:block}
.archive .big{font-size:24px;font-weight:650}
.archive .figures{overflow-x:auto;font-size:13px}
.archive .figures table{width:100%;white-space:nowrap;border-collapse:collapse;margin:4px 0 12px}
.archive .figures td,.archive .figures th{text-align:right;padding:5px 0 5px 8px}
.archive .figures th{font-size:12px;color:#a4b7c9;font-weight:400}
.archive .figures :is(th,td):first-child{text-align:left;padding-left:0}
.archive .up,.archive small.bullish{color:#82e4b4}
.archive .down,.archive small.bearish{color:#ffa19b}
.archive .caution,.archive small.mixed{color:#e8be87;font-size:12px}
.archive .insight{margin-top:12px;font-size:13px;color:#d5e1ec}
.archive .insight p{margin:6px 0}
.archive article summary{cursor:pointer;color:#97bfce;font-size:12px;margin-top:12px}
.archive .detail{margin:13px 0;padding:12px;background:#0d1824;border-radius:10px}
.archive code{display:block;user-select:all;color:#a7e6bd;margin:5px 0}
.archive .switch button{background:#203248;color:#bfcfde;border:0;padding:6px 14px;border-radius:6px}
.archive .switch button[aria-pressed=true]{background:#20483d;color:#acf0cb}
@container(min-width:681px){
 .archive .groups:not(.modern) [data-group=liquidation],.archive [data-group=whales]{grid-column:1/-1}
 .archive .groups:not(.modern) [data-group=liquidation] .figures{display:grid;grid-template-columns:1.15fr 1fr;gap:24px;align-items:start}
}
@container(max-width:680px){.archive .groups{grid-template-columns:1fr}.archive .indicator{padding:16px}}
.archive .figures{min-width:0}
.archive .switch{display:flex;flex-wrap:wrap;gap:4px;margin:8px 0}
.archive .figures select{background:#203248;color:#cde2ed;border:0;border-radius:6px;padding:6px;max-width:100%}
.archive .indicator{overflow-wrap:anywhere}
.archive .figures tbody tr:nth-child(odd){background:#ffffff04}
.archive .figures td{font-variant-numeric:tabular-nums}
.archive .figures .wrap{white-space:normal;min-width:90px;text-align:left}
.archive .figures summary{margin-bottom:8px}
</style>
