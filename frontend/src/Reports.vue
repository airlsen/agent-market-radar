<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import ReportGroups from './components/reports/ReportGroups.vue'
import {type Report,labels,num as fmt,time} from './components/reports/shared'
defineEmits(['market'])
type Entry = {schema_version:string; report_id:string; as_of:string; bias:string; price_usd:number }
const history = ref<Entry[]>([])
const current = ref<Report>()
const preview = ref<Report>()
const importing = ref(false)
const draft = ref('')
const busy = ref(false)
const error = ref('')
const notice = ref('')
const report = computed(()=>importing.value ? preview.value : current.value)
const days=ref<{day:string;count:number}[]>([])
const selectedDay=ref('')
const drawer=ref(false)
const collapsed=ref(false)
const onlyChanges=ref(false)
const following=ref(true)
const dateOf=(s:string)=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(s))
const selectedIndex=computed(()=>history.value.findIndex(r=>r.report_id===current.value?.report_id))
const points=computed(()=>{
 const rows=[...history.value].reverse()
 const prices=rows.map(r=>r.price_usd),lo=Math.min(...prices),hi=Math.max(...prices)
 const first=Date.parse(rows[0]?.as_of||''),last=Date.parse(rows.at(-1)?.as_of||'')
 return rows.map(r=>({...r,x:20+(Date.parse(r.as_of)-first)/Math.max(1,last-first)*760,y:115-(r.price_usd-lo)/Math.max(1,hi-lo)*95}))
})
const visibleHistory=computed(()=>history.value.filter((r,i,a)=>!onlyChanges.value||i===0||r.bias!==a[i+1]?.bias))
async function loadDay(day:string,id?:string){
 selectedDay.value=day
 history.value=await api('?date='+day)
 const row=history.value.find(r=>r.report_id===id)||history.value[0]
 current.value=row?await api('/'+encodeURIComponent(row.report_id)):undefined
 localStorage.setItem('radar.selected',JSON.stringify({day,id:row?.report_id}))
}
function chooseDay(day:string){if(!day)return;following.value=false;return run(()=>loadDay(day))}
function latest(){following.value=true;return run(async()=>{days.value=await api('/days');if(days.value[0])await loadDay(days.value[0].day)})}
function moreDays(){return run(async()=>{const more=await api('/days?before='+days.value.at(-1)?.day);days.value.push(...more)})}
function neighbor(offset:number){const row=history.value[selectedIndex.value+offset];if(row)select(row.report_id)}
async function api(path='',body?:string){
  const r=await fetch('/api/reports'+path,body===undefined?{}:{
    method:'POST',headers:{'Content-Type':'application/json'},body
  })
  const data=await r.json()
  if(!r.ok) throw new Error(data.detail || '请求失败')
  return data
}
async function run(fn:()=>Promise<void>){
  if(busy.value)return
  busy.value=true
  error.value=notice.value=''
  try{await fn()}catch(e){error.value=e instanceof Error?e.message:'请求失败，请检查后端'}
  finally{busy.value=false}
}
function select(id:string){
  following.value=false
  return run(async()=>{current.value=await api('/'+encodeURIComponent(id));localStorage.setItem('radar.selected',JSON.stringify({day:selectedDay.value,id}));drawer.value=false})
}
function toggle(){
  importing.value=!importing.value
  preview.value=undefined
  draft.value=error.value=notice.value=''
}
function upload(event:Event){
  const input=event.target as HTMLInputElement
  const file=input.files?.[0]
  input.value=''
  if(file)run(async()=>{
    preview.value=undefined
    draft.value=''
    if(file.size>1048576)throw new Error('单份报告不能超过 1 MiB')
    draft.value=await file.text()
    preview.value=await api('/validate',draft.value)
  })
}
function save(){
  run(async()=>{
    const doc:Report=await api('',draft.value)
    current.value=doc
    toggle()
    notice.value='已保存到本地数据库'
    days.value=await api('/days');await loadDay(dateOf(doc.as_of),doc.report_id)
  })
}
const autoKey='radar.autoSync'
const automatic=ref(localStorage.getItem(autoKey)==='1')
const syncing=ref(false)
const syncMessage=ref('')
const syncError=ref('')
let timer:number|undefined

