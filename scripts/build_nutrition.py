"""Calculate reference nutrients from pinned USDA SR Legacy source records.
Cup-to-gram conversions and food choices are editorial recipe assumptions.
No personal information is sent to USDA or the mirror.
"""
from pathlib import Path
from urllib.request import urlopen, Request
from concurrent.futures import ThreadPoolExecutor
import csv, hashlib, json, io, time, re
root=Path(__file__).resolve().parents[1]
mapping=json.loads((root/'data/recipe-portions.json').read_text())
expansion=json.loads((root/'data/recipe-expansion.json').read_text())
legacy_ids={'oats','chicken','tofu','eggs','lentils','salmon','yogurt','peanut-oats','bean-wrap','turkey','chickpea','tempeh','tofu-scramble','cottage-toast','chickpea-breakfast','tuna-potato','bean-pasta','chicken-wrap','edamame-rice','egg-bean-bowl','snack-apple-yogurt','snack-hummus-carrot','snack-edamame-fruit','snack-cottage-berries'}
if not isinstance(expansion,dict) or not all(isinstance(expansion.get(k),list) for k in ['recipes','snacks']):raise ValueError('Invalid recipe expansion')
seen=set(legacy_ids)
for group in ['recipes','snacks']:
    for recipe in expansion[group]:
        recipe_id=recipe.get('id')
        if not isinstance(recipe_id,str) or not re.fullmatch(r'[a-z0-9-]{1,80}',recipe_id) or recipe_id in seen:raise ValueError('Invalid or duplicate recipe id')
        seen.add(recipe_id)
        if recipe.get('type') not in ['Vegan','Vegetarian','Omnivore']:raise ValueError('Missing dietary tag: '+recipe_id)
        if group=='recipes' and recipe.get('slot') not in ['breakfast','main']:raise ValueError('Missing meal slot: '+recipe_id)
        if not all(isinstance(recipe.get(k),str) and 0<len(recipe[k])<=2000 for k in ['name','steps']):raise ValueError('Missing recipe wording: '+recipe_id)
        if type(recipe.get('prepMinutes')) is not int or not 1<=recipe['prepMinutes']<=120 or recipe.get('budgetTier') not in [1,2,3]:raise ValueError('Invalid preparation metadata: '+recipe_id)
        parts=mapping.get(recipe_id,[])
        if not parts or not isinstance(recipe.get('ingredients'),list) or len(recipe['ingredients'])!=len(parts):raise ValueError('Missing ingredient references: '+recipe_id)
        for text,part in zip(recipe['ingredients'],parts):
            match=re.match(r'^(\d+(?:\.\d+)?) g ',text) if isinstance(text,str) else None
            if not match or float(match[1])!=part[1]:raise ValueError('Ingredient weight mismatch: '+recipe_id)
if set(mapping)!=seen:raise ValueError('Recipe mappings and the library differ')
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
(root/'nutrition-data.js').write_text('window.STRIDE_NUTRITION='+json.dumps(output,separators=(',',':'),ensure_ascii=True)+';\nwindow.STRIDE_RECIPE_EXPANSION='+json.dumps(expansion,separators=(',',':'),ensure_ascii=True)+';\n')
print(f'USDA SR Legacy: {len(output)} recipes/snacks calculated from {len(ids)} verified source foods; energy and macros complete.',flush=True)
for id,r in output.items():print(id, r['kcal'],r['protein'],r['carbs'],r['fat'],flush=True)
