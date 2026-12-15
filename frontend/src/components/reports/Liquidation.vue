<script setup lang="ts">
import {computed} from 'vue'
import {type Report,list,num,time,windows,money} from './shared'
const p=defineProps<{r:Report}>()
const heat=computed(()=>p.r.observations.heatmap)
const liq=(w:string)=>p.r.observations.derivatives?.['reported_liquidations_'+w+'_usd']
</script>
<template>
<div v-for="(snap,i) in list(heat?.snapshots)" :key="i">
<small>{{time(snap.at)}} · {{heat.window}} 模型强度 M，非美元</small>
<div v-if="snap.lower_share_pct!=null&&snap.upper_share_pct!=null" class="line">下方 {{snap.lower_share_pct}}% <span>上方 {{snap.upper_share_pct}}%</span></div>
<table><thead><tr><th>下方多头</th><th>强度</th><th>上方空头</th><th>强度</th></tr></thead><tbody>
<tr v-for="j in Math.max(snap.lower?.length||0,snap.upper?.length||0)" :key="j">
<template v-for="side in ['lower','upper']" :key="side"><td>{{num(snap[side]?.[j-1]?.[0])}}</td><td :class="side==='lower'?'down':'up'">{{num(snap[side]?.[j-1]?.[1])}}</td></template>
</tr></tbody></table></div>
<div v-if="windows.some(w=>liq(w))">
<small>实际爆仓 · USD</small>
<table><thead><tr><th>周期</th><th>多头</th><th>空头</th></tr></thead><tbody>
<tr v-for="w in windows.filter(k=>liq(k))" :key="w"><td>{{w}}</td><td v-for="side in ['long','short']" :key="side" :title="num(liq(w)[side])">{{money(liq(w)[side])}}</td></tr>
</tbody></table></div>
</template>
