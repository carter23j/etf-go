/* Public read-only market snapshots; GitHub is the independent fallback. */
window.marketData=async function(kind){
const base='https://uzstdkuzivikwpjqnuto.supabase.co/rest/v1/market_snapshots',headers={apikey:"sb_publishable_I9QzuplsLBXM30CLv8VhfQ_rJM-Zdel"};
async function get(params){const r=await fetch(base+'?'+params,{headers,cache:'no-store',signal:AbortSignal.timeout(8000)});if(!r.ok)throw Error('database HTTP '+r.status);return r.json()}
const fallback=fetch(kind==='etf'?'./data.json':'./stocks.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('snapshot HTTP '+r.status);return r.json()}).catch(()=>null);
const cloud=(async()=>{const latest=await get('select=observed_on&kind=eq.'+kind+'&order=observed_on.desc&limit=1');if(!latest.length)throw Error('empty database');const date=latest[0].observed_on;const rows=[];for(let offset=0;offset<10000;offset+=500){const page=await get('select=payload&kind=eq.'+kind+'&observed_on=eq.'+date+'&order=market.asc,code.asc&limit=500&offset='+offset);rows.push(...page.map(x=>x.payload));if(page.length<500)break}if(rows.length<(kind==='etf'?300:1800))throw Error('incomplete database');if(kind==='stock')rows.sort((a,b)=>(a.rank??Infinity)-(b.rank??Infinity));return {date,rows}})().catch(()=>null);
const g=await fallback;const c=await Promise.race([cloud,new Promise(resolve=>setTimeout(()=>resolve(null),1500))]);const gr=kind==='etf'?g:g?.stocks;const gd=kind==='etf'?(gr||[]).reduce((m,x)=>x.asOf>m?x.asOf:m,''):g?.fetchedAt||'';
if(c&&kind==='etf'&&Array.isArray(gr)&&gr.length){const m=new Map(gr.map(x=>[x.code,x]));for(const r of c.rows){const b=m.get(r.code);if(b&&c.date>gd){if(r.price!=null)b.price=r.price;b.asOf=c.date}else if(!b)m.set(r.code,r)}return{data:[...m.values()],source:'GitHub+Supabase'}}
if(c&&(!Array.isArray(gr)||(c.date>=gd&&c.rows.length>=gr.length))){return kind==='etf'?{data:c.rows,source:'Supabase'}:{data:{stocks:c.rows,fetchedAt:c.date},source:'Supabase'}}
if(Array.isArray(gr)&&gr.length)return {data:g,source:'GitHub'};
throw Error('No validated market snapshot');
};
/* Read-only queries for verified official datasets. */
window.marketDataset=async function(dataset,code=''){
const endpoint='https://uzstdkuzivikwpjqnuto.supabase.co/rest/v1/market_dataset_rows';
const headers={apikey:"sb_publishable_I9QzuplsLBXM30CLv8VhfQ_rJM-Zdel"};
if(!['emerging','daily_twse','daily_tpex','revenue_twse','ownership'].includes(dataset))throw Error('Unsupported dataset');
if(code&&!/^[0-9A-Z]{4,10}$/.test(code))throw Error('Invalid code');
async function get(params){const r=await fetch(endpoint+'?'+new URLSearchParams(params),{headers,cache:'no-store',signal:AbortSignal.timeout(12000)});if(!r.ok)throw Error('HTTP '+r.status);return r.json()}
const filter={dataset:'eq.'+dataset};
if(code)filter.row_key=dataset==='ownership'?'like.'+code+':*':'eq.'+code;
const dates=await get({...filter,select:'observed_on',order:'observed_on.desc',limit:1});
if(!dates.length)return {date:null,rows:[]};
const date=dates[0].observed_on,rows=[];
for(let offset=0;offset<200000;offset+=1000){const a=await get({...filter,observed_on:'eq.'+date,select:'row_key,payload',order:'row_key.asc',limit:1000,offset});rows.push(...a);if(a.length<1000)break}
return {date,rows};
};
