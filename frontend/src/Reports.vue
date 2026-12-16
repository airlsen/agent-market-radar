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
  return run(async()=>{current.value=await api('/'+encodeURIComponent(id))})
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
    history.value=await api()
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
    const entries:Entry[]=await api()
    const latest=entries[0]
    const following=!current.value||current.value.report_id===history.value[0]?.report_id
    history.value=entries
    if(!importing.value&&!busy.value&&following&&latest&&current.value?.report_id!==latest.report_id){
      const selected=current.value
      const doc=await api('/'+encodeURIComponent(latest.report_id))
      if(!importing.value&&!busy.value&&current.value===selected)current.value=doc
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
    history.value=await api()
    if(history.value.length)current.value=await api('/'+encodeURIComponent(history.value[0].report_id))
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
  <div class="layout" :class="{single:importing}">
   <section v-if="!importing">
    <h2>分析历史 <small>{{history.length}}</small></h2>
    <div class="list">
     <button v-for="row in history" :key="row.report_id" :disabled="busy" :class="{chosen:row.report_id===current?.report_id}" @click="select(row.report_id)">
      {{time(row.as_of)}} · v{{row.schema_version}}<br><strong>${{fmt(row.price_usd)}}</strong> · {{labels[row.bias]||row.bias}}
     </button>
    </div>
   </section>
   <article v-if="report">
    <ReportGroups :key="report.report_id" :r="report" :preview="importing"/>
    <details><summary>数据来源与完整 JSON · {{report.report_id}}</summary><pre>{{JSON.stringify(report,null,2)}}</pre></details>
   </article>
   <section v-else-if="!importing">{{busy?'读取中…':'还没有报告，点击「导入分析」选择文件或粘贴 JSON。'}}</section>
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
</style>
