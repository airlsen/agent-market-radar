<script setup lang="ts">
import {computed} from 'vue'
import {type Report,signed} from './shared'
const p=defineProps<{r:Report}>()
const d=computed(()=>p.r.observations.derivatives||{})
</script>
<template>
<div v-if="d.funding_rate_pct!=null" class="line"><span>资金费率 {{d.funding_interval_hours?d.funding_interval_hours+'h':''}}</span>{{signed(d.funding_rate_pct)}}%</div>
<div v-if="d.funding_annualized_pct!=null" class="line"><span>简单年化</span>{{signed(d.funding_annualized_pct)}}%</div>
<template v-for="(e,key) in d.exchanges" :key="key"><div v-if="e?.perp_basis_pct!=null" class="line"><span>{{key}} 永续基差</span>{{signed(e.perp_basis_pct)}}%</div></template>
</template>
