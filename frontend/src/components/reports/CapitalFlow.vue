<script setup lang="ts">
import {type Report,windows,money,num,tone} from './shared'
const p=defineProps<{r:Report}>()
const flow=(w:string)=>p.r.observations.derivatives?.['net_taker_'+w+'_usd']
</script>
<template>
<table><thead><tr><th>周期</th><th>现货净主动成交</th><th>合约净主动成交</th></tr></thead>
<tbody><tr v-for="w in windows.filter(k=>flow(k))" :key="w"><td>{{w}}</td>
<td v-for="k in ['spot','futures']" :key="k" :title="num(flow(w)[k])" :class="tone(flow(w)[k])">{{money(flow(w)[k])}}</td>
</tr></tbody></table>
</template>
