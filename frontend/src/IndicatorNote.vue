<script setup lang="ts">
defineProps<{item?:{signal:string;confidence:string;status:string;analysis:string;risk:string;change?:string|null}}>()
const names:Record<string,string>={bullish:'偏多',bearish:'偏空',neutral:'中性',mixed:'分歧',unknown:'未判断',high:'高',medium:'中',low:'低'}
</script>
<template>
 <div v-if="item" class="note">
  <template v-if="item.status!=='missing'">
   <span :class="item.signal">{{names[item.signal]}}</span>
   <small>置信度 {{names[item.confidence]}} {{item.status==='partial'?' · 数据不完整':''}}</small>
  </template>
  <small v-else>本次未采集</small>
  <p v-if="item.change" class="change">变化　{{item.change}}</p>
  <p>{{item.analysis}}</p>
  <div class="risk">风险　{{item.risk}}</div>
 </div>
</template>
<style scoped>
.note{margin-top:14px;font-size:13px;color:#cedbe7}
span{display:inline-block;padding:1px 9px;border-radius:6px;margin-right:9px;background:#25354a}
.bullish{background:#173c35;color:#91ebc8}.bearish{background:#432c35;color:#ffacaa}
small,.change{color:#a5bacd;font-size:12px}.risk{color:#e5bd89;font-size:12px}p{margin:7px 0}
</style>
