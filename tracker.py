import csv, json, os, time, urllib.parse, urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

WALLET = '0x3bd1Cb17eBBB61926cb724124dCD41BB170b34e5'
MAXFI = '0x7d27cdfbfcc878f7e7349e216d44204bfd2afd55'
API = 'https://api.etherscan.io/v2/api'
DATA = Path('data')
DATA.mkdir(exist_ok=True)
KEY = os.environ.get('ETHERSCAN_API_KEY')
if not KEY:
    raise SystemExit('Missing ETHERSCAN_API_KEY repository secret')

# Read complete token transfer history in pages, rather than relying on a fragile last-seen timestamp.
transfers = []
page = 1
while True:
    params = dict(chainid='8453', module='account', action='tokentx', address=WALLET,
                  startblock='0', endblock='999999999', page=str(page), offset='1000',
                  sort='asc', apikey=KEY)
    url = API + '?' + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=40) as response:
                payload = json.load(response)
            break
        except Exception:
            if attempt == 3: raise
            time.sleep(2 ** attempt)
    if payload.get('status') != '1':
        msg = str(payload.get('message', '')) + ': ' + str(payload.get('result', ''))
        if page == 1 and ('No transactions found' in msg):
            batch = []
        else:
            raise RuntimeError('Etherscan API error: ' + msg[:350])
    else:
        batch = payload['result']
    transfers.extend(batch)
    print('Page', page, 'returned', len(batch), 'transfers')
    if len(batch) < 1000: break
    page += 1
    time.sleep(0.35)

# Use logIndex to distinguish transfers within the same transaction.
unique = {}
for tx in transfers:
    if tx.get('from', '').lower() != MAXFI.lower() or tx.get('to', '').lower() != WALLET.lower():
        continue
    raw = int(tx.get('value', '0'))
    if raw <= 0: continue
    contract = tx.get('contractAddress', '').lower()
    ident = (tx['hash'].lower(), tx.get('logIndex', ''), contract, tx['from'].lower(), tx['to'].lower(), str(raw))
    unique[ident] = tx

rows = []
for tx in unique.values():
    decimals = int(tx['tokenDecimal'])
    quantity = Decimal(tx['value']) / (Decimal(10) ** decimals)
    rows.append({'utc': datetime.fromtimestamp(int(tx['timeStamp']), timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),
                 'hash': tx['hash'], 'log_index': tx.get('logIndex', ''),
                 'from': tx['from'], 'to': tx['to'], 'token': tx.get('tokenSymbol', ''),
                 'contract': tx.get('contractAddress', ''), 'quantity': str(quantity),
                 'classification': 'Unclassified MaxFi receipt'})
rows.sort(key=lambda r: (r['utc'], r['hash'], str(r['log_index'])))
with (DATA / 'maxfi_transfers.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=['utc','hash','log_index','from','to','token','contract','quantity','classification'])
    writer.writeheader(); writer.writerows(rows)

monthly = defaultdict(lambda: [Decimal(0), 0])
for row in rows:
    key = (row['utc'][:7], row['token'], row['contract'].lower())
    monthly[key][0] += Decimal(row['quantity']); monthly[key][1] += 1
with (DATA / 'monthly_actuals.csv').open('w', newline='') as f:
    w = csv.writer(f); w.writerow(['month_utc','token','contract','quantity','transfer_count'])
    for (month, token, contract), (qty, count) in sorted(monthly.items()):
        w.writerow([month,token,contract,str(qty),count])

# OLS forecast over completed calendar months, including months with zero receipts between first and last.
forecast = []
if rows:
    first = rows[0]['utc'][:7]
    today = datetime.now(timezone.utc).strftime('%Y-%m')
    def idx(month):
        y,m = map(int, month.split('-')); return y*12+m-1
    def label(n): return f'{n//12:04d}-{n%12+1:02d}'
    months = [label(i) for i in range(idx(first), idx(today))]
    series = sorted(set((r['token'],r['contract'].lower()) for r in rows))
    for token, contract in series:
        vals = [monthly[(m,token,contract)][0] for m in months]
        n = len(vals)
        if n < 3: continue
        xb = Decimal(n-1)/2; yb = sum(vals)/n
        den = sum((Decimal(i)-xb)**2 for i in range(n))
        slope = sum((Decimal(i)-xb)*(v-yb) for i,v in enumerate(vals))/den
        intercept = yb-slope*xb
        for i in range(n,n+6):
            forecast.append([label(idx(today)+i-n+1),token,contract,str(max(Decimal(0),intercept+slope*i)),str(slope)])
with (DATA / 'six_month_forecast.csv').open('w',newline='') as f:
    w=csv.writer(f); w.writerow(['month_utc','token','contract','projected_quantity','monthly_slope']);w.writerows(forecast)
(DATA / 'status.json').write_text(json.dumps({'updated_utc': datetime.now(timezone.utc).isoformat(),
    'maxfi_transfer_count':len(rows),'source':'Etherscan API V2, Base chain 8453',
    'forecast_note':'OLS completed-month quantity trend, not guaranteed yield or profit'},indent=2)+'\n')
print('Saved',len(rows),'MaxFi transfers; forecasts',len(forecast))
