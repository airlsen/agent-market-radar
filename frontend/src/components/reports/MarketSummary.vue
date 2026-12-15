<script setup lang="ts">
import {type Report,type Data,labels,num,time,list} from './shared'
const dimensions={trend:"趋势方向",demand:"买盘动力",leverage:"杠杆状态",support:"支撑有效性",liquidation:"清算风险",reversal:"反转确认度"}
defineProps<{r:Report;preview:boolean;items:Data[]}>()
</script>
<template>
<section class="lead">
<small>{{preview?'预览 · 尚未保存':'已归档'}}　/　{{r.kind==='historical_review'?'历史复盘':'市场研判'}}　{{time(r.as_of)}} · JSON {{r.schema_version}}</small>
<h2>BTC　${{num(r.observations.spot.price_usd)}}　{{labels[r.analysis.bias]||r.analysis.bias}} <small>置信度 {{labels[r.analysis.confidence]||r.analysis.confidence}}</small></h2>
<b v-if="r.schema_version==='2.2'">{{r.analysis.market_regime?.state}}</b>
<p>{{r.analysis.summary}}</p>
<div v-if="r.schema_version==='2.2'&&r.analysis.market_regime" class="regime">
<template v-for="(name,key) in dimensions" :key="key"><div v-if="r.analysis.market_regime[key]"><small>{{name}}</small><div>{{r.analysis.market_regime[key]}}</div></div></template>
</div>
<details v-if="r.schema_version==='2.2'&&Object.values(r.group_analysis||{}).some(a=>a.change)"><summary>较上次快照的变化</summary>
<template v-for="(a,k) in r.group_analysis" :key="k"><div v-if="a.change" class="line">{{a.change}}</div></template></details>
<div class="stats"><div v-for="f in list(r.forecasts)" :key="f.horizon"><small>{{f.horizon}}</small><b>{{f.base}}</b></div></div>
<details v-if="list(r.forecasts).some(f=>f.bull||f.bear)"><summary>查看各周期多空触发条件</summary>
<div v-for="f in list(r.forecasts)" :key="f.horizon" class="line"><b>{{f.horizon}}</b><span class="up">{{f.bull}}</span><span class="down">{{f.bear}}</span></div></details>
<p v-if="r.analysis.invalidation">失效条件　{{r.analysis.invalidation}}</p>
<details>
<summary>{{items.length?'数据覆盖 '+items.filter(v=>v.status!=='missing').length+'/'+items.length+' · 未采集 '+items.filter(v=>v.status==='missing').length+' · 部分采集 '+items.filter(v=>v.status==='partial').length:'数据说明'}}　查看详情</summary>
<p v-for="v in items.filter(i=>i.status==='missing'||i.status==='partial')" :key="v.title">{{v.title}} · {{v.status==='missing'?v.analysis:v.risk}}</p>
<p v-for="line in r.analysis.limitations" :key="line">{{line}}</p>
</details>
</section>
</template>
<style scoped>
.regime{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:8px}
.regime>div{background:#091c2859;border-radius:9px;padding:10px 14px;font-size:13px}
.regime small{display:block;margin-bottom:4px}
</style>
