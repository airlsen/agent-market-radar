<script setup lang="ts">
import {type Report,list,time,money,num} from './shared'
defineProps<{r:Report}>()
</script>
<template>
<div v-for="(e,i) in list(r.observations.wallet_activity?.events)" :key="i">
<small>{{e.venue}} · {{e.market}} · {{e.event_at?time(e.event_at):'历史事件'}}</small>
<code>{{e.address||'未公开地址'}}</code>
<div class="line">{{e.side==='long'?'多头':e.side==='short'?'空头':e.side}} {{e.event==='liquidation'?'清算':e.event}}
<b :title="num(e.reported_notional_usd_approx)">{{money(e.reported_notional_usd_approx)}} USD</b></div>
<div v-if="e.reported_price_usd_approx!=null" class="line"><span>事件价格</span>${{num(e.reported_price_usd_approx)}}</div>
</div>
<small v-if="!r.group_analysis?.whales">{{r.observations.wallet_activity?.coverage}}</small>
</template>
