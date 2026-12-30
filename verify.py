"""Run python verify.py to check the included CSVs and Power BI embedded data."""
from pathlib import Path
import base64
import csv
import json
import re
import zlib

root = Path(__file__).resolve().parent

def read(name):
    with (root / 'Data' / (name + '.csv')).open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))

def numeric(row, fields):
    return [int(row[k]) if k != 'AmountINR' and row[k] else
            round(float(row[k]), 2) if row[k] else None for k in fields]

def decode(table):
    source = '\n'.join(table['partitions'][0]['source']['expression'])
    chunks = re.findall(r'^        "([^"]+)"', source, re.M)
    return json.loads(zlib.decompress(base64.b64decode(''.join(chunks)), -15))

states, districts, india = read('State'), read('District'), read('India')
assert len(states) == len({(r['Period'], r['State']) for r in states}) == 1260
assert len(districts) == len({(r['Period'], r['State'], r['District']) for r in districts}) == 27411
assert len(india) == 35
assert all(all(int(v)==0 for k,v in r.items() if k.startswith(('Diff','Top'))) for r in read('Checks'))
for r in read('DistrictChecks'):
    for k,v in r.items():
        if k.startswith('StateMinus'):
            assert abs(float(v)) < 0.31 if k.endswith('INR') else int(v)==0
for row in india:
    group = [r for r in states if r['Period']==row['Period']]
    assert len(group)==36
    for k in ('Payments','Users','Merchants','Retail','P2P','Utility'):
        assert sum(int(r[k] or 0) for r in group)==int(row[k])
    assert abs(sum(float(r['AmountINR']) for r in group)-float(row['AmountINR']))<1
db = json.loads((root/'PhonePe.SemanticModel'/'model.bim').read_text(encoding='utf8'))
tables = {t['name']:decode(t) for t in db['model']['tables']}
assert len(tables['QuarterPick']) == 35 and len(tables['MetricPick']) == 14
common = ['Payments','AmountINR','Users','Merchants']
for t,raw,keys in [('States',states,common+['Retail','P2P','Utility']),('Districts',districts,common)]:
    assert len(tables[t])==len(raw)
    for embedded,source in zip(tables[t],raw):
        assert embedded[0]==source['Period'] and embedded[2]==source['State']
        assert tables['QuarterPick'][embedded[1]-1][0]==embedded[0]
        if t=='Districts':
            assert embedded[3]==source['District']
        assert embedded[-len(keys):]==numeric(source,keys)
print('All 35 quarters, 1,260 state records and 27,411 district records passed.')
last,prior = india[-1],india[-5]
print('Payment count',last['Payments'])
print('YoY payment growth',format(int(last['Payments'])/int(prior['Payments'])-1,'.2%'))
print('Average payment in rupees',round(float(last['AmountINR'])/int(last['Payments']),2))
