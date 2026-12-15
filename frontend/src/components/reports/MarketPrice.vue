<script setup lang="ts">
import {computed} from 'vue'
import {type Report,num,signed,tone,windows,referenced} from './shared'
const p=defineProps<{r:Report}>()
const changes=computed(()=>p.r.observations.derivatives?.price_change_pct||{})
function levels(side:string){
 const g=p.r.group_analysis
 const points=g?.market_price?.key_levels?.[side]??g?.orderbook?.key_levels?.[side]
 return (Array.isArray(points)?points:referenced(p.r,side).map(o=>o.value)).map(num).join(' · ')
}
</script>
<template>
 <div class="big">${{num(r.observations.spot.price_usd)}}</div>
 <div class="stats"><div v-for="w in windows.filter(k=>changes[k]!=null)" :key="w"><small>{{w}}</small><b :class="tone(changes[w])">{{signed(changes[w])}}%</b></div></div>
 <template v-for="side in ['support','resistance']" :key="side">
  <div v-if="levels(side)" class="line"><span>{{side==='support'?'支撑观察':'压力观察'}}</span>{{levels(side)}}</div>
 </template>
 <div v-if="!levels('support')&&!levels('resistance')" class="line">{{r.analysis.watch_zones_usd?.map((z:number[])=>z.map(num).join(' – ')).join(' / ')}}</div>
</template>
