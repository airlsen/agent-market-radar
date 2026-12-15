<script setup lang="ts">
import {computed,ref} from 'vue'
import {type Report,list,num,signed,money} from './shared'
const p=defineProps<{r:Report}>()
const books=computed(()=>[p.r.observations.spot,p.r.observations.derivatives])
const mode=ref(books.value[0]?.walls_usd?.length||!books.value[1]?.walls_usd?.length?0:1)
const book=computed(()=>books.value[mode.value]||{})
</script>
<template>
<div v-if="books[1]?.walls_usd?.length" class="switch">
<button v-for="(name,i) in ['现货','合约']" :key="i" :aria-pressed="mode===i" @click="mode=i">{{name}}</button></div>
<small v-else>现货 · USD</small>
<div class="stats">
<div v-for="side in ['bid','ask']" :key="side"><small>{{side==='bid'?'下方 1% 买盘':'上方 1% 卖盘'}}</small><b :title="num(book.depth_1pct_usd?.[side])">{{money(book.depth_1pct_usd?.[side])}}</b></div>
<div v-if="book.imbalance_pct!=null"><small>盘口失衡</small><b>{{signed(book.imbalance_pct)}}%</b></div>
</div>
<table v-if="book.walls_usd?.length"><thead><tr><th>方向</th><th>价位</th><th>金额</th><th>距现价</th><th>已挂</th></tr></thead>
<tbody><tr v-for="(w,i) in list(book.walls_usd)" :key="i"><td :class="w.side==='bid'?'up':'down'">{{w.side==='bid'?'买墙':w.side==='ask'?'卖墙':'—'}}</td><td>{{num(w.price)}}</td><td :title="num(w.value)">{{money(w.value)}}</td><td>{{w.distance_pct==null?'—':signed(w.distance_pct)+'%'}}</td><td>{{w.display_age_min==null?'—':num(w.display_age_min)+' 分'}}</td></tr></tbody></table>
</template>
