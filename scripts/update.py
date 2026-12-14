import json, re, urllib.request, urllib.parse, datetime, pathlib, html, time, http.cookiejar, threading
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
ROOT=pathlib.Path(__file__).resolve().parents[1]
UA={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36'}
def get(url,timeout=60):
    with urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=timeout) as r: return r.read()
class Table(HTMLParser):
    def __init__(self): super().__init__(); self.rows=[]; self.row=None; self.cell=None
    def handle_starttag(self,t,a):
        if t=='tr': self.row=[]
        if t=='td': self.cell=[]
    def handle_data(self,d):
        if self.cell is not None: self.cell.append(d)
    def handle_endtag(self,t):
        if t=='td' and self.cell is not None:
            if self.row is not None: self.row.append(''.join(self.cell).strip())
            self.cell=None
        if t=='tr' and self.row is not None: self.rows.append(self.row); self.row=None
def listing(mode):
    p=Table(); p.feed(get('https://isin.twse.com.tw/isin/C_public.jsp?strMode='+str(mode)).decode('cp950',errors='replace'))
    out=[]; active=False
    for row in p.rows:
        if len(row)==1: active=bool(re.match(r'ETF(?:\s|$)|指數股票型',row[0])); continue
        if not active or len(row)<3: continue
        a=row[0].split(maxsplit=1)
        if len(a)==2 and re.fullmatch(r'00\w+',a[0]):
            out.append(dict(code=a[0],name=a[1],date=row[2].replace('/','-'),market='上市' if mode==2 else '上櫃',source='TWSE ISIN'))
    if not out: raise RuntimeError('Empty listing '+str(mode))
    return out
def num(x):
    try: return float(str(x).replace(',',''))
    except (ValueError,TypeError): return None
def quotes(url,codekeys,pricekeys):
    rows=json.loads(get(url)); out={}
    for r in rows:
        c=next((r[k] for k in codekeys if k in r),None)
        p=next((num(r[k]) for k in pricekeys if k in r),None)
        if c and p is not None: out[str(c).strip()]=p
    return out

# --- enrichment: TWSE e添富/商品資訊 (listed), TPEx ETF訊息中心 (OTC), TWSE OpenAPI ---
_local=threading.local()
def _opener(prime_url):
    if not hasattr(_local,'op'):
        cj=http.cookiejar.CookieJar(); _local.op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        try: _local.op.open(urllib.request.Request(prime_url,headers=UA),timeout=30).read()
        except Exception: pass
    return _local.op
def _lines(s):
    s=re.sub(r'<script.*?</script>','',s,flags=re.S); s=re.sub(r'<style.*?</style>','',s,flags=re.S)
    return [x.strip() for x in html.unescape(re.sub(r'<[^>]+>','\n',s)).splitlines() if x.strip()]
def _after(t,label):
    return t[t.index(label)+1] if label in t and t.index(label)+1<len(t) else None
def _clean(s):
    s=re.sub(r'<li>','；',s or ''); s=re.sub(r'<[^>]+>','',s); return html.unescape(s).strip(' ；')
