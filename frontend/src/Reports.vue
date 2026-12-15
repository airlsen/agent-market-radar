<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import IndicatorNote from './IndicatorNote.vue'
defineEmits(['market'])
type Entry = {schema_version:string; report_id:string; as_of:string; bias:string; price_usd:number }
type Report = {schema_version:string; indicators?:Record<string,any>; report_id:string; as_of:string; kind:string; observations:Record<string,any>; analysis:Record<string,any>}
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
type Row = {label:string; value:unknown}
type Card = {id:string; title:string; unit:string; rows:Row[]; signed?:boolean; note?:string}
const list = (v:unknown):Record<string,any>[] =>
  Array.isArray(v) ? v.filter(item=>item && typeof item==='object') : []
const walls = computed(()=>list(spot.value?.walls_usd))
const wallet = computed(()=>report.value?.observations.wallet_activity)
const events = computed(()=>list(wallet.value?.events))
const notes = computed(()=>report.value?.schema_version==='2.0'?report.value.indicators??{}:{})
const cards = computed<Card[]>(()=>{
  const s=spot.value, d=perp.value
  const series=(windows:string[], get:(w:string)=>unknown):Row[] =>
    windows.map(label=>({label,value:get(label)})).filter(row=>typeof row.value==='number')
  const windows=['5m','15m','30m','1h','4h','24h']
  const exchanges = Object.entries<Record<string,any>>(d?.exchanges??{})
  const result:Card[]=[
    {id:'spot_price',title:'现货参考价',unit:'USD',rows:[{label:'快照',value:s?.price_usd}]},
    {id:'price_change',title:'价格涨跌幅',unit:'%',signed:true,rows:series(windows,w=>d?.price_change_pct?.[w])},
    {id:'oi',title:'合约持仓量 OI',unit:'USD',rows:[{label:'总额',value:d?.oi_usd}]},
    {id:'oi_change',title:'持仓变化',unit:'%',signed:true,rows:series(windows,w=>d?.oi_changes?.[w]?.[1]??(w==='1h'?d?.oi_change_1h_pct:null))},
    {id:'funding',title:'资金费率',unit:'%',signed:true,rows:[{label:d?.funding_interval_hours?d.funding_interval_hours+'h':'单期',value:d?.funding_rate_pct}]},
    {id:'basis',title:'永续合约基差',unit:'%',signed:true,rows:exchanges.map(([label,v])=>({label,value:v?.perp_basis_pct})).filter(r=>typeof r.value==='number')},
    ...['spot','futures'].map((k,i)=>({id:'flow_'+k,title:i?'合约净主动成交':'现货净主动成交',unit:'USD',signed:true,
      rows:series(windows,w=>d?.['net_taker_'+w+'_usd']?.[k])})),
    ...['bid','ask'].map((k,i)=>({id:'depth_'+k,title:i?'现货卖盘深度':'现货买盘深度',unit:'USD',
      rows:[{label:i?'上方 1%':'下方 1%',value:s?.depth_1pct_usd?.[k]}]})),
    {id:'imbalance',title:'盘口失衡',unit:'%',signed:true,rows:[{label:'当前',value:s?.imbalance_pct},{label:'5 分钟前',value:s?.imbalance_5m_ago_pct}]},
    ...['long','short'].map((k,i)=>({id:'liquidations_'+k,title:i?'空头实际爆仓':'多头实际爆仓',unit:'USD',
      rows:series(windows,w=>d?.['reported_liquidations_'+w+'_usd']?.[k])})),
    ...Object.entries({accounts:'账户多空比',top_accounts:'大户账户多空比',top_positions:'大户持仓多空比',taker_ratio_24h:'主动买卖比'}).map(([k,title])=>({
      id:k,title,unit:k==='taker_ratio_24h'?'24h':'比值',rows:exchanges.map(([label,v])=>({label,value:v?.[k]}))
    }))
  ]
  const extras:Card[]=[]
  for(const [id,item] of Object.entries(notes.value)){
    if(result.some(card=>card.id===id)||['spot_walls','wallet_events','heatmap'].includes(id))continue
    const rows=Object.entries<string>(item.data_refs).map(([label,path])=>({
      label,value:path.split('.').reduce((v,key)=>v?.[key],report.value?.observations as any)
    }))
    extras.push({id,title:item.title,unit:item.unit||'',rows})
  }
  return [...result.map(card=>({...card,rows:card.rows.filter(r=>typeof r.value==='number')})),...extras]
})
const signed=(v:unknown)=>typeof v==='number' && v>0?'+'+fmt(v):fmt(v)
const age=(v:unknown)=>typeof v==='number'?fmt(v)+' 分钟':'—'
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
      {{time(row.as_of)}} · v{{row.schema_version}}<br><strong>${{fmt(row.price_usd)}}</strong> · {{labels[row.bias]||row.bias}}
     </button>
    </div>
   </section>
   <article v-if="report">
    <section class="lead">
     <small>{{importing?'预览 · 尚未保存':'已归档'}}　/　{{report.kind==='historical_review'?'历史复盘':'市场研判'}}　{{time(report.as_of)}} · JSON {{report.schema_version}}</small>
     <h2>{{labels[report.analysis.bias]||report.analysis.bias}}　<small>置信度 {{labels[report.analysis.confidence]||report.analysis.confidence}}</small></h2>
     <p>{{report.analysis.summary}}</p>
     <div v-if="report.analysis.watch_zones_usd?.length">观察区间　{{report.analysis.watch_zones_usd.map((z:number[])=>z.map(fmt).join(' – ')).join('　/　')}}</div>
     <p v-if="report.analysis.invalidation">失效条件　{{report.analysis.invalidation}}</p>
     <small v-for="line in report.analysis.limitations" :key="line">{{line}}　</small>
    </section>
    <div class="cards">
     <section v-for="card in cards" :key="card.id" :data-indicator="card.id" class="indicator">
      <h3>{{card.title}} <small>{{card.unit}}</small></h3>
      <div v-for="row in card.rows" :key="row.label" class="reading">
       <span>{{row.label}}</span>
       <strong v-if="typeof row.value==='number'" :class="card.signed ? (Number(row.value)>0?'up':Number(row.value)<0?'down':'') : ''">
        {{card.signed?signed(row.value):fmt(row.value)}}
       </strong>
       <span v-else>{{row.value}}</span>
      </div>
      <small v-if="!card.rows.length && notes[card.id]?.status!=='missing'">本次未采集</small>
      <IndicatorNote :item="notes[card.id]"/>
     </section>
    </div>
    <section class="indicator">
     <h3>现货大额挂单 <small>USD · 快照</small></h3>
     <div v-if="walls.length" class="table-wrap">
      <table>
       <thead><tr><th>方向</th><th>价位</th><th>金额</th><th>距现价</th><th>已挂时间</th></tr></thead>
       <tbody><tr v-for="(wall,i) in walls" :key="i">
        <td :class="{up:wall.side==='bid',down:wall.side==='ask'}">{{wall.side==='bid'?'买墙':wall.side==='ask'?'卖墙':'—'}}</td>
        <td>{{fmt(wall.price)}}</td><td>{{fmt(wall.value)}}</td>
        <td>{{typeof wall.distance_pct==='number'?signed(wall.distance_pct)+'%':'—'}}</td>
        <td>{{age(wall.display_age_min)}}</td>
       </tr></tbody>
      </table>
     </div>
     <small v-else>本次未提供挂单明细</small>
     <p v-if="!notes.spot_walls && report.analysis.orderbook_analysis?.summary">{{report.analysis.orderbook_analysis.summary}}</p>
     <IndicatorNote :item="notes.spot_walls"/>
    </section>
    <section class="indicator">
     <h3>巨鲸地址事件 <small>历史记录</small></h3>
     <div v-for="(event,i) in events" :key="i" class="event">
      <small>{{event.venue}} · {{event.market}} · {{event.event_at?time(event.event_at):'时间未提供'}}</small>
      <code>{{event.address||'地址未公开'}}</code>
      <div>{{event.side==='long'?'多头':event.side==='short'?'空头':event.side}}
       {{event.event==='liquidation'?'清算':event.event}}
       <span v-if="event.reported_notional_usd_approx!=null"> · 约 {{fmt(event.reported_notional_usd_approx)}} USD</span>
       <span v-if="event.reported_price_usd_approx!=null"> · 价格约 {{fmt(event.reported_price_usd_approx)}} USD</span>
      </div>
     </div>
     <small v-if="!events.length">本次未提供地址事件</small>
     <small v-else>{{wallet?.coverage||'公开地址事件与现货挂单分别记录。'}}</small>
     <IndicatorNote :item="notes.wallet_events"/>
    </section>
    <section class="indicator">
     <h2>清算热力图 <small>{{map?.window}} · 模型强度 M，非美元金额</small></h2>
     <small v-if="!map?.snapshots?.length">本次未提供清算档位</small>
     <div v-for="snap in map?.snapshots" :key="snap.at">
      <small>{{time(snap.at)}}</small>
      <p v-for="side in ['upper','lower']" :key="side">{{side==='upper'?'上方空单':'下方多单'}}　
       <span v-for="pair in snap[side]" :key="pair[0]">{{fmt(pair[0])}} <b>{{fmt(pair[1])}}M</b>　</span>
      </p>
     </div>
     <IndicatorNote :item="notes.heatmap"/>
    </section>
    <details><summary>数据来源与完整 JSON · {{report.report_id}}</summary><pre>{{JSON.stringify(report,null,2)}}</pre></details>
   </article>
   <section v-else-if="!importing">{{busy?'读取中…':'还没有报告，点击「导入分析」选择文件或粘贴 JSON。'}}</section>
  </div>
 </main>
