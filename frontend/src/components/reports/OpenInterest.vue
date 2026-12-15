<script setup lang="ts">
import {computed,ref} from 'vue'
import {type Report,type Data,windows,num,money,tone,signed,oiChange,list,time} from './shared'
const p=defineProps<{r:Report}>()
const d=computed(()=>p.r.observations.derivatives||{})
const obs=computed(()=>p.r.schema_version==='2.2'?p.r.observations:{})
const venue=ref(d.value.oi_usd==null&&!d.value.oi_changes?(obs.value.oi_by_exchange?.[0]?.venue??obs.value.oi_price_alignment?.[0]?.venue??''):'')
const totals=computed(()=>list(obs.value.oi_by_exchange))
const rows=computed(()=>list(obs.value.oi_price_alignment))
const venues=computed(()=>[...new Set([...totals.value,...rows.value].map(x=>x.venue))])
const total=computed(()=>totals.value.find(t=>t.venue===venue.value))
const table=computed<Data[]>(()=>venue.value?rows.value.filter(t=>t.venue===venue.value):
 windows.filter(w=>oiChange(d.value,w)!=null).map(w=>({window:w,price_pct:d.value.price_change_pct?.[w],
 oi_pct:oiChange(d.value,w),change_usd:d.value.oi_changes?.[w]?.[0]})))
function direction(v:number){return v==null?'—':v>0?'↑':v<0?'↓':'平'}
</script>
<template>
<div v-if="venues.length" class="switch">
<button v-for="v in d.oi_usd!=null||d.oi_changes||d.oi_change_1h_pct!=null?['',...venues]:venues" :key="v" :aria-pressed="venue===v" @click="venue=v">{{v||'汇总'}}</button>
</div>
<template v-if="venue">
 <div v-if="total" class="big">${{money(total.oi_usd)}} <small>{{num(total.oi_btc)}} BTC · {{time(total.at)}}</small></div>
 <small v-else-if="!table.length">本次未采集该平台持仓</small>
</template>
<div v-else-if="d.oi_usd!=null" class="big" :title="num(d.oi_usd)">${{money(d.oi_usd)}}</div>
<table v-if="table.length"><thead><tr><th>周期</th><th>价格 %</th><th>OI %</th><th>Δ USD</th><th v-if="venue">Δ BTC / %</th><th>价 / 仓</th></tr></thead>
<tbody><tr v-for="t in table" :key="t.window" :title="t.at?time(t.at):''"><td>{{t.window}}</td>
<td :class="tone(t.price_pct)">{{signed(t.price_pct)}}</td><td :class="tone(t.oi_pct)">{{signed(t.oi_pct)}}</td>
<td :class="tone(t.change_usd)">{{money(t.change_usd)}}</td>
<td v-if="venue">{{signed(t.change_btc)}} / {{signed(t.btc_pct)}}</td>
<td>{{t.reading||direction(t.price_pct)+' / '+direction(t.btc_pct??t.oi_pct)}}</td></tr></tbody></table>
<small>联动优先采用 BTC 数量变化，缺失时使用美元 OI，受价格波动影响。</small>
</template>
