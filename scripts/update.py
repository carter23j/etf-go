import json, re, urllib.request, datetime, pathlib
from html.parser import HTMLParser
ROOT=pathlib.Path(__file__).resolve().parents[1]
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as r: return r.read()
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
path=ROOT/'data.json'
old={x['code']:x for x in json.loads(path.read_text())} if path.exists() else {}
funds=listing(2)+listing(4)
prices={}
for url,ck,pk in [('https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL',['Code'],['ClosingPrice']),('https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes',['SecuritiesCompanyCode','Code'],['Close','ClosingPrice'])]:
    try: prices.update(quotes(url,ck,pk))
    except Exception as e: print('Quote source unavailable:',e)
today=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat()
result=[]
for f in funds:
    e={**old.get(f['code'],{}),**f}
    if f['code'] in prices: e.update(price=prices[f['code']],priceFetchedAt=today)
    e['asOf']=today
    result.append(e)
path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('ETF count:',len(result),'quotes:',sum('price' in e for e in result))