</template>
<style scoped>
.archive{padding:clamp(16px,3vw,46px);font-size:14px;line-height:1.7;overflow-wrap:anywhere}
.bar,.layout{display:flex;gap:18px}.bar{justify-content:space-between;align-items:center;margin-bottom:26px;color:#98afbf;font-size:12px}
.layout{display:grid;grid-template-columns:230px minmax(0,1fr);align-items:start}.single{grid-template-columns:1fr}
section,details{padding:21px;background:#121e2c;border-radius:15px;margin-bottom:16px;min-width:0}
.lead{background:linear-gradient(120deg,#193635,#132233)}
small{font-size:12px;color:#9caec1;font-weight:400}h2{margin:0 0 14px;font-size:18px}
button{border:0;border-radius:9px;padding:10px 16px;background:#a7e6bd;color:#132523;font-weight:600}
button:disabled{opacity:.6}.list{max-height:66vh;overflow:auto}.list button{background:transparent;text-align:left;width:100%;color:#aabbcf;font-size:12px;padding:12px}
.list button:hover,.list .chosen{background:#203e3e;color:#bcf3d6}
article{min-width:0;container-type:inline-size}
.cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-bottom:16px}
.cards section{margin:0}
.indicator{font-variant-numeric:tabular-nums}
h3,.reading{display:flex;justify-content:space-between;gap:8px;align-items:baseline}
h3{font-size:15px;margin:0 0 12px}
.reading{color:#a5b8c9;font-size:13px;padding:3px 0}
.reading strong{color:#eaf0f5;font-size:15px}
.reading:only-of-type strong{font-size:clamp(16px,3cqw,22px)}
.reading strong.up,.up{color:#70dfb1}
.reading strong.down,.down{color:#ffa39d}
.table-wrap{overflow-x:auto}
table{width:100%;white-space:nowrap;border-collapse:collapse}
th,td{text-align:right;padding:6px 10px}
th{font-size:12px;color:#a5b8c9;font-weight:400}
th:first-child,td:first-child{text-align:left;padding-left:0}
.event{margin-bottom:12px}
code{display:block;color:#a7e6bd;margin:4px 0;user-select:all}
@container(max-width:580px){.cards{grid-template-columns:1fr}.indicator{padding:16px}}

strong{font-size:17px;font-variant-numeric:tabular-nums}b,[role=status]{color:#a7e6bd}.err{color:#ffa998}
textarea,pre{display:block;width:100%;padding:14px;background:#0b131f;color:#cedce9;border:1px solid #2f4356;border-radius:9px;margin:16px 0}
textarea{height:150px}pre{white-space:pre-wrap;max-height:450px;overflow:auto}summary{cursor:pointer}input{max-width:100%}.mobile{display:none}
@media(max-width:1000px){.layout{grid-template-columns:1fr}.list{max-height:145px}}
@media(max-width:760px){.mobile{display:block}.bar span{display:none}}
</style>
