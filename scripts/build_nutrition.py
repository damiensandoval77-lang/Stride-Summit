"""Calculate reference nutrients from pinned USDA SR Legacy source records.
Cup-to-gram conversions and food choices are editorial recipe assumptions.
No personal information is sent to USDA or the mirror.
"""
from pathlib import Path
from urllib.request import urlopen, Request
from concurrent.futures import ThreadPoolExecutor
import csv, hashlib, json, io, time
root=Path(__file__).resolve().parents[1]
mapping=json.loads((root/'data/recipe-portions.json').read_text())
source='https://raw.githubusercontent.com/matiasmorant/nutrition/0b235d88512e017a4f78ada4f0e797218a14a7c4/USDA_FoodData_Central_sr_legacy_food/'
blobs={'food.csv':'a4c1eb704fe6cadb35639c0a7d2e29721daf983d','food_nutrient.csv':'45590d9600a9716575ac43010842912baf25944f'}
def fetch(name):
    for attempt in range(3):
        try:
            with urlopen(Request(source+name,headers={'User-Agent':'Stride-Summit-nutrition-build'}),timeout=90) as r:data=r.read(45000000)
            assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==blobs[name], 'Pinned source digest mismatch'
            return data
        except Exception:
            if attempt==2:raise
            time.sleep(2)
with ThreadPoolExecutor(max_workers=2) as pool:foods,nutrients=list(pool.map(fetch,blobs))
ids={str(i) for pairs in mapping.values() for i,g in pairs}
def rows(data):return csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
names={r['fdc_id']:r['description'] for r in rows(foods) if r['fdc_id'] in ids}
keys={'1008':'kcal','1003':'protein','1005':'carbs','1004':'fat','1079':'fiber','1093':'sodium'}
lookup={i:{} for i in ids}
for r in rows(nutrients):
    i=r['fdc_id'];k=keys.get(r['nutrient_id'])
    if i in ids and k and r.get('amount','').strip():
        val=float(r['amount'])
        if k in lookup[i] and lookup[i][k]!=val:raise ValueError('Conflicting nutrient rows for '+i+' '+k)
        lookup[i][k]=val
output={}
for recipe,parts in mapping.items():
    total={k:0 for k in keys.values()};detail=[]
    for i,g in parts:
        i=str(i)
        if i not in names or not all(k in lookup[i] for k in ['kcal','protein','carbs','fat']):raise ValueError('Missing reference nutrients '+i)
        for k in total:
            if total[k] is None or k not in lookup[i]:total[k]=None
            else:total[k]+=lookup[i][k]*g/100
        detail.append({'fdcId':i,'description':names[i],'grams':g})
    output[recipe]={**{k:round(v,1) if v is not None else None for k,v in total.items()},'ingredients':detail}
    assert 0<output[recipe]['kcal']<2000 and 0<output[recipe]['protein']<150,recipe
(root/'nutrition-data.js').write_text('window.STRIDE_NUTRITION='+json.dumps(output,separators=(',',':'),ensure_ascii=True)+';\n')
print(f'USDA SR Legacy: {len(output)} recipes/snacks calculated from {len(ids)} verified source foods; energy and macros complete.',flush=True)
for id,r in output.items():print(id, r['kcal'],r['protein'],r['carbs'],r['fat'],flush=True)
