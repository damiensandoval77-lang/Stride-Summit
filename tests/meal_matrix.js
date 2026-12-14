// Evaluated in the actual application context by program_matrix.py.
// Recipe-ID expectations are independent of eligible()/foodEligible().
(referencePortions) => {
  let assertions = 0, cases = 0, menusChecked = 0, swapCases = 0;
  const checks = [], examples = [];
  const check = (ok, label) => { assertions++; if (!ok) throw Error(label); };
  const semantic = (ok, label) => { check(ok, label); checks.push(label); };
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const sorted = values => [...values].sort();
  const all = ['oats','chicken','tofu','eggs','lentils','salmon','yogurt','peanut-oats','bean-wrap','turkey','chickpea','tempeh','tofu-scramble','cottage-toast','chickpea-breakfast','tuna-potato','bean-pasta','chicken-wrap','edamame-rice','egg-bean-bowl'];
  const vegan = ['tofu','lentils','peanut-oats','bean-wrap','chickpea','tempeh','tofu-scramble','chickpea-breakfast','bean-pasta','edamame-rice'];
  const meat = ['chicken','salmon','turkey','tuna-potato','chicken-wrap'];
  const breakfasts = ['oats','eggs','yogurt','peanut-oats','tofu-scramble','cottage-toast','chickpea-breakfast'];
  // Reviewed from the ingredient/source records, not from runtime type/slot
  // labels or the app's own foodEligible function.
  const addedVeganBreakfasts=['apple-chia-oats','blueberry-soy-smoothie','pear-quinoa-porridge','white-bean-toast','hummus-breakfast-wrap','sweet-potato-peanut-breakfast'];
  const addedVegetarianBreakfasts=['egg-spinach-sandwich','savory-cottage-quinoa'];
  const addedVeganMains=['lentil-savory-oats','black-bean-sweet-potato','peanut-tofu-pasta','chickpea-sandwich','white-bean-vegetable-soup','tempeh-couscous','edamame-quinoa-salad','lentil-potato-cakes'];
  const addedVegetarianMains=['egg-couscous-salad','cottage-broccoli-potato','yogurt-spinach-pasta'];
  const addedMeat=['chicken-orange-couscous','turkey-bean-chili','tuna-white-bean-toast','salmon-spinach-pasta','chicken-potato-soup'];
  all.push(...addedVeganBreakfasts,...addedVegetarianBreakfasts,...addedVeganMains,...addedVegetarianMains,...addedMeat);
  vegan.push(...addedVeganBreakfasts,...addedVeganMains);meat.push(...addedMeat);
  breakfasts.push(...addedVeganBreakfasts,...addedVegetarianBreakfasts);
  const snacks=['snack-apple-yogurt','snack-hummus-carrot','snack-edamame-fruit','snack-cottage-berries',
    'snack-peanut-banana-toast','snack-pear-peanut','snack-white-bean-dip','snack-hummus-pepper-roll',
    'snack-blueberry-chia-soy','snack-egg-tomato-toast','snack-yogurt-peanut-apple','snack-savory-cottage'];
  const excluded = {
    soy:['tofu','peanut-oats','tempeh','tofu-scramble','edamame-rice'],
    dairy:['oats','yogurt','cottage-toast'],
    wheat:['eggs','bean-wrap','turkey','chickpea','cottage-toast','bean-pasta','chicken-wrap'],
    gluten:['oats','eggs','yogurt','peanut-oats','bean-wrap','turkey','chickpea','cottage-toast','bean-pasta','chicken-wrap'],
    nuts:['yogurt','peanut-oats'],fish:['salmon','tuna-potato'],egg:['eggs','egg-bean-bowl'],
    sesame:['chicken-wrap','edamame-rice'],'tree nuts':['yogurt'],peanuts:['peanut-oats'],shellfish:[]
  };
  const addedWheat=['white-bean-toast','hummus-breakfast-wrap','egg-spinach-sandwich','peanut-tofu-pasta',
    'chickpea-sandwich','white-bean-vegetable-soup','tempeh-couscous','egg-couscous-salad',
    'yogurt-spinach-pasta','chicken-orange-couscous','tuna-white-bean-toast','salmon-spinach-pasta'];
  excluded.soy.push('apple-chia-oats','blueberry-soy-smoothie','pear-quinoa-porridge','sweet-potato-peanut-breakfast','peanut-tofu-pasta','tempeh-couscous','edamame-quinoa-salad');
  excluded.dairy.push('egg-spinach-sandwich','savory-cottage-quinoa','cottage-broccoli-potato','yogurt-spinach-pasta');
  excluded.wheat.push(...addedWheat);
  excluded.gluten.push(...addedWheat,'apple-chia-oats','blueberry-soy-smoothie','lentil-savory-oats','lentil-potato-cakes');
  excluded.nuts.push('sweet-potato-peanut-breakfast','peanut-tofu-pasta');
  excluded.peanuts.push('sweet-potato-peanut-breakfast','peanut-tofu-pasta');
  excluded.fish.push('tuna-white-bean-toast','salmon-spinach-pasta');
  excluded.egg.push('egg-spinach-sandwich','egg-couscous-salad');
  excluded.sesame.push('hummus-breakfast-wrap','edamame-quinoa-salad');
  excluded.soybeans = excluded.soy;
  const expectedIds = (diet, avoid) => all.filter(id =>
    (diet === 'Vegan' ? vegan.includes(id) : diet === 'Vegetarian' ? !meat.includes(id) : true)
    && !avoid.split(',').some(term => (excluded[term] || []).includes(id)));
  const setup = (diet='Any', goal='Balanced', avoid='', kg=null, revision=0) => {
    s=initial(); s.profile={...s.profile,diet,exclude:avoid,nutritionWeight:kg,menuRevision:revision};
    mealGoal=goal; swapMode='Similar'; pantryText=''; servings=1; swapped=false;
  };
  const poolFor = (ids, slot) => {
    const preferred=ids.filter(id => slot===0 ? breakfasts.includes(id) : !breakfasts.includes(id));
    return preferred.length ? preferred : ids;
  };
  const macro = (menu, key) => menu.flatMap(day=>day.recipes).reduce((sum,id)=>{
    const recipe=recipes.find(r=>r.id===id); return sum+recipe[key]*mealPortion(recipe);
  },0);
  const score = (a,b) => ['kcal','protein','carbs','fat'].reduce((n,key,i)=>
    n+Math.abs(a[key]*mealPortion(a)-b[key]*mealPortion(b))/[150,10,25,10][i],0);
  semantic(same(sorted(recipes.map(r=>r.id)),sorted(all)), 'The independently reviewed recipe inventory is complete');
  semantic(all.length===44&&snacks.length===12&&same(sorted(snackIdeas.map(r=>r.id)),sorted(snacks)),
    'All 44 reviewed meals and 12 optional snacks are available');
  semantic(same(sorted(breakfastIds),sorted(breakfasts)), 'The reviewed 15 breakfast recipes keep their intended meal slot');
  for(const diet of ['Any','Omnivore','Vegetarian','Vegan'])
    for(const avoid of ['', 'soy','dairy','gluten','nuts','fish','egg','soy,dairy','sesame','tree nuts','peanuts','soybeans','shellfish','everything nonexistent'])
      for(const goal of ['Balanced','Higher protein','More endurance fuel'])
        for(const kg of [null,35,80,150,250]) {
          setup(diet,goal,avoid,kg);
          const label=[diet,goal,avoid||'no exclusions',kg].join(' / '),ids=expectedIds(diet,avoid);
          check(same(sorted(eligible().map(r=>r.id)),sorted(ids)),label+' independent diet/exclusion whitelist');
          const before=JSON.stringify(s), menu=weeklyMeals();
          check(JSON.stringify(s)===before&&same(menu,weeklyMeals()),label+' generation is deterministic without mutating saved data');
          for(const revision of [0,1,2]) {
            s.profile.menuRevision=revision;
            const candidate=weeklyMeals(); menusChecked++;
            check(candidate.length===(ids.length?7:0),label+' seven days or explicit empty result');
            for(let day=0;day<candidate.length;day++) {
              const row=candidate[day];
              check(row.day===day+1&&row.recipes.length===3,label+' complete ordered day');
              for(let slot=0;slot<3;slot++) {
                const pool=poolFor(ids,slot);
                check(pool.includes(row.recipes[slot]),label+' meal fits independent slot and food preference');
                if(day&&pool.length>1) check(row.recipes[slot]!==candidate[day-1].recipes[slot],label+' avoids adjacent same-slot repetition');
              }
              const distinctPossible=(poolFor(ids,0).some(id=>!poolFor(ids,1).includes(id))?1:0)+Math.min(2,poolFor(ids,1).length);
              check(new Set(row.recipes).size>=Math.min(3,distinctPossible),label+' avoids avoidable same-day duplicates');
            }
            if(!avoid&&ids.length>=7) check(new Set(candidate.map(day=>day.recipes.join('|'))).size===7,label+' full week has seven different daily menus');
            if(revision===1&&ids.length>1) check(!same(candidate,menu),label+' a new revision offers another menu');
          }
          s.profile.menuRevision=0;
          for(let slot=0;slot<3;slot++) for(const id of (kg===80&&!avoid?poolFor(ids,slot):menu.length?[menu[0].recipes[slot]]:[])) {
            const original=recipes.find(r=>r.id===id), candidates=alternatives(slot,original);
            const expected=poolFor(ids,slot).filter(x=>x!==id);
            check(same(sorted(candidates.map(r=>r.id)),sorted(expected)),label+' alternatives preserve preferences and slot');
            check(candidates.every((r,i)=>!i||score(candidates[i-1],original)<=score(r,original)+1e-9),label+' Similar ranking uses actual recipe amounts');
            for(const mode of ['15 minutes','Budget-friendly','Pantry']) {
              swapMode=mode;pantryText='rice, beans';const choices=practicalChoices(slot,original);
              check(choices.every(r=>expected.includes(r.id)),label+' practical swaps stay eligible');
              if(mode==='15 minutes') check(choices.every(r=>convenience[r.id][0]<=15),label+' quick swaps meet declared time');
              if(mode==='Budget-friendly') check(choices.every((r,i)=>!i||convenience[choices[i-1].id][1]<=convenience[r.id][1]),label+' budget ordering');
              if(mode==='Pantry') {
                const matches=r=>['rice','beans'].filter(word=>r.ingredients.some(text=>text.toLowerCase().includes(word))).length;
                check(choices.every((r,i)=>!i||matches(choices[i-1])>=matches(r)),label+' pantry ordering');
              }
              swapCases++;
            }
          }
          cases++;
        }
  for(const diet of ['Any','Vegetarian','Vegan']) for(const kg of [null,80,250]) {
    setup(diet,'Balanced','',kg);const balanced=weeklyMeals(),baseProtein=macro(balanced,'protein'),baseCarbs=macro(balanced,'carbs');
    mealGoal='Higher protein';const protein=weeklyMeals();
    semantic(macro(protein,'protein')>=baseProtein-0.1,diet+' / '+kg+' higher-protein week emphasizes actual-portion protein');
    mealGoal='More endurance fuel';const endurance=weeklyMeals();
    semantic(macro(endurance,'carbs')>=baseCarbs-0.1,diet+' / '+kg+' endurance week emphasizes actual-portion carbohydrates');
    examples.push({diet,weight:kg,balanced,protein,endurance,
      totals:{balancedProtein:baseProtein,protein:macro(protein,'protein'),balancedCarbs:baseCarbs,carbs:macro(endurance,'carbs')}});
  }
  setup();
  for(const r of recipes) {
    const amounts=[];
    for(const kg of [35,80,150,250]) {s.profile.nutritionWeight=kg;amounts.push(mealPortion(r));}
    semantic(amounts.every((n,i)=>[1,1.5,2].includes(n)&&(!i||n>=amounts[i-1])),r.id+' automatic amount is bounded and monotonic');
    for(let amount=1;amount<=8;amount++) {s.profile.portionOverride=amount;check(mealPortion(r)===amount,r.id+' manual recipe amount '+amount);}
    delete s.profile.portionOverride;
  }
  for(const value of [-1,0,1.5,9,1000000]) {
    const data=initial();data.profile.portionOverride=value;let rejected=false;
    try {validateBackup(data);} catch(_) {rejected=true;}
    semantic(rejected,'Stored invalid recipe amount is rejected: '+value);
  }
  for(const kg of [null,0,34.9,250.1,NaN,Infinity]) {
    setup('Any','Balanced','',kg);
    semantic(proteinGuide()===null&&recipes.every(r=>mealPortion(r)===1),'Missing/out-of-range weight cannot create a protein or portion target: '+kg);
  }
  setup('Vegan','Balanced','dairy');
  semantic(eligible().some(r=>r.id==='peanut-oats'),'Dairy exclusion retains the vegan soy-milk recipe');
  for(const [term,ids,snacks] of [
    ['tomatoes',['lentils','bean-wrap','egg-bean-bowl','turkey','chickpea','bean-pasta'],[]],
    ['chickpeas',['chickpea','chickpea-breakfast','chicken-wrap'],['snack-hummus-carrot']],
    ['blueberries',['oats','yogurt'],['snack-cottage-berries']],
    [' SOY; DAIRY\nSesame ',[...excluded.soy,...excluded.dairy,...excluded.sesame],['snack-apple-yogurt','snack-hummus-carrot','snack-edamame-fruit','snack-cottage-berries']]
  ]) {
    setup('Any','Balanced',term);
    semantic(!eligible().some(r=>ids.includes(r.id))&&!snackIdeas.filter(foodEligible).some(r=>snacks.includes(r.id)),'Known compound/plural/source exclusions apply to recipes and snacks: '+term);
  }
  let ingredientReferences=0,scaledIngredients=0;
  semantic(referencePortions&&same(sorted(Object.keys(referencePortions)),sorted([...recipes,...snackIdeas].map(r=>r.id))),
    'Every meal and snack has an independently supplied canonical source mapping');
  for(const recipe of [...recipes,...snackIdeas]) {
    semantic(recipe.ingredients.length===recipe.nutritionSource.length,recipe.id+' displayed ingredient list covers every pinned reference');
    semantic(same(recipe.nutritionSource.map(x=>[Number(x.fdcId),x.grams]),referencePortions[recipe.id]),
      recipe.id+' generated source IDs and gram amounts exactly match the reviewed canonical mapping');
    recipe.ingredients.forEach((text,index)=>{
      const match=text.match(/^(\d+(?:\.\d+)?) g /),grams=recipe.nutritionSource[index].grams;
      check(match&&Number(match[1])===grams,recipe.id+' displayed base grams match the pinned ingredient reference');
      ingredientReferences++;
      for(const portion of [1.5,2,8]) {
        const scaled=recipeIngredient(text,portion),actual=scaled.match(/^(\d+(?:\.\d+)?) g /);
        check(actual&&Number(actual[1])===Number((grams*portion).toFixed(3))&&!scaled.includes('(about '),recipe.id+' ingredient grams scale without a stale household equivalent');
        scaledIngredients++;
      }
    });
  }
  semantic(recipes.find(r=>r.id==='tempeh').fiber===null,'Missing source fiber stays unknown rather than becoming zero');
  // An exact, hand-calculated source-quantity fixture, independent of groceryItems().
  setup();s.mealPlan=[{day:1,recipes:['chicken','chicken','eggs']}];
  const expectedRows=[
    'Bakery · Wholegrain bread — buy 1 package(s), about 454 g each; recipe reference 75 g',
    'Meat / fish · Chicken breast — buy 400 g raw (approximate cooking yield); recipe reference 300 g',
    'Pantry · Dry rice — buy 125 g dry (approximate cooked yield); recipe reference 325 g',
    'Pantry · Olive oil — buy 1 bottle(s), about 500 mL each; recipe reference 25 g',
    'Produce · Avocados — buy about 1 whole; recipe reference 75 g',
    'Produce / freezer · Broccoli florets (cooked and drained) — buy enough to provide 325 g after cooking, draining or peeling (yield varies); recipe reference 325 g',
    'Refrigerated · Eggs — buy about 2 whole; recipe reference 100 g'
  ];
  semantic(same(sorted(groceryItems()),sorted(expectedRows)),'Groceries aggregate repeated recipes and preserve cooked/raw/dry/count conversions');
  semantic(shoppingWeight(1025)==='1.025 kg'&&shoppingWeight(1125)==='1.125 kg','Kilogram display preserves the rounded purchase quantity without rounding down again');
  semantic(recipeIngredient('40 g dry oats (about ½ cup)',2)==='80 g dry oats'&&recipeIngredient('40 g dry oats (about ½ cup)',1)==='40 g dry oats (about ½ cup)','Scaled gram quantities do not retain an obsolete household equivalent');
  s.shopping=groceryItems().map((name,i)=>({id:'grocery-'+i,name,done:false}));s.profile.shoppingSignature=grocerySignature();
  semantic(!groceryListStale(),'Fresh grocery source signature matches');
  s.shopping=s.shopping.filter(x=>x.name.includes('Wholegrain bread'));s.shopping[0].done=true;
  semantic(!groceryListStale(),'Personal shopping removals and checkmarks do not change recipe requirements');
  s.mealPlan[0].recipes[0]='salmon';
  semantic(groceryListStale(),'A changed recipe marks a trimmed list stale even when its retained row is unchanged');
  s.profile.shoppingSignature=grocerySignature();s.profile.portionOverride=2;
  semantic(groceryListStale(),'A changed recipe amount invalidates the grocery source signature');
  delete s.profile.shoppingSignature;
  semantic(groceryListStale(),'Legacy grocery lists without a source signature require refresh');
  delete s.profile.portionOverride;delete s.profile.menuGoal;delete s.profile.menuRevision;
  semantic(!!validateBackup(s)&&menuPreferenceNotice().includes('saved meals are kept'),'Legacy saved menus restore intact and receive an honest regeneration notice');
  const oldMenu=JSON.stringify(s.mealPlan);mealGoal='Higher protein';
  semantic(JSON.stringify(s.mealPlan)===oldMenu&&menuPreferenceNotice().includes('current fuel preference'),'Selecting another goal does not silently replace a legacy custom menu');
  replaceWeeklyMenu();
  semantic(s.profile.menuGoal==='Higher protein'&&s.profile.menuRevision===1&&!menuPreferenceNotice(),'Explicit regeneration tags the goal and revision and clears the pending notice');
  const generated=JSON.stringify(s.mealPlan),revision=s.profile.menuRevision,html=weeklyMealHTML();
  semantic(weeklyMealHTML()===html&&JSON.stringify(s.mealPlan)===generated&&s.profile.menuRevision===revision,'Rendering the meal cards never rotates or rewrites a saved menu');
  replaceWeeklyMenu();
  semantic(JSON.stringify(s.mealPlan)!==generated&&s.profile.menuRevision===revision+1,'Consecutive explicit regeneration changes the saved menu');
  s.profile.shoppingSignature=grocerySignature();
  const snapshot=JSON.stringify(s);
  semantic(same(validateBackup(JSON.parse(snapshot)),s),'New menu metadata and grocery signature survive an exact backup round trip');
  for(const [key,value] of [['menuRevision',-1],['menuRevision',0.5],['menuRevision',1000000],['menuGoal','Unknown'],['shoppingSignature','x'.repeat(16001)]]) {
    const invalid=JSON.parse(snapshot);invalid.profile[key]=value;let rejected=false;
    try {validateBackup(invalid);} catch(_) {rejected=true;}
    semantic(rejected,'Invalid stored meal metadata is rejected: '+key+' '+(typeof value==='string'?value.length:value));
  }
  s.profile.menuRevision=999999;replaceWeeklyMenu();
  semantic(s.profile.menuRevision===0&&s.mealPlan.length===7,'Saved menu revision wraps safely at its supported upper bound');

  // Favorites are a user-controlled shortlist, not a hidden dietary rule or a
  // command to repeat a recipe throughout the week. Pins intentionally fix an
  // existing day/slot while unpinned meals can rotate normally.
  setup();s.mealPlan=weeklyMeals();
  const withoutFavorites=weeklyMeals();s.profile.favoriteRecipeIds=['oats','chicken','tofu'];
  semantic(same(weeklyMeals(),withoutFavorites),'Favorites alone do not silently change weekly generation');
  swapMode='Favorites';
  for(let slot=0;slot<3;slot++) {
    const original=recipes.find(r=>r.id===s.mealPlan[0].recipes[slot]);
    semantic(same(sorted(practicalChoices(slot,original).map(r=>r.id)),
      sorted(poolFor(all,slot).filter(id=>['oats','chicken','tofu'].includes(id)&&id!==original.id))),
      'Favorites swaps contain only compatible saved alternatives for slot '+slot);
  }
  s.profile.diet='Vegan';
  semantic(same(favoriteRecipeIds(),['oats','chicken','tofu'])&&
    practicalChoices(1,recipes.find(r=>r.id==='lentils')).every(r=>r.id==='tofu'),
    'Incompatible favorites remain saved but cannot appear as vegan swap choices');
  s.profile.favoriteRecipeIds=['oats','oats','missing-recipe','snack-apple-yogurt'];
  semantic(same(favoriteRecipeIds(),['oats']),'Runtime favorites omit unknown/snack IDs and collapse duplicates');
  setup();s.mealPlan=weeklyMeals();
  s.profile.favoriteRecipeIds=['oats','tofu'];
  s.profile.pinnedMeals=[{day:1,slot:0,recipeId:s.mealPlan[0].recipes[0]},
    {day:7,slot:2,recipeId:s.mealPlan[6].recipes[2]}];
  const pins=JSON.parse(JSON.stringify(s.profile.pinnedMeals)),originalMenu=JSON.parse(JSON.stringify(s.mealPlan));
  s.shopping=groceryItems().map((name,i)=>({id:'pinned-shopping-'+i,name,done:false}));s.profile.shoppingSignature=grocerySignature();
  const sourceSignature=grocerySignature();
  s.profile.favoriteRecipeIds.push('chicken');
  semantic(grocerySignature()===sourceSignature&&!groceryListStale(),'Saving a favorite or pin does not invent a grocery change');
  for(const goal of ['Balanced','Higher protein','More endurance fuel']) {
    mealGoal=goal;replaceWeeklyMenu();
    semantic(same(pinnedMeals(),pins)&&pins.every(pin=>s.mealPlan[pin.day-1].recipes[pin.slot]===pin.recipeId),
      'Regeneration preserves exact pinned day/slot under '+goal);
    semantic(same(s.profile.favoriteRecipeIds,['oats','tofu','chicken'])&&
      s.mealPlan.some((row,i)=>row.recipes.some((id,j)=>!pins.some(pin=>pin.day===i+1&&pin.slot===j)&&id!==originalMenu[i].recipes[j])),
      'Unpinned meals can change while favorites are retained under '+goal);
  }
  const pinSnapshot=JSON.stringify(s);
  semantic(same(validateBackup(JSON.parse(pinSnapshot)),s),'Favorites and exact pins survive a validated backup round trip');
  for(const [label,value] of [
    ['not an array','oats'],['unknown recipe',['missing-recipe']],['snack ID',['snack-apple-yogurt']],
    ['duplicate IDs',['oats','oats']],['nonstring ID',[null]],['too many',Array(recipes.length+1).fill('oats')]
  ]) {
    const data=JSON.parse(pinSnapshot);data.profile.favoriteRecipeIds=value;let rejected=false;
    try{validateBackup(data)}catch(_){rejected=true}
    semantic(rejected,'Backup rejects invalid favorite metadata: '+label);
  }
  for(const [label,value] of [
    ['not an array',{}],['day zero',[{...pins[0],day:0}]],['day eight',[{...pins[0],day:8}]],
    ['fractional day',[{...pins[0],day:1.5}]],['slot three',[{...pins[0],slot:3}]],
    ['fractional slot',[{...pins[0],slot:0.5}]],['unknown recipe',[{...pins[0],recipeId:'missing-recipe'}]],
    ['different current meal',[{...pins[0],recipeId:pins[0].recipeId==='oats'?'eggs':'oats'}]],
    ['duplicate slot',[pins[0],pins[0]]],['null entry',[null]],['too many',Array(22).fill(pins[0])]
  ]) {
    const data=JSON.parse(pinSnapshot);data.profile.pinnedMeals=value;let rejected=false;
    try{validateBackup(data)}catch(_){rejected=true}
    semantic(rejected,'Backup rejects invalid pinned meal metadata: '+label);
  }
  const legacyPins=JSON.parse(pinSnapshot);delete legacyPins.profile.favoriteRecipeIds;delete legacyPins.profile.pinnedMeals;
  semantic(same(validateBackup(legacyPins),legacyPins),'Legacy backups without favorites or pins keep the exact original records');
  s=JSON.parse(pinSnapshot);s.profile.pinnedMeals=s.mealPlan.flatMap(row=>row.recipes.map((recipeId,slot)=>({day:row.day,slot,recipeId})));
  const fullyPinned=JSON.stringify(s.mealPlan);replaceWeeklyMenu();
  semantic(s.profile.pinnedMeals.length===21&&JSON.stringify(s.mealPlan)===fullyPinned&&!!validateBackup(s),
    'All 21 deliberately pinned slots remain exact during regeneration');
  setup();s.mealPlan=[{day:1,recipes:['oats','chicken','tofu']}];
  s.profile.pinnedMeals=[{day:1,slot:1,recipeId:'chicken'},{day:2,slot:0,recipeId:'oats'},
    {day:1,slot:2,recipeId:'salmon'},{day:9,slot:0,recipeId:'oats'}];
  s.profile.diet='Vegan';
  semantic(pinnedMeals().length===0,'Stale, unmapped and dietary-incompatible runtime pins cannot resurrect choices');
  replaceWeeklyMenu();
  semantic(s.profile.pinnedMeals.length===0&&s.mealPlan.every(row=>row.recipes.every(id=>vegan.includes(id))),
    'Regeneration drops invalid pins and respects the current diet');

  let fuelChecks=0;
  const fuelCheck=(ok,label)=>{fuelChecks++;semantic(ok,label)};
  const fuel=window.STRIDE_FUEL;
  fuelCheck(!!fuel&&typeof fuel.forDay==='function','The actual training-day guidance module is available offline');
  for(const [label,input,kind] of [
    ['no program',{sessions:[],hasPlan:false},'no-plan'],
    ['assigned rest day',{sessions:[],hasPlan:true},'rest'],
    ['unassigned work',{sessions:[],hasPlan:true,unassignedCount:1},'unscheduled'],
    ['strength',{sessions:[{sport:'Strength',minutes:40,role:'strength'}]},'strength'],
    ['climbing visit',{sessions:[{sport:'Climbing',minutes:120}]},'climbing'],
    ['short long-role run',{sessions:[{sport:'Running',minutes:30,role:'long',goal:'Marathon'}]},'easy'],
    ['60-minute run',{sessions:[{sport:'Running',minutes:60,role:'long'}]},'easy'],
    ['61-minute run',{sessions:[{sport:'Running',minutes:61,role:'long'}]},'longer'],
    ['quality run',{sessions:[{sport:'Running',minutes:40,role:'quality'}]},'quality'],
    ['long walk',{sessions:[{sport:'Running',minutes:90,role:'walk'}]},'easy'],
    ['recovery session',{sessions:[{sport:'Running',minutes:90,role:'recovery'}]},'easy'],
    ['recorded hard run',{sessions:[{sport:'Running',minutes:25,role:'recorded',effort:8,done:true}]},'quality'],
    ['recorded easy run',{sessions:[{sport:'Running',minutes:25,role:'recorded',effort:3,done:true}]},'easy'],
    ['unknown-duration marathon label',{sessions:[{sport:'Running',name:'Marathon',goal:'Marathon',minutes:null,role:'recorded'}]},'generic'],
    ['multiple short runs',{sessions:[{sport:'Running',minutes:40,role:'easy'},{sport:'Running',minutes:40,role:'easy'}]},'multiple']
  ]) {
    const result=fuel.forDay({date:'2026-12-09',day:2,...input});
    fuelCheck(result.kind===kind&&result.sessionCount===input.sessions.length&&result.date==='2026-12-09'&&result.day===2,
      'Training-day classification uses actual context: '+label);
    fuelCheck(result.sourceIds.length>0&&result.sourceIds.every(id=>/^https:\/\//.test(fuel.sources[id]?.url||'')),
      'Training-day advice retains an attributed HTTPS source: '+label);
  }
  const separate=fuel.forDay({sessions:[{sport:'Running',minutes:40,role:'easy'},{sport:'Running',minutes:40,role:'easy'}]});
  fuelCheck(!separate.notes.some(x=>x.includes('For the longer run'))&&separate.after.includes('Between sessions'),
    'Separate short sessions are not added together into a fictitious continuous long run');
  const unknownStrength=fuel.forDay({sessions:[{sport:'Strength',done:true,minutes:null}]});
  fuelCheck(unknownStrength.summary.includes('duration not recorded')&&!/\d+ min/.test(unknownStrength.summary),
    'Recorded strength without a duration does not invent measured minutes');
  const completedFuel=fuel.forDay({sessions:[{sport:'Running',minutes:75,role:'long',done:true}]});
  fuelCheck(completedFuel.summary.includes('75 min recorded')&&completedFuel.notes.some(note=>note.includes('recorded as completed')),
    'Completed work is labelled recorded and keeps recovery guidance');

  setup();
  const run=buildPlan({sport:'Running',goal:'Marathon',environment:'Road',level:'Intermediate',days:3,duration:90,weeks:4});
  run.id='fuel-mapping-run';s.plans=[run];
  const dates=weekDates(),calendar={dates,plans:[run],items:[
    {key:run.id+':0:0',p:run,slot:0,day:0,done:false},
    {key:run.id+':0:1',p:run,slot:1,day:4,done:false}]};
  const monday=trainingFuelForDay(1,calendar),tuesday=trainingFuelForDay(2,calendar),friday=trainingFuelForDay(5,calendar);
  fuelCheck(monday.date===dates[0]&&monday.sessionCount===1&&tuesday.date===dates[1]&&tuesday.sessionCount===0&&tuesday.kind==='rest'&&friday.kind==='quality',
    'The app maps each meal day to its own calendar sessions, including a real rest day');
  calendar.items[0].day=2;
  fuelCheck(trainingFuelForDay(1,calendar).sessionCount===0&&trainingFuelForDay(3,calendar).sessionCount===1,
    'Moving a workout changes only its mapped meal-day training context');
  enduranceTimer={id:run.id,week:0,slot:0,target:{...prescription(run,0,0),role:'long',minutes:75},targetMinutes:75,elapsed:0,started:null};
  fuelCheck(trainingFuelForDay(3,calendar).kind==='longer'&&trainingFuelForDay(3,calendar).summary.includes('75 min estimated'),
    'An unfinished frozen timer supplies its original prescribed duration to the matching meal day');
  enduranceTimer=null;
  const recorded={id:'fuel-recorded-run',sport:'Running',date:dates[2],minutes:24,rpe:3,planId:run.id,planWeek:0,planSlot:0};
  s.logs=[recorded];Object.assign(calendar.items[0],{done:true,log:recorded});
  fuelCheck(trainingFuelForDay(3,calendar).sessionCount===1&&trainingFuelForDay(3,calendar).summary.includes('24 min recorded'),
    'A completed planned workout uses actual recorded time exactly once');
  s.logs.push({id:'fuel-manual-strength',sport:'Strength',date:dates[1],sets:[{exercise:'Goblet squat',reps:8,load:10,unit:'kg',rpe:6}]});
  fuelCheck(trainingFuelForDay(2,calendar).kind==='strength'&&trainingFuelForDay(2,calendar).summary.includes('duration not recorded'),
    'A manual strength workout belongs only to its logged date without invented time');
  s.logs.push({id:'fuel-other-day',sport:'Climbing',date:dates[6],minutes:45});
  fuelCheck(trainingFuelForDay(2,calendar).sessionCount===1&&trainingFuelForDay(7,calendar).kind==='climbing',
    'Manual workouts from another day cannot leak into this day’s meal guidance');
  calendar.items.push({key:run.id+':0:2',p:run,slot:2,day:-1,done:false});
  fuelCheck(trainingFuelForDay(4,calendar).kind==='unscheduled'&&trainingFuelForDay(4,calendar).sessionCount===0,
    'Deferred workouts stay unassigned rather than silently attaching to an empty meal day');
  s=initial();mealGoal='Balanced';servings=1;swapMode='Similar';pantryText='';
  return {status:'passed',source_commit:window.STRIDE_APP_VERSION||null,physical_devices:false,
    matrix_cases:cases,weekly_menus_checked:menusChecked,swap_mode_cases:swapCases,ingredient_references:ingredientReferences,scaled_ingredients:scaledIngredients,assertions_passed:assertions,
    semantic_checks:checks.length,training_fuel_checks:fuelChecks,checks,examples};
}
