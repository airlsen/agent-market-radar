<script setup lang="ts">
import {computed,ref} from 'vue'
import {type Report,type Data,list,num,time,signed} from './shared'
import ActualLiquidations from './ActualLiquidations.vue'
const p=defineProps<{r:Report}>()
const heat=computed(()=>p.r.observations.heatmap)
const snaps=computed(()=>list(heat.value?.snapshots).sort((a,b)=>Date.parse(b.at)-Date.parse(a.at)))
const range=ref(0)
const distance=(price:number)=>100*(price-p.r.observations.spot.price_usd)/p.r.observations.spot.price_usd
function levels(s:Data,side:string){
 return list(s[side]).filter(a=>!range.value||Math.abs(distance(a[0]))<=range.value+1e-9)
}
function change(i:number,side:string,a:Data){
 const prev=snaps.value[i+1]
 if(!prev)return ''
 const old=list(prev[side]).find(b=>a[0]===b[0])
 return !old?'新上榜':old[1]===a[1]?'持平':'Δ '+signed(Number((a[1]-old[1]).toFixed(2)))
}
function removed(i:number,side:string,s:Data){
 return levels(snaps.value[i+1],side).filter(a=>!list(s[side]).some(b=>b[0]===a[0])).map(a=>num(a[0])).join('、')
}
</script>
<template>
<div v-if="snaps.length">
<div class="switch"><button v-for="n in [0,1,2,3,5]" :key="n" :aria-pressed="range===n" @click="range=n">{{n?'±'+n+'%':'全部'}}</button></div>
<div v-for="(snap,i) in snaps" :key="i">
<small>{{time(snap.at)}} · {{heat.window}} 模型强度 M，非美元</small>
<div v-if="!range&&snap.lower_share_pct!=null&&snap.upper_share_pct!=null" class="line">下方 {{snap.lower_share_pct}}% <span>上方 {{snap.upper_share_pct}}%</span></div>
<div v-if="range" class="line"><span v-for="side in ['lower','upper']" :key="side">{{side==='lower'?'下方':'上方'}}上榜合计 {{levels(snap,side).length?num(levels(snap,side).reduce((v,a)=>v+a[1],0))+'M':'无样本'}}</span></div>
<table><thead><tr><th>下方多头</th><th>强度</th><th>上方空头</th><th>强度</th></tr></thead><tbody>
<tr v-for="j in Math.max(levels(snap,'lower').length,levels(snap,'upper').length)" :key="j">
<template v-for="side in ['lower','upper']" :key="side">
<template v-for="a in [levels(snap,side)[j-1]]" :key="side+j">
<td>{{num(a?.[0])}}<br><small v-if="a">{{signed(Number(distance(a[0]).toFixed(2)))}}%</small></td>
<td :class="side==='lower'?'down':'up'">{{num(a?.[1])}}<br><small v-if="a">{{change(i,side,a)}}</small></td>
</template></template></tr></tbody></table>
<template v-if="snaps[i+1]"><div v-for="side in ['lower','upper']" :key="side"><small v-if="removed(i,side,snap)">{{side==='lower'?'下方':'上方'}}退出榜单 {{removed(i,side,snap)}}</small></div></template>
</div>
<small>距离按报告现货价计算。仅比较相同价位，退出榜单无法证明已爆仓。</small>
</div>
<ActualLiquidations v-if="r.schema_version!=='2.2'" :r="r"/>
</template>
