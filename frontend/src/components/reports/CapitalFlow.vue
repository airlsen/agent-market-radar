<script setup lang="ts">
import {type Report,windows,list,money,num,tone} from './shared'
import SeriesChart from './SeriesChart.vue'
const p=defineProps<{r:Report}>()
const flow=(w:string)=>p.r.observations.derivatives?.['net_taker_'+w+'_usd']
function sync(w:string){
 const {spot,futures}=flow(w)
 if(spot==null||futures==null)return '—'
 return !spot||!futures?'一侧持平':spot*futures<0?'背离':spot>0?'同买':'同卖'
}
</script>
<template>
<table v-if="windows.some(k=>flow(k))"><thead><tr><th>周期</th><th>现货净主动成交</th><th>合约净主动成交</th><th>方向</th></tr></thead>
<tbody><tr v-for="w in windows.filter(k=>flow(k))" :key="w"><td>{{w}}</td>
<td v-for="k in ['spot','futures']" :key="k" :title="num(flow(w)[k])" :class="tone(flow(w)[k])">{{money(flow(w)[k])}}</td>
<td>{{sync(w)}}</td></tr></tbody></table>
<small>USD · 滚动净主动成交，时间窗重叠，不可累加。</small>
<template v-if="r.schema_version==='2.2'">
<SeriesChart v-if="list(r.observations.cvd_series).length" :rows="list(r.observations.cvd_series)"/>
<div v-for="(a,i) in list(r.observations.cvd_divergence)" :key="i" class="line"><span>{{a.venue}} · {{a.window}}</span>{{a.reading}}</div>
</template>
</template>
