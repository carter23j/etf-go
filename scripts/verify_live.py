import json, urllib.request, re, pathlib
BASE='https://carter23j.github.io/etf-go/'
errors=[]
def check(name, fn):
    try: print('PASS',name,fn(),flush=True)
    except Exception as e: errors.append(name); print('FAIL',name,repr(e),flush=True)
def get(url,headers=None):
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers or {}),timeout=30) as r:
        assert r.status==200
        return r.read().decode()
def snapshot(path):
    d=json.loads(get(BASE+path)); rows=d if isinstance(d,list) else d['stocks']
    assert len(rows)>=(300 if path=='data.json' else 1800)
    return {'rows':len(rows),'priced':sum(x.get('price') is not None for x in rows)}
for path in ['','stocks.html','datasets.html','market-data.js','sw.js']:
    check('HTTP '+(path or 'index'),lambda p=path:len(get(BASE+p)))
for path in ['data.json','stocks.json']:
    check(path,lambda p=path:snapshot(p))
js=pathlib.Path('market-data.js').read_text()
key=re.search(r'apikey:\s*["\']([^"\']+)',js).group(1)
endpoint=re.search(r'https://[^\s\x27\x22]+/rest/v1/market_dataset_rows',js).group(0)
def dataset(kind):
    from urllib.parse import urlencode
    headers={'apikey':key,'Prefer':'count=exact','Range':'0-0'}
    q=urlencode({'dataset':'eq.'+kind,'select':'observed_on','order':'observed_on.desc','limit':1})
    dates=json.loads(get(endpoint+'?'+q,headers)); assert dates
    date=dates[0]['observed_on']
    q=urlencode({'dataset':'eq.'+kind,'observed_on':'eq.'+date,'select':'row_key'})
    with urllib.request.urlopen(urllib.request.Request(endpoint+'?'+q,headers=headers),timeout=30) as r:
        count=int(r.headers['Content-Range'].split('/')[-1]); assert count>0
        return {'date':date,'count':count}
for kind in ['emerging','daily_twse','revenue_twse','ownership']:
    check(kind,lambda k=kind:dataset(k))
if errors: raise SystemExit('Failed: '+', '.join(errors))
