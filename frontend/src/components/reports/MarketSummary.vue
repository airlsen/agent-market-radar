<script setup lang="ts">
import {type Report,type Data,labels,num,time,list} from './shared'
defineProps<{r:Report;preview:boolean;items:Data[]}>()
</script>
<template>
<section class="lead">
<small>{{preview?'预览 · 尚未保存':'已归档'}}　/　{{r.kind==='historical_review'?'历史复盘':'市场研判'}}　{{time(r.as_of)}} · JSON {{r.schema_version}}</small>
<h2>BTC　${{num(r.observations.spot.price_usd)}}　{{labels[r.analysis.bias]||r.analysis.bias}} <small>置信度 {{labels[r.analysis.confidence]||r.analysis.confidence}}</small></h2>
<p>{{r.analysis.summary}}</p>
<div class="stats"><div v-for="f in list(r.forecasts)" :key="f.horizon"><small>{{f.horizon}}</small><b>{{f.base}}</b></div></div>
<p v-if="r.analysis.invalidation">失效条件　{{r.analysis.invalidation}}</p>
<details>
<summary>{{items.length?'数据覆盖 '+items.filter(v=>v.status!=='missing').length+'/'+items.length+' · 未采集 '+items.filter(v=>v.status==='missing').length+' · 部分采集 '+items.filter(v=>v.status==='partial').length:'数据说明'}}　查看详情</summary>
<p v-for="v in items.filter(i=>i.status==='missing'||i.status==='partial')" :key="v.title">{{v.title}} · {{v.status==='missing'?v.analysis:v.risk}}</p>
<p v-for="line in r.analysis.limitations" :key="line">{{line}}</p>
</details>
</section>
</template>
