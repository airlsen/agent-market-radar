<script setup lang="ts">
import {type Report,list,money,num,time,tone} from './shared'
defineProps<{r:Report}>()
</script>
<template>
<small>价位内主动成交 · USD · 正值为净买入</small>
<div v-for="(a,i) in list(r.observations.price_absorption)" :key="i" class="detail">
 <small>{{a.venue}} · {{a.market==='spot'?'现货':'合约'}} · {{a.window}} · {{time(a.at)}}</small>
 <div class="line"><b>${{num(a.price)}}</b><b :class="tone(a.buy_usd-a.sell_usd)">净额 {{money(a.buy_usd-a.sell_usd)}}</b></div>
 <div v-if="a.buy_usd+a.sell_usd" class="split"><i :style="{width:(100*a.buy_usd/(a.buy_usd+a.sell_usd)||0)+'%'}"/></div>
 <div class="line"><span>主动买 {{money(a.buy_usd)}}</span><span>主动卖 {{money(a.sell_usd)}}</span></div>
 {{a.reaction}} · {{a.reading}}
</div>
<small>吸收为成交与价格反应的推断，无法识别买卖方身份。</small>
</template>
<style scoped>
.split{background:#ed948e;border-radius:3px;height:5px;overflow:hidden}
.split i{display:block;height:100%;background:#6bd2af}
</style>