async function syncReports(){
  if(syncing.value||busy.value||importing.value)return
  syncing.value=true
  syncError.value=''
  try{
    const result=await api('/sync','{}')
    days.value=await api('/days')
    if(!importing.value&&!busy.value&&following.value&&days.value[0]){
      await loadDay(days.value[0].day)
    }
    const source=result.source==='local'?'部署目录':'项目目录'
    syncMessage.value=source+' · 新增 '+result.added+' 份'+(result.remaining?' · 待处理 '+result.remaining+' 份':'')
    syncError.value=[result.warning,...result.errors].filter(Boolean).join(' · ')
  }catch(e){
    syncMessage.value=''
    syncError.value=e instanceof Error?e.message:'同步失败，请稍后重试'
  }finally{syncing.value=false}
}
function autoTick(){
  if(automatic.value&&!document.hidden)void syncReports()
}
function changeAuto(){
  localStorage.setItem(autoKey,automatic.value?'1':'0')
  autoTick()
}
onMounted(async()=>{
  timer=window.setInterval(autoTick,60000)
  document.addEventListener('visibilitychange',autoTick)
  await run(async()=>{
    days.value=await api('/days')
    let saved:{day?:string;id?:string}={}
    try{saved=JSON.parse(localStorage.getItem('radar.selected')||'{}')}catch{}
    following.value=!saved.id
    const day=saved.day||days.value[0]?.day
    if(day)await loadDay(day,saved.id)

  })
  autoTick()
})
onUnmounted(()=>{
  window.clearInterval(timer)
  document.removeEventListener('visibilitychange',autoTick)
})
</script>

<template>
 <main class="main archive">
  <div class="bar"><button class="mobile" @click="$emit('market')">市场总览</button>
    <span>ATLAS　/　BTC　 ·　北京时间</span>
    <div v-if="!importing" class="sync">
      <label><input type="checkbox" v-model="automatic" @change="changeAuto">每分钟同步</label>
      <button :disabled="busy||syncing" @click="syncReports">{{syncing?'同步中…':'同步报告'}}</button>
    </div>
    <button :disabled="busy" @click="toggle">{{ importing?'取消导入':'＋ 导入分析' }}</button>
  </div>
  <p v-if="!importing&&syncMessage" role="status">{{syncMessage}}</p>
  <p v-if="!importing&&syncError" role="alert" class="err">{{syncError}}</p>
  <p v-if="error" role="alert" class="err">{{error}}</p>
  <p v-if="notice" role="status">{{notice}}</p>
  <section v-if="importing">
    <h2>导入分析 JSON · 支持 1.0 至 2.2</h2>
    <input type="file" aria-label="选择 JSON 文件" :disabled="busy" accept=".json,application/json" @change="upload">
    <textarea v-model="draft" :disabled="busy" aria-label="报告 JSON" placeholder="也可以直接粘贴 JSON，最大 1 MiB" @input="preview=undefined;error=''"/>
    <button v-if="!preview" :disabled="busy||!draft.trim()" @click="run(async()=>{preview=await api('/validate',draft)})">校验并预览</button>
    <button v-else :disabled="busy" @click="save">确认保存</button>
  </section>
  <div v-if="drawer" class="overlay" @click.self="drawer=false">
   <section class="drawer" role="dialog" aria-modal="true" aria-label="当日快照" @keydown.esc="drawer=false">
    <div class="controls"><h2>{{selectedDay}} 快照</h2><button @click="drawer=false">关闭</button></div>
    <label><input type="checkbox" v-model="onlyChanges"/>仅看方向变化</label>
    <div class="list"><button v-for="row in visibleHistory" :key="row.report_id" @click="select(row.report_id)" :disabled="busy" :class="{chosen:row.report_id===current?.report_id}">{{time(row.as_of)}} · {{fmt(row.price_usd)}} · {{labels[row.bias]}}</button></div>
   </section>
  </div>
  <div class="layout" :class="{single:importing||collapsed}">
   <section v-if="!importing&&!collapsed" class="daynav">
    <h2>分析历史</h2>
    <button @click="latest" :disabled="busy">回到最新</button>
    <input aria-label="选择历史日期" type="date" :value="selectedDay" @change="chooseDay(($event.target as HTMLInputElement).value)"/>
    <div class="list">
     <button v-for="day in days" :key="day.day" :class="{chosen:day.day===selectedDay}" @click="chooseDay(day.day)" :disabled="busy">
      {{day.day}} <small>{{day.count}} 份</small>
     </button>
    </div>
    <button @click="moreDays" :disabled="busy||!days.length">更早记录</button>
   </section>
   <article v-if="report">
    <section v-if="!importing" class="timeline">
     <div class="controls"><button @click="collapsed=!collapsed">{{collapsed?'展开日期':'收起日期'}}</button><b>{{selectedDay}}</b><span>{{history.length}} 份快照 · 北京时间</span></div>
     <svg v-if="points.length" viewBox="0 0 800 140" role="img" aria-label="当日采样价格，点击圆点查看报告">
      <polyline :points="points.map(p=>p.x+','+p.y).join(' ')" fill="none" stroke="#8095f5" stroke-width="2"/>
      <circle v-for="p in points" :key="p.report_id" :cx="p.x" :cy="p.y" :r="p.report_id===current?.report_id?6:4" :fill="p.report_id===current?.report_id?'#a78bfa':p.bias==='bullish'?'#6ee7b7':p.bias==='bearish'?'#fda4af':'#fbbf24'" tabindex="0" role="button" :aria-label="time(p.as_of)+' '+p.price_usd" @click="select(p.report_id)" @keydown.enter="select(p.report_id)"><title>{{time(p.as_of)}} · {{fmt(p.price_usd)}} · {{labels[p.bias]}}</title></circle>
     </svg>
     <small>报告采样价 · 连线不代表期间完整市场走势</small>
     <div class="controls"><button @click="neighbor(1)" :disabled="busy||selectedIndex>=history.length-1">上一份</button><span>{{time(report.as_of)}}</span><button @click="neighbor(-1)" :disabled="busy||selectedIndex<=0">下一份</button><button @click="drawer=true">全部快照</button><button @click="latest" :disabled="busy">回到最新</button></div>
     <small v-if="!following">正在查看历史快照，自动同步不会切换当前报告。</small>
    </section>
    <ReportGroups :key="report.report_id" :r="report" :preview="importing"/>
    <details><summary>数据来源与完整 JSON · {{report.report_id}}</summary><pre>{{JSON.stringify(report,null,2)}}</pre></details>
   </article>
   <section v-else-if="!importing">{{busy?'读取中…':selectedDay+' 暂无报告，请选择其他日期。'}}<button @click="collapsed=false">选择日期</button><button @click="latest">回到最新</button></section>
  </div>
 </main>
