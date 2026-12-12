import json, urllib.request, pathlib, datetime
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as r: return json.load(r)
def pick(r,*keys):
    norm=lambda s: ''.join(str(s).split()).lower()
    d={norm(k):v for k,v in r.items()}
    return next((d[norm(k)] for k in keys if norm(k) in d and d[norm(k)] not in ('',None)),None)
def number(v):
    try: return float(str(v).replace(',',''))
    except: return None
rows=[]
for market,company,quote in [
('上市','https://openapi.twse.com.tw/v1/opendata/t187ap03_L','https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL'),
('上櫃','https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O','https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes')]:
    companies=get(company); quotes=get(quote)
    prices={str(pick(r,'Code','SecuritiesCompanyCode','證券代號','SecuritiesCode','股票代號','公司代號')).strip():number(pick(r,'ClosingPrice','Close','收盤價','Closing','收盤')) for r in quotes}
    found=[]
    for r in companies:
        code=str(pick(r,'公司代號','公司代號 ')).strip()
        price=prices.get(code)
        shares=number(pick(r,'已發行普通股數或TDR原股發行股數','已發行普通股數','普通股發行股數','已發行普通股數或TDR原股發行股數(股)','已發行普通股數(股)','已發行普通股數或TDR原股發行股數（股）'))
        if not shares:
            shares=next((number(v) for k,v in r.items() if '普通股' in k and '股數' in k and number(v)),None)
        if price and shares and len(code)==4 and code.isdigit():
            found.append(dict(code=code,name=pick(r,'公司簡稱','公司名稱'),market=market,price=price,cap=round(price*shares)))
    print(market, 'company keys',list(companies[0]),'quote keys',list(quotes[0]),'matched',len(found))
    if len(found)<100: raise RuntimeError(f'Incomplete {market} coverage: {len(found)}')
    rows.extend(found)
rows=sorted(rows,key=lambda x:x['cap'],reverse=True)[:100]
for i,r in enumerate(rows,1): r['rank']=i
pathlib.Path('stocks.json').write_text(json.dumps(dict(fetchedAt=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat(),stocks=rows),ensure_ascii=False),encoding='utf-8')
