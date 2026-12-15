<script setup lang="ts">
import {computed,ref} from 'vue'
import {type Report,type Data,list,time,tone,num,signed,money} from './shared'
const p=defineProps<{r:Report}>()
const books=computed(()=>[p.r.observations.spot,p.r.observations.derivatives])
const scoped=(key:string,idx:number)=>p.r.schema_version==='2.2'?list(p.r.observations[key]).filter(a=>a.market===['spot','futures'][idx]):[]
const available=(idx:number)=>!!(books.value[idx]?.walls_usd?.length||books.value[idx]?.depth_1pct_usd||books.value[idx]?.imbalance_pct!=null||scoped('depth_levels',idx).length||scoped('wall_changes',idx).length)
function status(a:Data){
 if(a.previous_usd===a.current_usd)return '持平'
 if(!a.previous_usd)return '新增'
 if(!a.current_usd)return '消失'
 return a.current_usd>a.previous_usd?'增厚':'减薄'
}
function imbalance(a:Data){
 return a.bid+a.ask?signed(Number((100*(a.bid-a.ask)/(a.bid+a.ask)).toFixed(2)))+'%':'—'
}
const mode=ref(available(0)||!available(1)?0:1)
const book=computed(()=>books.value[mode.value]||{})
</script>
<template>
<div v-if="available(1)&&available(0)" class="switch">
<button v-for="(name,i) in ['现货','合约']" :key="i" :aria-pressed="mode===i" @click="mode=i">{{name}}</button></div>
<small v-else>{{mode?'合约':'现货'}} · USD</small>
<div v-if="book.depth_1pct_usd||book.imbalance_pct!=null" class="stats">
<div v-for="side in ['bid','ask']" :key="side"><small>{{side==='bid'?'下方 1% 买盘':'上方 1% 卖盘'}}</small><b :title="num(book.depth_1pct_usd?.[side])">{{money(book.depth_1pct_usd?.[side])}}</b></div>
<div v-if="book.imbalance_pct!=null"><small>盘口失衡</small><b>{{signed(book.imbalance_pct)}}%</b></div>
</div>
<table v-if="scoped('depth_levels',mode).length"><thead><tr><th>平台 / 范围</th><th>买盘 USD</th><th>卖盘 USD</th><th>失衡</th></tr></thead>
<tbody><tr v-for="(a,i) in scoped('depth_levels',mode)" :key="i" :title="time(a.at)"><td>{{a.venue}} ±{{a.distance_pct}}%</td><td>{{money(a.bid)}}</td><td>{{money(a.ask)}}</td><td :class="tone(a.bid-a.ask)">{{imbalance(a)}}</td></tr></tbody></table>
<table v-if="book.walls_usd?.length"><thead><tr><th>方向</th><th>价位</th><th>金额</th><th>距现价</th><th>已挂</th></tr></thead>
<tbody><tr v-for="(w,i) in list(book.walls_usd)" :key="i"><td :class="w.side==='bid'?'up':'down'">{{w.side==='bid'?'买墙':w.side==='ask'?'卖墙':'—'}}</td><td>{{num(w.price)}}</td><td :title="num(w.value)">{{money(w.value)}}</td><td>{{w.distance_pct==null?'—':signed(w.distance_pct)+'%'}}</td><td>{{w.display_age_min==null?'—':num(w.display_age_min)+' 分'}}</td></tr></tbody></table>
<template v-if="scoped('wall_changes',mode).length">
<small>挂单变化 · USD · 消失可能来自撤单或成交</small>
<table><thead><tr><th>平台 / 方向</th><th>价位</th><th>现额</th><th>变化</th><th>分钟</th><th>状态</th></tr></thead>
<tbody><tr v-for="(a,i) in scoped('wall_changes',mode)" :key="i" :title="time(a.at)">
<td>{{a.venue}} {{a.side==='bid'?'买':'卖'}}</td><td>{{num(a.price)}}</td><td>{{money(a.current_usd)}}</td><td>{{money(a.current_usd-a.previous_usd)}}</td><td>{{num(a.age_min)}}</td><td>{{status(a)}}</td>
</tr></tbody></table></template>
</template>