def listed_detail(code):
    out={}
    for attempt in range(3):
        try:
            t=_lines(get(f'https://www.twse.com.tw/zh/ETFortune/etfInfo/{code}',30).decode('utf-8','replace'))
            if _after(t,'證券代號')==code:
                for label,key in [('發行公司','issuer'),('基金經理人','manager'),('標的指數','index'),('證券類別','type')]:
                    v=_after(t,label)
                    if v and v not in ('無','不適用','-'): out[key]=v
                v=_after(t,'資產規模(億元)')
                if v and num(v) is not None: out['aum']=f"{num(v):,.1f} 億元"
                divs=[]
                if '收益分配' in t:
                    seg=t[t.index('收益分配'):t.index('收益分配')+40]
                    for j in range(len(seg)-1):
                        if re.fullmatch(r'\d{4}/\d{2}/\d{2}',seg[j]) and num(seg[j+1]) is not None:
                            divs.append({'發放日':seg[j].replace('/','-'),'配息(元)':num(seg[j+1])})
                if divs: out['dividends']=divs
            break
        except Exception: time.sleep(2+attempt*3)
    # product content: expense + distribution; NAV chart
    h={**UA,'Referer':f'https://www.twse.com.tw/zh/products/securities/etf/products/content.html?{code}'}
    for attempt in range(3):
        try:
            op=_opener('https://www.twse.com.tw/zh/products/securities/etf/products/content.html?0050')
            d=json.loads(op.open(urllib.request.Request(f'https://www.twse.com.tw/rwd/zh/ETF/productContent?id={code}&response=json',headers=h),timeout=30).read())
            if d.get('stat')=='ok':
                tb=d['tables'][0]; row=dict(zip(tb['fields'],tb['data'][0]))
                mgmt,cust=_clean(row.get('管理費')),_clean(row.get('保管費'))
                if mgmt or cust: out['expense']=f"管理費 {mgmt}；保管費 {cust}" if mgmt and cust else (mgmt or cust)
                if _clean(row.get('收益分配')): out['distribution']=_clean(row['收益分配'])
                if row.get('基金經理公司'): out.setdefault('issuer',row['基金經理公司'])
            break
        except Exception:
            if hasattr(_local,'op'): del _local.op
            time.sleep(3+attempt*3)
    today=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date()
    h={**UA,'Referer':f'https://www.twse.com.tw/zh/ETFortune/etfInfo/{code}'}
    for attempt in range(3):
        try:
            op=_opener('https://www.twse.com.tw/zh/ETFortune/etfInfo/0050')
            body=urllib.parse.urlencode({'id':code,'startDate':(today-datetime.timedelta(days=30)).strftime('%Y/%m/%d'),'endDate':today.strftime('%Y/%m/%d'),'type':'fundPric'}).encode()
            d=json.loads(op.open(urllib.request.Request('https://www.twse.com.tw/zh/ETFortune/ajaxEtfInfoChart',data=body,headers=h),timeout=30).read())
            if d.get('netPrice'):
                out['nav']=d['netPrice'][-1]['count']
                out['navHistory']=[{'日期':x['date'],'淨值':x['count']} for x in d['netPrice'][-30:]]
                if d.get('atmps'): out['premium']=f"{d['atmps'][-1]['count']:+.2f}%"
            break
        except Exception:
            if hasattr(_local,'op'): del _local.op
            time.sleep(3+attempt*3)
    return code,out
def otc_detail(code):
    for attempt in range(3):
        try:
            d=json.loads(get(f'https://info.tpex.org.tw/api/etfProduct?lang=zh-tw&query={code}',30))
            if d.get('stockNo')!=code: return code,{}
            out={}
            if d.get('issuer'): out['issuer']=d['issuer']
            if d.get('manager'): out['manager']=d['manager']
            if d.get('underlyingIndex'): out['index']=d['underlyingIndex']
            if d.get('etfCate'): out['type']=d['etfCate']
            if d.get('totalAv'): out['aum']=f"{d['totalAv']} 億元"
            if d.get('dividend'):
                out['dividends']=[{'發放日':x['date'].replace('/','-'),'配息(元)':float(x['count'])} for x in d['dividend'] if x.get('count')]
            if d.get('netPrice'):
                out['navHistory']=[{'日期':x['date'],'淨值':x['count']} for x in d['netPrice'][-30:]]
                out['nav']=d['netPrice'][-1]['count']
            if d.get('atmps'): out['premium']=f"{d['atmps'][-1]['count']:+.2f}%"
            return code,out
        except Exception: time.sleep(2+attempt*2)
    return code,{}
