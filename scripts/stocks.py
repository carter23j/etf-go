import json, urllib.request, pathlib, datetime, time, sys
def get(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as r: return json.load(r)
        except Exception:
            if attempt==2: raise
            time.sleep(2**attempt)
def pick(r,*keys):
    norm=lambda s: ''.join(str(s).split()).lower()
    d={norm(k):v for k,v in r.items()}
    return next((d[norm(k)] for k in keys if norm(k) in d and d[norm(k)] not in ('',None)),None)
def number(v):
    try: return float(str(v).replace(',',''))
    except: return None
rows=[]
oldpath=pathlib.Path('stocks.json')
old=json.loads(oldpath.read_text()) if oldpath.exists() else {}
status={}
now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()
for market,company,quote in [
('上市','https://openapi.twse.com.tw/v1/opendata/t187ap03_L','https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL'),
('上櫃','https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O','https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes')]:
    try:
        companies=get(company); quotes=get(quote)
        prices={str(pick(r,'Code','SecuritiesCompanyCode','證券代號','SecuritiesCode','股票代號','公司代號')).strip():number(pick(r,'ClosingPrice','Close','收盤價','Closing','收盤')) for r in quotes}
        found=[]
        for r in companies:
            code=str(pick(r,'公司代號','SecuritiesCompanyCode','Code')).strip()
            price=prices.get(code)
            shares=number(pick(r,'IssueShares','已發行普通股數或TDR原股發行股數','已發行普通股數','普通股發行股數','已發行普通股數或TDR原股發行股數(股)','已發行普通股數(股)','已發行普通股數或TDR原股發行股數（股）'))
            if not shares:
                shares=next((number(v) for k,v in r.items() if '普通股' in k and '股數' in k and number(v)),None)
            if len(code)==4 and code.isdigit():
                found.append(dict(code=code,name=pick(r,'公司簡稱','公司名稱','CompanyAbbreviation','CompanyName'),market=market,price=price,cap=round(price*shares) if price and shares else None))
        print(market, 'company keys',list(companies[0]),'quote keys',list(quotes[0]),'matched',len(found))
        if len(found)<100: raise RuntimeError(f'Incomplete {market} coverage: {len(found)}')
        if sum(x['price'] is not None for x in found)<100: raise RuntimeError('Insufficient quotes')
        rows.extend(found)
        status[market]={'ok':True,'count':len(found),'fetchedAt':now}
    except Exception as e:
        previous=[x for x in old.get('stocks',[]) if x.get('market')==market]
        rows.extend(previous)
        status[market]={'ok':False,'error':str(e),'retained':len(previous)}
        print(market,repr(e),file=sys.stderr)
rows=sorted(rows,key=lambda x:x['cap'] or 0,reverse=True)
for i,r in enumerate(rows,1): r['rank']=i if r['cap'] is not None else None
if not rows: raise RuntimeError('No usable stock data')
pathlib.Path('stocks.json').write_text(json.dumps(dict(fetchedAt=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat(),stocks=rows,marketStatus=status),ensure_ascii=False),encoding='utf-8')
