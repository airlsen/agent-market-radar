export type Data = Record<string,any>
export type Report = {schema_version:string;report_id:string;as_of:string;kind:string;observations:Data;analysis:Data;indicators?:Data;group_analysis?:Data;forecasts?:Data[]}
export const labels:Record<string,string>={bullish:'偏多',bearish:'偏空',neutral:'中性',sideways:'震荡',mixed:'分歧',low:'低',medium:'中',high:'高',unknown:'未判断'}
export const windows=['5m','15m','30m','1h','4h','24h']
export const num=(v:unknown)=>typeof v==='number'?v.toLocaleString('en-US',{maximumFractionDigits:6}):'—'
export const signed=(v:unknown)=>typeof v==='number'&&v>0?'+'+num(v):num(v)
export const tone=(v:unknown)=>typeof v!=='number'?'':v>0?'up':v<0?'down':''
export function money(n:unknown){
 if(typeof n!=='number')return '—'
 const a=Math.abs(n)
 return a>=1e8?num(Number((n/1e8).toFixed(3)))+'亿':a>=1e4?num(Number((n/1e4).toFixed(2)))+'万':num(n)
}
export const time=(s:string)=>new Date(s).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false})
export const list=(v:unknown):Data[]=>Array.isArray(v)?v.filter(i=>i&&typeof i==='object'):[]
export const oiChange=(d:Data,w:string)=>d.oi_changes?.[w]?.[1]??(w==='1h'?d.oi_change_1h_pct:null)
export const definitions = {
 market_price:['市场价格','spot_price','price_change','support','resistance'],
 capital_flow:['主动成交与 CVD','flow_spot','flow_futures','spot_trades','spot_cvd','futures_cvd'],
 open_interest:['持仓量与价格联动','oi','oi_change','oi_btc'],
 orderbook:['订单簿与大额挂单','depth_bid','depth_ask','imbalance','spot_walls','futures_walls'],
 price_absorption:['关键价位成交与吸收','price_absorption'],
 liquidation:['清算热力图','heatmap'],
 actual_liquidations:['实际爆仓与去杠杆','liquidations_long','liquidations_short'],
 funding_basis:['资金费率与基差','funding','basis','funding_percentile'],
 long_short:['多空力量','accounts','top_accounts','top_positions','taker_ratio_24h'],
 whales:['巨鲸追踪','wallet_events','wallet_positions']
}
export type Group = keyof typeof definitions
export function referenced(r:Report,id:string){
 const refs:Record<string,string>=r.indicators?.[id]?.data_refs||{}
 return Object.entries(refs).map(([label,path])=>({label,value:path.split('.').reduce((v,key)=>v?.[key],r.observations as any)}))
}