def freq_from_text(s):
    if not s: return None
    if re.search(r'不配息|無收益分配|不進行收益分配',s): return '不配息'
    if '每月' in s or '月配' in s: return '月配'
    if '季' in s: return '季配'
    if '半年' in s or ('6月' in s and '12月' in s): return '半年配'
    if '每年' in s or '年配' in s: return '年配'
    return None
def freq_from_divs(divs):
    if not divs or len(divs)<2: return None
    dates=sorted(datetime.date.fromisoformat(d['發放日']) for d in divs)
    gaps=sorted((dates[i+1]-dates[i]).days for i in range(len(dates)-1)); g=gaps[len(gaps)//2]
    return '月配' if g<=45 else '雙月配' if g<=75 else '季配' if g<=120 else '半年配' if g<=220 else '年配'

path=ROOT/'data.json'
old={x['code']:x for x in json.loads(path.read_text())} if path.exists() else {}
funds=listing(2)+listing(4)
prices={}
for url,ck,pk in [('https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL',['Code'],['ClosingPrice']),('https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes',['SecuritiesCompanyCode','Code'],['Close','ClosingPrice'])]:
    try: prices.update(quotes(url,ck,pk))
    except Exception as e: print('Quote source unavailable:',e)
today=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date()
details={}
try:
    with ThreadPoolExecutor(max_workers=4) as ex:
        for code,out in ex.map(listed_detail,[f['code'] for f in funds if f['market']=='上市']):
            if out: details[code]=out
    with ThreadPoolExecutor(max_workers=6) as ex:
        for code,out in ex.map(otc_detail,[f['code'] for f in funds if f['market']=='上櫃']):
            if out: details[code]=out
except Exception as e: print('Detail enrichment unavailable:',e)
try:
    t187={x['基金代號']:x for x in json.loads(get('https://openapi.twse.com.tw/v1/opendata/t187ap47_L'))}
except Exception: t187={}
result=[]
for f in funds:
    e={**old.get(f['code'],{}),**f}
    e.update(details.get(f['code'],{}))
    t=t187.get(f['code'])
    if t:
        if t.get('基金經理人'): e.setdefault('manager',t['基金經理人'])
        idx=t.get('標的指數/追蹤指數名稱')
        if idx and idx not in ('不適用','無'): e.setdefault('index',idx)
        if t.get('基金類型'): e.setdefault('type',t['基金類型'])
    if f['code'] in prices: e.update(price=prices[f['code']],priceFetchedAt=today.isoformat())
    fr=freq_from_text(e.get('distribution')) or freq_from_divs(e.get('dividends'))
    if fr: e['frequency']=fr
    divs=e.get('dividends') or []
    past=[d for d in divs if datetime.date.fromisoformat(d['發放日'])<=today]
    if past and e.get('price'):
        oldest=min(datetime.date.fromisoformat(d['發放日']) for d in divs)
        covers=oldest<=today-datetime.timedelta(days=330) or e.get('frequency') in ('年配','半年配','季配')
        last12=sum(d['配息(元)'] for d in past if datetime.date.fromisoformat(d['發放日'])>today-datetime.timedelta(days=365))
        if covers and last12>0: e['yield12']=f"{last12/e['price']*100:.2f}%"
        if e.get('frequency')!='月配':
            yd=sum(d['配息(元)'] for d in past if d['發放日'].startswith(str(today.year)))
            if yd>0: e['yearDividend']=round(yd,4)
    if e.get('frequency')=='不配息': e.pop('yield12',None)
    e={k:v for k,v in e.items() if v not in (None,'')}
    e['source']='TWSE e添富/商品資訊、TPEx ETF訊息中心、TWSE OpenAPI'
    e['asOf']=today.isoformat()
    result.append(e)
path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('ETF count:',len(result),'quotes:',sum('price' in e for e in result),
      'issuer:',sum('issuer' in e for e in result),'nav:',sum('nav' in e for e in result),
      'expense:',sum('expense' in e for e in result),'dividends:',sum('dividends' in e for e in result))
