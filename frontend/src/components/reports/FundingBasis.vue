<script setup lang="ts">
import {computed} from 'vue'
import {type Report,signed,list,time} from './shared'
const p=defineProps<{r:Report}>()
const d=computed(()=>p.r.observations.derivatives||{})
const obs=computed(()=>p.r.schema_version==='2.2'?p.r.observations:{})
function countdown(at:string,next:string){
 const minutes=Math.ceil((Date.parse(next)-Date.parse(at))/60000)
 return Math.floor(minutes/60)+'时'+minutes%60+'分'
}
</script>
<template>
<div v-if="d.funding_rate_pct!=null" class="line"><span>资金费率 {{d.funding_interval_hours?d.funding_interval_hours+'h':''}}</span>{{signed(d.funding_rate_pct)}}%</div>
<div v-if="d.funding_annualized_pct!=null" class="line"><span>简单年化</span>{{signed(d.funding_annualized_pct)}}%</div>
<template v-for="(e,key) in d.exchanges" :key="key"><div v-if="e?.perp_basis_pct!=null&&!list(obs.basis_structure).some(a=>a.venue===key)" class="line"><span>{{key}} 永续基差</span>{{signed(e.perp_basis_pct)}}%</div></template>
<div v-for="a in list(obs.funding_history_stats)" :key="a.venue" class="detail">
<b>{{a.venue}} · 每 {{a.interval_hours}}h</b>
<div class="line"><span>已结算 · {{time(a.settled_at)}}</span>{{signed(a.settled_pct)}}%</div>
<div v-if="a.predicted_pct!=null" class="line"><span>下一期预估</span>{{signed(a.predicted_pct)}}%</div>
<div v-if="a.next_at" class="line" :title="time(a.next_at)"><span>快照时距结算</span>{{countdown(a.at,a.next_at)}}</div>
<div v-for="k in [7,30]" :key="k"><div v-if="a['p'+k]!=null" class="line"><span>{{k}} 天结算费率分位</span><b :class="{caution:a['p'+k]>=95||a['p'+k]<=5}">P{{a['p'+k]}}</b></div></div>
<div v-if="a.streak_hours!=null" class="line"><span>连续同向时长</span>{{a.streak_hours>0?'正费率':a.streak_hours<0?'负费率':'中性'}} {{Math.abs(a.streak_hours)}}h</div>
</div>
<div v-for="a in list(obs.basis_structure)" :key="a.venue">
<div class="line"><span>{{a.venue}} 永续基差</span>{{signed(a.perp_pct)}}%</div>
<details v-if="a.quarterly_annual_pct!=null"><summary>季度合约年化基差</summary>{{signed(a.quarterly_annual_pct)}}% · {{time(a.expiry)}} 到期</details>
</div>
</template>
