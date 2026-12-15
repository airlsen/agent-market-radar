<script setup lang="ts">
import {type Report,type Data,list,windows,money,num,oiChange,signed} from './shared'
import SeriesChart from './SeriesChart.vue'
const p=defineProps<{r:Report}>()
const liq=(w:string)=>p.r.observations.derivatives?.['reported_liquidations_'+w+'_usd']
function share(a:Data){
 return a.long!=null&&a.short!=null&&a.long+a.short>0?num(Number((100*a.long/(a.long+a.short)).toFixed(1)))+'%':'—'
}
</script>
<template>
<div v-if="windows.some(w=>liq(w))">
<small>已报告爆仓 · USD · 汇总窗口不可相加</small>
<table><thead><tr><th>周期</th><th>多头</th><th>空头</th><th>多头占比</th><th>Δ OI %</th></tr></thead><tbody>
<tr v-for="w in windows.filter(k=>liq(k))" :key="w"><td>{{w}}</td>
<td class="down">{{money(liq(w).long)}}</td><td class="up">{{money(liq(w).short)}}</td>
<td>{{share(liq(w))}}</td><td>{{signed(oiChange(r.observations.derivatives,w))}}</td></tr>
</tbody></table></div>
<SeriesChart v-if="r.schema_version==='2.2'&&list(r.observations.liquidation_series).length" liquidation :rows="list(r.observations.liquidation_series)"/>
</template>
