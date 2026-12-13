"""Rule invariants using actual browser code, not clinical validation."""
from playwright.sync_api import sync_playwright
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import threading,functools
root=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
    browser=p.chromium.launch(args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':393,'height':852})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(f'http://127.0.0.1:{server.server_port}/')
    result=page.evaluate("""()=>{
      let n=0,meals=0,assets=0;
      function check(ok,label){if(!ok)throw Error(label)}
      for(const sp of sports)for(const env of envs[sp])for(const goal of goals[sp])for(const level of ['Beginner','Intermediate','Advanced'])for(const days of [1,2,3,4,5])for(const duration of [15,30,60,120]){
        let plan={sport:sp,environment:env,goal,level,days,duration,weeks:12};
        for(const w of [0,1,3,7,11])for(let j=0;j<days;j++){
          const t=prescription(plan,w,j);
          check(t.minutes>=10&&t.minutes<=duration,'duration');
          check(t.effort>=1&&t.effort<=7,'effort');
          if(sp==='Running'&&level==='Beginner'){check(t.minutes<=30,'beginner running duration');check(j<3||t.name==='Easy walking recovery','extra beginner run becomes walk')}
          if(sp==='Climbing'&&level==='Beginner')check(t.minutes<=45,'beginner climbing duration');
          if(sp!=='Strength')check(enduranceBlocks(plan,t).reduce((n,b)=>n+b.seconds,0)===t.minutes*60,'timed block duration');
          if(sp==='Strength'){
            check(t.exercises.every(x=>Object.hasOwn(exerciseLibrary,x)),'unknown movement');check(t.exercises.every(x=>exerciseAvailable(x,plan)),'equipment suitability');
            check(t.sets>=1&&t.sets<=3&&t.reps>=6&&t.reps<=10,'strength bounds');
            check(!t.recovery||t.sets===1,'recovery volume');
            if(env==='Home / bodyweight')check(t.exercises.every(x=>!['Goblet squat','Leg press','Dumbbell bench press','Dumbbell Romanian deadlift','Seated cable row','Dumbbell overhead press','Lat pulldown','Hip thrust','Light cable row'].includes(x)),'home equipment');
          }
          s.checks=[{date:today(),energy:'Low',soreness:'High',sleep:4}];
          const light=adaptiveSession(plan,w,j);
          check(light.effort<=t.effort&&light.minutes<=t.minutes,'low recovery effort/time');
          if(sp==='Strength')check(light.sets<=t.sets,'low recovery sets');
          s.checks=[];n++;
        }
      }
      check(recipes.every(r=>Array.isArray(r.nutritionSource)&&r.nutritionSource.length>0),'USDA source coverage');check(Object.keys(nutrientData).length===24,'USDA recipe/snack coverage');
      for(const diet of ['Any','Omnivore','Vegetarian','Vegan'])for(const exclude of ['', 'soy','dairy','gluten','nuts','fish','egg','soy,dairy','sesame','tree nuts','peanuts','soybeans','shellfish','everything nonexistent'])for(const goal of ['Balanced','Higher protein','More endurance fuel'])for(const kg of [null,35,80,150,250]){
        s.profile={...initial().profile,diet,exclude,nutritionWeight:kg};mealGoal=goal;
        const eligibleIds=new Set(eligible().map(r=>r.id)),menu=weeklyMeals();
        check(menu.length===(eligibleIds.size?7:0),'weekly length');
        for(const day of menu)for(const id of day.recipes){
          check(eligibleIds.has(id),'excluded recipe');const r=recipes.find(x=>x.id===id);
          check(mealPortion(r)>=1&&mealPortion(r)<=2,'auto portion');
          check(Number.isFinite(r.kcal)&&r.kcal>0&&r.protein>0,'nutrition fields');
          check(diet!=='Vegan'||r.type==='Vegan','vegan recipe');
        }
        meals++;
      }
      s=initial();mealGoal='Balanced';servings=1;
      for(const name of Object.keys(exerciseLibrary)){
        const g=exerciseGuide(name);check(g.includes('How to perform')&&g.includes('Watch out for'),'guide incomplete');
        check(demoPhotos[name]?.length===2||name==='Prone Y-T raise'&&g.includes('prone-guide'),'visual coverage');
        assets++;
      }
      return {training:n,nutrition:meals,exerciseGuides:assets}
    }""")
    print('Program invariants PASS:',result,flush=True)
    loaded=page.evaluate("""async()=>{const paths=[...new Set(Object.values(demoPhotos).flat())];await Promise.all(paths.map(src=>new Promise((ok,fail)=>{let i=new Image();i.onload=()=>i.naturalWidth>0?ok():fail(Error(src));i.onerror=()=>fail(Error(src));i.src=src})));return paths.length}""")
    assert loaded==32,loaded
    page.locator('[data-action=tab][data-value=Profile]').click()
    assert page.get_by_text('Privacy and use',exact=True).count()==1
    assert page.get_by_text('Subscriptions',exact=True).count()==1
    assert not errors,errors
    print(f'All {loaded} visual assets decode; privacy and payment disclosures present PASS',flush=True)
    browser.close()
