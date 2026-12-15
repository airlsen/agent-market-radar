<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
defineEmits(['market'])
type Entry = { report_id:string; as_of:string; bias:string; price_usd:number }
type Report = {report_id:string; as_of:string; kind:string; observations:Record<string,any>; analysis:Record<string,any>}
const history = ref<Entry[]>([])
const current = ref<Report>()
const preview = ref<Report>()
const importing = ref(false)
const draft = ref('')
const busy = ref(false)
const error = ref('')
const notice = ref('')
const report = computed(()=>importing.value ? preview.value : current.value)
const spot = computed(()=>report.value?.observations.spot)
const perp = computed(()=>report.value?.observations.derivatives)
const map = computed(()=>report.value?.observations.heatmap)
const fmt = (n:unknown)=>typeof n==='number'?n.toLocaleString('en-US',{maximumFractionDigits:6}):'—'
const time = (s:string)=>new Date(s).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false})
const labels:Record<string,string>={bullish:'偏多',bearish:'偏空',neutral:'中性',sideways:'震荡',low:'低',medium:'中',high:'高'}
const metrics = computed(()=>[
  ['参考价格',spot.value?.price_usd],['持仓量 OI',perp.value?.oi_usd],
  ['现货净主动成交 · 15m',perp.value?.net_taker_15m_usd?.spot],
  ['合约净主动成交 · 15m',perp.value?.net_taker_15m_usd?.futures],
  ['多头实际爆仓 · 1h',perp.value?.reported_liquidations_1h_usd?.long],
  ['空头实际爆仓 · 1h',perp.value?.reported_liquidations_1h_usd?.short],
  ['买盘深度 · 下方 1%',spot.value?.depth_1pct_usd?.bid],
  ['卖盘深度 · 上方 1%',spot.value?.depth_1pct_usd?.ask]
])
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
onMounted(()=>run(async()=>{
  history.value=await api()
  if(history.value.length)current.value=await api('/'+encodeURIComponent(history.value[0].report_id))
}))
</script>

<template>
 <main class="main archive">
  <div class="bar"><button class="mobile" @click="$emit('market')">市场总览</button>
    <span>ATLAS　/　BTC　 ·　北京时间</span>
    <button :disabled="busy" @click="toggle">{{ importing?'取消导入':'＋ 导入分析' }}</button>
  </div>
  <p v-if="error" role="alert" class="err">{{error}}</p>
  <p v-if="notice" role="status">{{notice}}</p>
  <section v-if="importing">
    <h2>导入分析 JSON</h2>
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
      {{time(row.as_of)}}<br><strong>${{fmt(row.price_usd)}}</strong> · {{labels[row.bias]||row.bias}}
     </button>
    </div>
   </section>
   <article v-if="report">
    <section class="lead">
     <small>{{importing?'预览 · 尚未保存':'已归档'}}　/　{{report.kind==='historical_review'?'历史复盘':'市场研判'}}　{{time(report.as_of)}}</small>
     <h2>{{labels[report.analysis.bias]||report.analysis.bias}}　<small>置信度 {{labels[report.analysis.confidence]||report.analysis.confidence}}</small></h2>
     <p>{{report.analysis.summary}}</p>
     <div v-if="report.analysis.watch_zones_usd?.length">观察区间　{{report.analysis.watch_zones_usd.map((z:number[])=>z.map(fmt).join(' – ')).join('　/　')}}</div>
     <p v-if="report.analysis.invalidation">失效条件　{{report.analysis.invalidation}}</p>
     <small v-for="line in report.analysis.limitations" :key="line">{{line}}　</small>
    </section>
    <section>
     <h2>核心数据 <small>USD · 缺失项显示 —</small></h2>
     <div class="grid"><div v-for="[name,value] in metrics" :key="name">
      <small>{{name}}</small><br><strong>{{fmt(value)}}</strong>
     </div></div>
     <p>持仓变化 1h　{{fmt(perp?.oi_change_1h_pct)}}%　　资金费率　{{fmt(perp?.funding_rate_pct)}}%</p>
    </section>
    <section v-if="map?.snapshots?.length">
     <h2>清算热力图 <small>{{map.window}} · 模型强度 M，非美元金额</small></h2>
     <div v-for="snap in map.snapshots" :key="snap.at">
      <small>{{time(snap.at)}}</small>
      <p v-for="side in ['upper','lower']" :key="side">{{side==='upper'?'上方空单':'下方多单'}}　
       <span v-for="pair in snap[side]" :key="pair[0]">{{fmt(pair[0])}} <b>{{fmt(pair[1])}}M</b>　</span>
      </p>
     </div>
    </section>
    <details><summary>数据来源与完整 JSON · {{report.report_id}}</summary><pre>{{JSON.stringify(report,null,2)}}</pre></details>
   </article>
   <section v-else-if="!importing">{{busy?'读取中…':'还没有报告，点击「导入分析」选择文件或粘贴 JSON。'}}</section>
  </div>
 </main>
</template>
<style scoped>
.archive{padding:clamp(16px,3vw,46px);font-size:14px;line-height:1.7;overflow-wrap:anywhere}
.bar,.layout,.grid{display:flex;gap:18px}.bar{justify-content:space-between;align-items:center;margin-bottom:26px;color:#98afbf;font-size:12px}
.layout{display:grid;grid-template-columns:230px minmax(0,1fr);align-items:start}.single{grid-template-columns:1fr}
section,details{padding:21px;background:#121e2c;border-radius:15px;margin-bottom:16px;min-width:0}
.lead{background:linear-gradient(120deg,#193635,#132233)}
small{font-size:12px;color:#9caec1;font-weight:400}h2{margin:0 0 14px;font-size:18px}
button{border:0;border-radius:9px;padding:10px 16px;background:#a7e6bd;color:#132523;font-weight:600}
button:disabled{opacity:.6}.list{max-height:66vh;overflow:auto}.list button{background:transparent;text-align:left;width:100%;color:#aabbcf;font-size:12px;padding:12px}
.list button:hover,.list .chosen{background:#203e3e;color:#bcf3d6}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr))}
strong{font-size:17px;font-variant-numeric:tabular-nums}b,[role=status]{color:#a7e6bd}.err{color:#ffa998}
textarea,pre{display:block;width:100%;padding:14px;background:#0b131f;color:#cedce9;border:1px solid #2f4356;border-radius:9px;margin:16px 0}
textarea{height:150px}pre{white-space:pre-wrap;max-height:450px;overflow:auto}summary{cursor:pointer}input{max-width:100%}.mobile{display:none}
@media(max-width:1000px){.layout{grid-template-columns:1fr}.list{max-height:145px}}
@media(max-width:760px){.mobile{display:block}.bar span{display:none}}
</style>
