<script setup lang="ts">
import {computed,ref,onMounted,onUnmounted,watch} from 'vue'
import * as echarts from 'echarts'
import {type Data,time,money,num} from './shared'
const p=defineProps<{rows:Data[];liquidation?:boolean}>()
const venues=computed(()=>[...new Set(p.rows.map(t=>t.venue))])
const venue=ref(venues.value[0])
const hours=ref(4)
const all=computed(()=>p.rows.filter(t=>t.venue===venue.value))
const bars=computed(()=>{
 const data=all.value
 return data.slice(-Math.max(1,Math.floor(hours.value*60/data[0].interval_min)))
})
const windows=computed(()=>{
 const step=all.value[0].interval_min
 return [5,15,60].filter(n=>n%step===0&&n<=all.value.length*step).map(n=>{
  const sample=all.value.slice(-n/step)
  const delta=(key:string)=>sample.reduce((sum,t)=>sum+t[key+'_buy']-t[key+'_sell'],0)
  const spot=delta('spot'),futures=delta('futures')
  return {n,spot,futures,signal:spot*futures<0?'背离':!spot||!futures?'中性':spot>0?'同买':'同卖'}
 })
})
const host=ref<HTMLDivElement>()
let chart:echarts.ECharts|undefined
let observer:ResizeObserver|undefined
function draw(){
 const data=bars.value
 const x=data.map(t=>time(t.at))
 function cvd(key:string){
  let sum=0
  return data.map(t=>sum+=t[key+'_buy']-t[key+'_sell'])
 }
 const axis={type:'category',data:x,axisTick:{show:false},axisLabel:{color:'#99acbe',formatter:(s:string)=>s.slice(-8,-3),hideOverlap:true}}
 const y={type:'value',scale:true,splitNumber:2,axisLabel:{color:'#99acbe',formatter:money},splitLine:{lineStyle:{color:'#223447'}}}
 const line=(name:string,values:number[],index:number)=>({name,data:values,type:'line',xAxisIndex:index?1:0,yAxisIndex:index,
  showSymbol:data.length===1,lineStyle:{width:1.6}})
 const bar=(name:string,key:string)=>({name,data:data.map(t=>t[key]),type:'bar',xAxisIndex:1,yAxisIndex:1})
 chart?.setOption({
  animation:false,color:['#92b6ff','#f4a29b','#80dbb0','#dfbb7d'],
  tooltip:{trigger:'axis',renderMode:'richText',confine:true,valueFormatter:num},
  axisPointer:{link:[{xAxisIndex:'all'}]},legend:{textStyle:{color:'#b6cbdd'},itemWidth:13,itemHeight:7},
  grid:[{left:4,right:6,top:42,height:74,containLabel:true},{left:4,right:6,top:134,bottom:4,containLabel:true}],
  xAxis:[{...axis,axisLabel:{show:false}},{...axis,gridIndex:1}],
  yAxis:[y,{...y,gridIndex:1,scale:!p.liquidation},...(p.liquidation?[{...y,gridIndex:1,position:'right',splitLine:{show:false}}]:[])],
  series:[line('价格',data.map(t=>t.price),0),...p.liquidation?
   [bar('多头清算','long'),bar('空头清算','short'),line('OI',data.map(t=>t.oi_usd),2)]:
   [line('合约 CVD',cvd('futures'),1),line('现货 CVD',cvd('spot'),1)]]
 },true)
}
onMounted(()=>{
 chart=echarts.init(host.value!)
 observer=new ResizeObserver(()=>chart?.resize())
 observer.observe(host.value!)
 draw()
})
watch(bars,draw)
onUnmounted(()=>{observer?.disconnect();chart?.dispose()})
</script>
<template>
<div class="switch">
<select v-model="venue" aria-label="数据来源"><option v-for="v in venues" :key="v">{{v}}</option></select>
<button v-for="h in [1,4,24]" :key="h" :aria-pressed="hours===h" @click="hours=h">{{h}}h</button>
</div>
<small>{{bars.length}} × {{bars[0].interval_min}} 分钟 · 截至 {{time(bars[bars.length-1].at)}} · USD</small>
<table v-if="!liquidation&&windows.length">
<thead><tr><th>周期</th><th>现货 ΔCVD</th><th>合约 ΔCVD</th><th>方向</th></tr></thead>
<tbody><tr v-for="w in windows" :key="w.n"><td>{{w.n===60?'1h':w.n+'m'}}</td>
<td>{{money(w.spot)}}</td><td>{{money(w.futures)}}</td><td>{{w.signal}}</td></tr></tbody>
</table>
<div ref="host"  style="height:248px;width:100%" role="img" :aria-label="liquidation?'价格、清算与持仓走势':'价格与累计主动成交差走势'"></div>
<small>{{liquidation?'柱形为已报告清算，右轴为持仓量。':'从窗口首条记录起逐期累加主动买入减卖出。'}}
{{bars.length*bars[0].interval_min!==hours*60?'仅显示可用的完整周期。':''}}</small>
</template>
