"""Usage: python prepare.py path/to/pulse-main [output-directory]
Rebuild clean tables from the PhonePe/pulse restated release. Standard library only.
The dashboard and PBIP contain fixed snapshots. This script regenerates the CSVs for audit.
"""
from pathlib import Path
import sys, json, collections, csv, shutil
root=Path(sys.argv[1])
out=Path(sys.argv[2] if len(sys.argv)>2 else "Data")
out.mkdir(parents=True, exist_ok=True)
shutil.copyfile(root/'LICENSE',out/'PhonePe-LICENSE.txt')
data=root/'data'
def fetch(section,subject,path,optional=False):
    sub='/hover' if section=='map' else ''
    p=data/section/(subject+sub)/'country'/'india'/path
    if optional and not p.is_file(): return {}
    result=json.loads(p.read_text(encoding="utf8"))
    assert result["success"],p
    return result['data']
def counts(path):
    return {r['name']:r['paymentInstruments'][0]['count'] for r in fetch('aggregated','transaction',path)['transactionData']}
def geography(path):
    tx=fetch('map','transaction',path)['hoverDataList']
    results={v["name"]:[v["metric"][0]["count"],v["metric"][0]["amount"],None,None] for v in tx}
    assert len(results)==len(tx)
    for i,subject in enumerate(['user','merchant'],2):
        for n,v in fetch('map',subject,path,True).get('hoverData',{}).items():
            results.setdefault(n,[None]*4)[i]=v['registeredCount']
    return results
def add(values):
    return [sum(x or 0 for x in col) for col in zip(*values)]
def write(name,header,values):
    with (out/(name+'.csv')).open('w',newline='',encoding='utf-8') as dst:
        w=csv.writer(dst)
        w.writerow(header.split()); w.writerows(values)
def fmt(name):
    return name.removesuffix(' district').title().strip()
states=[];districts=[];national=[];audit=[];reconciliation=[]
for yearfile in sorted((data/'map/transaction/hover/country/india').glob('20??/[1-4].json')):
    y,q=int(yearfile.parent.name),int(yearfile.stem)
    period=f'{y} Q{q}'
    path=f'{y}/{q}.json'
    allstates=geography(path)
    nvol,namt,nusers,nmerch=add(allstates.values())
    cat=counts(path)
    totalusers,totalmerch=[fetch('aggregated',subject,path)['aggregated']['registeredCount'] for subject in ('user','merchant')]
    national.append([period,nvol,namt,nusers,nmerch,cat['Retail'],cat['P2P'],cat['Utility']])
    discrepancies=[nvol-sum(cat.values()),nusers-totalusers,nmerch-totalmerch]
    check=[]
    for j,subject in [(0,'transaction'),(2,'user'),(3,'merchant')]:
        top=fetch('top',subject,path)['states']
        check.append(sum(1 for a in top if allstates[a.get('entityName') or a.get('name')][j]!=(a['metric']['count'] if j==0 else a['registeredCount'])))
    audit.append([period,len(allstates),nvol,sum(cat.values()),nusers,totalusers,nmerch,totalmerch,*discrepancies,*check])
    for st,metrics in sorted(allstates.items()):
        folder='state/'+st.replace(' ','-')+'/'+path
        pay=counts(folder)
        row=[period,fmt(st),*metrics,pay.get('Retail'),pay.get('P2P'),pay.get('Utility')]
        states.append(row)
        ds=geography(folder)
        differences=[(a or 0)-b for a,b in zip(metrics,add(ds.values()))]
        reconciliation.append([period,fmt(st),len(ds),row[2]-sum(pay.values()),*differences])
        for dist,dmetrics in sorted(ds.items()):
            districts.append([period,fmt(st),fmt(dist),*dmetrics])
metrics='Payments AmountINR Users Merchants'
cats=' Retail P2P Utility'
write('State','Period State '+metrics+cats,states)
write('District','Period State District '+metrics,districts)
write('India','Period '+metrics+cats,national)
write('Checks','Period States MapTx CategoryTx MapUsers PublishedUsers MapMerchants PublishedMerchants DiffTx DiffUsers DiffMerchants TopTxErrors TopUserErrors TopMerchantErrors',audit)
write('DistrictChecks','Period State Areas StateMinusCategoryTx StateMinusDistrictTx StateMinusDistrictINR StateMinusDistrictUsers StateMinusDistrictMerchants',reconciliation)
print('State, district, India rows',len(states),len(districts),len(national))
