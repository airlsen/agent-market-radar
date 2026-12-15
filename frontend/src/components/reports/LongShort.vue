<script setup lang="ts">
import {computed} from 'vue'
import {type Report, type Data,num} from './shared'
const p=defineProps<{r:Report}>()
const exchanges=computed<Data>(()=>p.r.observations.derivatives?.exchanges||{})
const rows={accounts:'全体账户',top_accounts:'大户账户',top_positions:'大户持仓',taker_ratio_24h:'主动买卖 · 24h'}
</script>
<template>
<table><thead><tr><th>比值</th><th v-for="(_,key) in exchanges" :key="key">{{key}}</th></tr></thead>
<tbody><template v-for="(name,id) in rows" :key="id"><tr v-if="Object.values(exchanges).some(e=>e?.[id]!=null)"><td>{{name}}</td><td v-for="(e,key) in exchanges" :key="key">{{num(e?.[id])}}</td></tr></template></tbody></table>
</template>
