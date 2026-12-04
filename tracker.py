import csv, json, os, time, urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

WALLET = '0x3bd1Cb17eBBB61926cb724124dCD41BB170b34e5'
MAXFI = '0x7d27cdfbfcc878f7e7349e216d44204bfd2afd55'
KEY = os.environ.get('ALCHEMY_API_KEY')
if not KEY:
    raise SystemExit('Missing ALCHEMY_API_KEY secret')
URL = 'https://base-mainnet.g.alchemy.com/v2/' + KEY
DATA = Path('data')
DATA.mkdir(exist_ok=True)

def request(params):
    body = json.dumps({'jsonrpc':'2.0','id':1,'method':'alchemy_getAssetTransfers','params':[params]}).encode()
    req = urllib.request.Request(URL, data=body, headers={'Content-Type':'application/json'}, method='POST')
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.load(resp)
            if 'error' in result:
                raise RuntimeError('Alchemy RPC error: ' + str(result['error']))
            return result['result']
        except Exception:
            if attempt == 4: raise
            time.sleep(2 ** attempt)

params = {'fromBlock':'0x0','toBlock':'latest','fromAddress':MAXFI,'toAddress':WALLET,
          'category':['erc20'],'excludeZeroValue':True,'withMetadata':True,'maxCount':'0x3e8'}
unique = {}
while True:
    result = request(params)
    for t in result.get('transfers',[]):
        if t.get('from','').lower()!=MAXFI.lower() or t.get('to','').lower()!=WALLET.lower():continue
        raw = t.get('rawContract') or {}
        contract = (raw.get('address') or '').lower()
        if not contract: raise RuntimeError('Missing token contract for transfer ' + t.get('hash',''))
        rawval = raw.get('value')
        dec = raw.get('decimal')
        if rawval is None or dec is None:
            raise RuntimeError('Missing raw token value or decimals for ' + t.get('hash',''))
        amount = Decimal(int(rawval,16)) / (Decimal(10) ** int(dec,16))
        if amount <= 0: continue
        ident = t.get('uniqueId')
        if not ident: raise RuntimeError('Missing uniqueId for transfer ' + t.get('hash',''))
        timestamp = (t.get('metadata') or {}).get('blockTimestamp')
        if not timestamp: raise RuntimeError('Missing timestamp for ' + ident)
        utc = datetime.fromisoformat(timestamp.replace('Z','+00:00')).astimezone(timezone.utc)
        unique[ident] = {'utc':utc.strftime('%Y-%m-%d %H:%M:%S'), 'unique_id':ident,
                         'hash':t['hash'],'from':t['from'],'to':t['to'],
                         'token':t.get('asset') or 'UNKNOWN','contract':contract,
                         'quantity':str(amount),'classification':'Unclassified MaxFi receipt'}
    print('Fetched page:',len(result.get('transfers',[])))
    if not result.get('pageKey'):break
    params['pageKey'] = result['pageKey']
    time.sleep(0.25)

rows = sorted(unique.values(),key=lambda x:(x['utc'],x['unique_id']))
fields = ['utc','unique_id','hash','from','to','token','contract','quantity','classification']
with (DATA/'maxfi_transfers.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
monthly = defaultdict(lambda:[Decimal(0),0])
for r in rows:
    key=(r['utc'][:7],r['token'],r['contract'])
    monthly[key][0]+=Decimal(r['quantity']);monthly[key][1]+=1
with (DATA/'monthly_actuals.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['month_utc','token','contract','quantity','transfer_count'])
    for (month,token,contract),(qty,count) in sorted(monthly.items()):w.writerow([month,token,contract,str(qty),count])

def month_index(m):
    y,mo=map(int,m.split('-'));return y*12+mo-1

def month_label(i):return f'{i//12:04d}-{i%12+1:02d}'

forecast=[]
if rows:
    current=datetime.now(timezone.utc).strftime('%Y-%m')
    months=[month_label(i) for i in range(month_index(rows[0]['utc'][:7]),month_index(current))]
    for token,contract in sorted({(r['token'],r['contract']) for r in rows}):
        vals=[monthly[(m,token,contract)][0] for m in months]
        n=len(vals)
        if n<3:continue
        xb=Decimal(n-1)/2;yb=sum(vals)/n
        den=sum((Decimal(i)-xb)**2 for i in range(n))
        slope=sum((Decimal(i)-xb)*(v-yb) for i,v in enumerate(vals))/den
        intercept=yb-slope*xb
        for offset in range(6):
            t=n+offset
            forecast.append([month_label(month_index(current)+1+offset),token,contract,
                             str(max(Decimal(0),intercept+slope*t)),str(slope)])
with (DATA/'six_month_forecast.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['month_utc','token','contract','projected_quantity','monthly_slope']);w.writerows(forecast)
(DATA/'status.json').write_text(json.dumps({'updated_utc':datetime.now(timezone.utc).isoformat(),
    'maxfi_transfer_count':len(rows),'source':'Alchemy Transfers API, Base mainnet',
    'classification':'Unclassified MaxFi receipt',
    'forecast':'OLS on completed months; descriptive, not guaranteed returns'},indent=2)+'\n')
print('Saved',len(rows),'MaxFi ERC-20 receipts; forecast rows',len(forecast))