</template>
<style scoped>
.archive{padding:clamp(16px,3vw,46px);font-size:14px;line-height:1.7;overflow-wrap:anywhere}
.bar,.layout{display:flex;gap:18px}.sync,.sync label{display:flex;align-items:center;gap:6px;cursor:pointer}
.sync{margin-left:auto;gap:14px}.sync button{background:#233d50;color:#c7e9f2}
.sync input{accent-color:#74dab6}
.bar{flex-wrap:wrap;justify-content:space-between;align-items:center;margin-bottom:26px;color:#98afbf;font-size:12px}
.layout{display:grid;grid-template-columns:230px minmax(0,1fr);align-items:start}.single{grid-template-columns:1fr}
section,details{padding:21px;background:#121e2c;border-radius:15px;margin-bottom:16px;min-width:0}
.lead{background:linear-gradient(120deg,#193635,#132233)}
small{font-size:12px;color:#9caec1;font-weight:400}h2{margin:0 0 14px;font-size:18px}
button{border:0;border-radius:9px;padding:10px 16px;background:#a7e6bd;color:#132523;font-weight:600}
button:disabled{opacity:.6}.list{max-height:66vh;overflow:auto}.list button{background:transparent;text-align:left;width:100%;color:#aabbcf;font-size:12px;padding:12px}
.list button:hover,.list .chosen{background:#203e3e;color:#bcf3d6}
article{min-width:0;container-type:inline-size}
strong{font-size:17px;font-variant-numeric:tabular-nums}b,[role=status]{color:#a7e6bd}.err{color:#ffa998}
textarea,pre{display:block;width:100%;padding:14px;background:#0b131f;color:#cedce9;border:1px solid #2f4356;border-radius:9px;margin:16px 0}
textarea{height:150px}pre{white-space:pre-wrap;max-height:450px;overflow:auto}summary{cursor:pointer}input{max-width:100%}.mobile{display:none}
@media(max-width:1000px){.layout{grid-template-columns:1fr}.list{max-height:145px}}
@media(max-width:760px){.sync{order:3;flex-basis:100%;justify-content:space-between}.mobile{display:block}.bar span{display:none}}
.controls{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:10px 0}
.daynav{position:sticky;top:12px}.daynav input{display:block;margin:15px 0;background:#203044;color:#dce6f5;border:0;padding:8px;border-radius:8px}
.timeline svg{width:100%;height:150px}.timeline circle{cursor:pointer}.timeline circle:focus{stroke:white;stroke-width:3}
.overlay{position:fixed;inset:0;background:#0008;z-index:100;display:flex;justify-content:flex-end}.drawer{width:min(460px,100%);height:100vh;overflow:auto;border-radius:0}.drawer .list{max-height:none}
@media(max-width:1000px){.daynav{position:static}.timeline svg{height:110px}}
</style>

