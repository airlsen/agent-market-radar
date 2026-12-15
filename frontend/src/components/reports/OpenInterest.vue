<script setup lang="ts">
import {computed} from 'vue'
import {type Report,windows,num,money,tone,signed,oiChange} from './shared'
const p=defineProps<{r:Report}>()
const d=computed(()=>p.r.observations.derivatives||{})
</script>
<template>
<div v-if="d.oi_usd!=null" class="big" :title="num(d.oi_usd)">${{money(d.oi_usd)}}</div>
<table><thead><tr><th>周期</th><th>价格 %</th><th>持仓 %</th></tr></thead>
<tbody><tr v-for="w in windows.filter(k=>oiChange(d,k)!=null)" :key="w"><td>{{w}}</td><td :class="tone(d.price_change_pct?.[w])">{{signed(d.price_change_pct?.[w])}}</td><td :class="tone(oiChange(d,w))">{{signed(oiChange(d,w))}}</td></tr></tbody></table>
</template>
