import urllib.request, json, statistics, concurrent.futures, time
H={'User-Agent':'Mozilla/5.0'}
def get(u):
 for i in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30) as r: return json.loads(r.read())
  except Exception as e:
   if i==2: raise
   time.sleep(1+i)
repo='/home/hatch/workspace/etf-go/repo/'
stocks=json.load(open(repo+'stocks.json'))['stocks']
etfs=json.load(open(repo+'data.json'))
val={}
for x in get('https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL'):
 val[x['Code']]={'pe':x['PEratio'],'pb':x['PBratio'],'yield':x['DividendYield'],'date':x['Date']}
for x in get('https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis'):
 val[x['SecuritiesCompanyCode']]={'pe':x['PriceEarningRatio'],'pb':x['PriceBookRatio'],'yield':x['YieldRatio'],'dps':x['DividendPerShare'],'date':x['Date']}
print('valuation',len(val))
# TAIEX 6 months
taiex={}
for ym in ['20260701','20260801','20260901','20261001','20261101','20261201']:
 d=get(f'https://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=json&date={ym}')
 for row in d.get('data',[]): taiex[row[0]]=float(row[4].replace(',',''))
print('taiex days',len(taiex))
def hist(code,market):
 rows=[]
 for ym in ['20261001','20261101','20261201']:
  try:
   if market=='上櫃':
    d=get(f'https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingStock?code={code}&date={ym[:4]}/{ym[4:6]}/01&id=&response=json')
    data=d['tables'][0].get('data',[]) if d.get('tables') else []
    for r in data: rows.append((r[0],float(r[4].replace(',','')),float(r[5].replace(',','')),float(r[6].replace(',',''))))
   else:
    d=get(f'https://www.twse.com.tw/exchangeReport/STOCK_DAY?response=json&date={ym}&stockNo={code}')
    for r in d.get('data',[]): rows.append((r[0],float(r[4].replace(',','')),float(r[5].replace(',','')),float(r[6].replace(',',''))))
  except Exception: pass
 return rows
def tech(rows):
 if len(rows)<25: return None
 closes=[r[3] for r in rows]; highs=[r[1] for r in rows]; lows=[r[2] for r in rows]
 ma20=statistics.mean(closes[-20:]); ma60=statistics.mean(closes[-60:]) if len(closes)>=60 else None
 sup1=min(lows[-20:]); sup2=min(lows[-60:]); res1=max(highs[-20:]); res2=max(highs[-60:])
 # beta vs taiex aligned
 pairs=[(r[3],taiex[r[0]]) for r in rows if r[0] in taiex]
 beta=None
 if len(pairs)>30:
  sr=[pairs[i][0]/pairs[i-1][0]-1 for i in range(1,len(pairs))]
  mr=[pairs[i][1]/pairs[i-1][1]-1 for i in range(1,len(pairs))]
  vm=statistics.pvariance(mr)
  if vm>0: beta=round(statistics.covariance(sr,mr)/vm,2)
 lowbuy=round(min(sup1,ma20)*0.99,2)
 return {'days':len(rows),'ma20':round(ma20,2),'ma60':round(ma60,2) if ma60 else None,'support1':sup1,'support2':sup2,'resistance1':res1,'resistance2':res2,'beta':beta,'lowBuy':lowbuy,'lastClose':closes[-1]}
targets=sorted([s for s in stocks if s.get('cap')],key=lambda x:-x['cap'])[:300]
bond_etfs=[e for e in etfs if e['code'].endswith('B') or '債' in e['name']]
jobs=[(s['code'],s['market']) for s in targets]+[(e['code'],e['market']) for e in bond_etfs]
jobs=list(dict.fromkeys(jobs)); print('tech jobs',len(jobs),'bond etf',len(bond_etfs))
techs={}
with concurrent.futures.ThreadPoolExecutor(8) as ex:
 futs={ex.submit(hist,c,m):c for c,m in jobs}
 for f in concurrent.futures.as_completed(futs):
  t=tech(f.result())
  if t: techs[futs[f]]=t
print('tech ok',len(techs),'beta',sum(1 for t in techs.values() if t['beta'] is not None))
out={'asOf':'2026-12-14','source':'TWSE/TPEx OpenAPI 估值；TWSE/TPEx 日成交歷史（近3月）計算支撐壓力/Beta','valuation':val,'tech':techs,'taiex':taiex}
json.dump(out,open(repo+'analysis.json','w'),ensure_ascii=False,separators=(',',':'))
print('2330',val.get('2330'),techs.get('2330'))
be=[e['code'] for e in bond_etfs if e['code'] in techs][:3];print('bond sample',be,[techs[c] for c in be])
