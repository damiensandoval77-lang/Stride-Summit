"""Rule invariants using actual browser code, not clinical validation."""
from playwright.sync_api import sync_playwright
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import threading,functools,json
root=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
    browser=p.chromium.launch(args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':393,'height':852})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(f'http://127.0.0.1:{server.server_port}/')
    result=page.evaluate("""()=>{
      let n=0,meals=0,assets=0,optionCases=0;
      const semantic=[],examples=[];
      function check(ok,label){if(!ok)throw Error(label)}
      const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
      function quality(ok,label){check(ok,label);semantic.push(label)}
      const profile=(sport,goal,level='Intermediate',environment=envs[sport][0],days=3,duration=60)=>({id:'quality-'+sport,sport,goal,level,environment,days,duration,weeks:12,currentWeek:0});
      const fingerprint=(p,t)=>JSON.stringify(p.sport==='Strength'?{exercises:t.exercises,sets:t.sets,reps:t.reps,rest:t.rest}:enduranceBlocks(p,t).map(b=>({name:b.name,seconds:b.seconds,cue:b.cue})));
      const weekTargets=(p,w)=>Array.from({length:p.days},(_,j)=>prescription(p,w,j));
      const weekVolume=(p,w)=>weekTargets(p,w).reduce((sum,t)=>sum+t.minutes,0);
      function verifyBlocks(p,t,label){
        const blocks=enduranceBlocks(p,t),middle=blocks.slice(1,-1);
        check(blocks.every(b=>Number.isInteger(b.seconds)&&b.seconds>0&&b.name&&b.cue),label+' positive labelled phases');
        check(blocks.reduce((sum,b)=>sum+b.seconds,0)===t.minutes*60,label+' exact total time');
        check(blocks[0].name==='Warm up'&&blocks.at(-1).name==='Cool down',label+' warm up/cool down');
        if(p.sport==='Running'&&t.intervals){
          const spec=t.intervals;
          check(middle.filter(b=>b.name===spec.workLabel).length===spec.repeats,label+' advertised repetitions actually run');
          for(let k=0;k<spec.repeats;k++){
            check(middle[2*k]?.name===spec.workLabel&&middle[2*k].seconds===spec.workSeconds,label+' work phase follows prescription');
            check(middle[2*k+1]?.name==='Easy recovery'&&middle[2*k+1].seconds===spec.recoverySeconds,label+' recovery phase follows prescription');
          }
          check(middle.length===spec.repeats*2||middle.length===spec.repeats*2+1&&middle.at(-1).name==='Easy finish',label+' remaining time is easy');
        }else if(p.sport==='Running'&&t.runWalk){
          for(let k=0;k<middle.length;k++){
            const expected=k%2?t.runWalk.walkSeconds:t.runWalk.runSeconds;
            check(middle[k].seconds===(k===middle.length-1?Math.min(expected,middle[k].seconds):expected),label+' run/walk phase seconds');
            check(k%2?middle[k].name==='Walking recovery':!middle[k].name.toLowerCase().includes('recovery'),label+' run/walk phase order');
          }
        }else if(p.sport==='Running'){
          check(middle.length===1,label+' easy outing is continuous');
          if(t.role==='walk')check(middle[0].name==='Comfortable walk',label+' walk has no hidden running');
        }else{
          check(Array.isArray(t.drills)&&t.drills.length>0,label+' climbing drill prescription');
          for(let k=0;k<middle.length;k++){
            const drill=t.drills[Math.floor(k/2)%t.drills.length],seconds=k%2?drill.restSeconds:drill.workSeconds;
            check(middle[k].name===(k%2?'Rest on the ground':drill.name),label+' climbing drill order');
            check(middle[k].seconds===(k===middle.length-1?Math.min(seconds,middle[k].seconds):seconds),label+' climbing work/rest seconds');
            if(k%2===0)check(middle[k].cue.includes(drill.cue)&&middle[k].cue.includes('never rush'),label+' climbing cue and safety carry through');
          }
        }
      }
      for(const sp of sports)for(const env of envs[sp])for(const goal of goals[sp])for(const level of ['Beginner','Intermediate','Advanced'])for(const days of [1,2,3,4,5])for(const duration of [15,30,60,120]){
        let plan={sport:sp,environment:env,goal,level,days,duration,weeks:12};
        for(let w=0;w<12;w++)for(let j=0;j<days;j++){
          const t=prescription(plan,w,j);
          const label=[sp,env,goal,level,days,duration,'week '+(w+1),'slot '+j].join(' / ');
          check(t.version===2&&t.role&&t.purpose&&t.progression,label+' version and purpose');
          check(t.phase===((w+1)%4===0?'Recovery':w<2?'Foundation':'Build'),label+' phase');
          check(t.minutes>=10&&t.minutes<=duration,label+' duration');
          check(t.effort>=1&&t.effort<=7,label+' effort');
          if(sp==='Running'&&level==='Beginner'){
            check(t.minutes<=30&&t.effort<=4&&!t.intervals,label+' beginner stays easy');
            const roles={1:['easy'],2:['easy','long'],3:['easy','skill','long'],4:['easy','walk','skill','long'],5:['easy','walk','skill','walk','long']};
            check(t.role===roles[days][j],label+' beginner running/walking roles');
          }
          if(sp==='Climbing'&&level==='Beginner')check(t.minutes<=45,'beginner climbing duration');
          if(sp!=='Strength')verifyBlocks(plan,t,label);
          if(sp==='Strength'){
            check(t.exercises.every(x=>Object.hasOwn(exerciseLibrary,x)),'unknown movement');check(t.exercises.every(x=>exerciseAvailable(x,plan)),'equipment suitability');
            check(t.sets>=1&&t.sets<=3&&t.reps>=6&&t.reps<=12,'strength bounds');
            check([90,120].includes(t.rest),label+' explicit rest');
            if(t.role==='strength')check(goal==='Build strength'?t.reps===6:goal==='Build muscle'?t.reps>=8&&t.reps<=12:t.reps>=8&&t.reps<=10,label+' goal repetition range');
            check(300+t.exercises.length*t.sets*t.reps*3+Math.max(0,t.exercises.length*t.sets-1)*t.rest<=t.minutes*60,label+' work plus rests fit time budget');
            check(!t.recovery||t.sets===1,'recovery volume');
            if(env==='Home / bodyweight')check(t.exercises.every(x=>!['Goblet squat','Leg press','Dumbbell bench press','Dumbbell Romanian deadlift','Seated cable row','Dumbbell overhead press','Lat pulldown','Hip thrust','Light cable row'].includes(x)),'home equipment');
          }
          s.checks=[{date:today(),energy:'Low',soreness:'High',sleep:4}];
          const light=adaptiveSession(plan,w,j);
          check(light.effort<=t.effort&&light.minutes<=t.minutes,'low recovery effort/time');
          if(sp==='Strength')check(light.sets<=t.sets,'low recovery sets');
          else {
            verifyBlocks(plan,light,label+' low recovery');
            if(sp==='Running')check(!light.intervals&&!light.runWalk&&['walk','recovery'].includes(light.role),label+' reduced run removes demanding phases');
            else check(light.role==='recovery'&&light.drills.every(d=>d.workSeconds<=60&&d.restSeconds>=180),label+' reduced climb removes demanding drills');
          }
          s.checks=[];n++;
        }
      }
      // Semantic checks compare actual executed work, not renamed session titles.
      for(const sp of sports)for(const env of envs[sp])for(const goal of goals[sp])for(const level of ['Beginner','Intermediate','Advanced']){
        const p=profile(sp,goal,level,env),label=[sp,env,goal,level].join(' / '),first=weekTargets(p,0);
        quality(new Set(first.map(t=>fingerprint(p,t))).size>=2,label+' has different daily work');
        if(sp==='Running'){
          quality(first[2].role==='long'&&first[2].minutes>first[0].minutes&&first[2].effort<=4,label+' long session differs and stays easy');
          quality(weekVolume(p,2)>weekVolume(p,0),label+' builds easy time before cutback');
          quality([3,7,11].every(w=>weekVolume(p,w)<weekVolume(p,w-1)&&weekTargets(p,w).every(t=>!t.intervals)),label+' fourth weeks reduce time and remove intervals');
          quality(weekVolume(p,4)>weekVolume(p,3)&&weekVolume(p,6)>weekVolume(p,2),label+' rebuilds after a lighter week');
        }else if(sp==='Climbing'){
          quality(weekVolume(p,2)>weekVolume(p,0)&&[3,7,11].every(w=>weekVolume(p,w)<weekVolume(p,w-1)),label+' volume builds with lighter weeks');
          quality(fingerprint(p,prescription(p,2,0))!==fingerprint(p,prescription(p,0,0)),label+' skill focus develops across weeks');
        }else{
          quality([0,1].every(j=>first[j].exercises[0]===prescription(p,2,j).exercises[0]&&!same(first[j].exercises,prescription(p,2,j).exercises)),label+' keeps movement anchors');
          quality([3,7,11].every(w=>weekTargets(p,w).every(t=>t.sets===1)),label+' planned recovery reduces sets');
          if(goal==='Build muscle')quality(prescription(p,6,0).reps>first[0].reps,label+' repetition ceiling progresses');
        }
        for(let length=2;length<=12;length++){
          const built=buildPlan({...p,weeks:length}),snapshot={...initial(),plans:[built]};
          check(built.weeks.length===length&&built.weeks.every(w=>w.sessions.length===p.days),label+' supported program length '+length);
          validateBackup(snapshot);
          check(same(prescription({...p,weeks:length},length-1,0),prescription(built,length-1,0)),label+' generated/saved plan consistency');
          optionCases++;
        }
        for(let available=15;available<=120;available+=5){
          for(const w of [0,11])for(let slot=0;slot<p.days;slot++){
            const target=prescription({...p,duration:available},w,slot);
            check(target.minutes>=10&&target.minutes<=available,label+' availability '+available);
          }
          optionCases++;
        }
      }
      for(const goal of goals.Running){
        const p=profile('Running',goal),target=prescription(p,0,1);
        quality(goal==='Build endurance'?!target.intervals&&target.role==='skill':target.role==='quality'&&target.intervals?.repeats>0,'Running / '+goal+' gives its stated experienced-session type');
      }
      const raceGoals=goals.Running.filter(g=>g!=='Build endurance');
      quality(new Set(raceGoals.map(goal=>fingerprint(profile('Running',goal),prescription(profile('Running',goal),0,1)))).size===raceGoals.length,'Experienced running goals have distinct actual interval work');
      quality(new Set(goals.Climbing.map(goal=>fingerprint(profile('Climbing',goal),prescription(profile('Climbing',goal),0,1)))).size===goals.Climbing.length,'Climbing goals have distinct timed practice');
      const general=profile('Strength','General fitness'),fatLoss=profile('Strength','Support fat loss');
      quality([0,2,3,6].every(w=>weekTargets(general,w).every((t,j)=>fingerprint(general,t)===fingerprint(fatLoss,prescription(fatLoss,w,j)))),'General fitness and support-fat-loss intentionally share balanced strength work');
      for(const goal of ['Half marathon','Marathon']){
        const p=profile('Running',goal);
        quality(planLabel(p)===goal+' foundation'&&planScope(p).includes('does not establish race readiness'),'Long-distance scope is explicit: '+goal);
      }
      // Coordinated plans must preserve recovery space and expose overload honestly.
      const scheduled=(counts)=>{
        s=initial();s.plans=sports.map((sp,i)=>buildPlan(profile(sp,goals[sp][0],'Beginner',envs[sp][0],counts[i],30)));
        return calendarEntries();
      };
      let calendar=scheduled([3,2,1]);
      quality(calendar.items.length===6&&calendar.items.every(x=>x.day>=0)&&new Set(calendar.items.map(x=>x.day)).size===6,'Compatible 3/2/1 combined week schedules all six sessions without double bookings');
      const runDays=calendar.items.filter(x=>x.p.sport==='Running').map(x=>x.day).sort((a,b)=>a-b);
      quality(runDays[1]-runDays[0]>1,'Combined week leaves a non-running day between beginner runs');
      calendar=scheduled([3,3,3]);
      quality(calendar.items.length===9&&calendar.items.filter(x=>x.day>=0).length<=6&&calendar.items.some(x=>x.day<0),'Overloaded programs defer work instead of filling every day or stacking workouts');
      quality(calendar.items.every(x=>!x.done)&&s.logs.length===0&&s.plans.every(p=>doneSlots(p).size===0),'Deferred work is never marked complete');
      const running=calendar.items.filter(x=>x.p.sport==='Running'&&x.day>=0);
      quality(running.every((x,i)=>running.slice(i+1).every(y=>Math.abs(x.day-y.day)>1)),'Overloaded calendar still spaces beginner runs');
      const entry=running[0],neighbor=entry.day===6?5:entry.day+1;
      quality(!!calendarPlacementReason(running[1],neighbor,calendar.items,calendar.dates),'Manual moves cannot violate beginner recovery spacing');
      s=initial();
      // User-selected training-cycle anchors, independent of weekday and DST.
      for(let offset=0;offset<7;offset++){
        const anchor=datePlus(today(),-offset);
        s=initial();s.profile.trainingWeekStart=anchor;
        s.plans=[buildPlan({...profile('Strength','Build strength','Intermediate','Gym',5,45),startsOn:anchor})];
        const c=calendarEntries();
        quality(c.dates[0]===anchor&&c.dates[6]===datePlus(anchor,6)&&c.items.length===5&&c.items.every(x=>x.day>=0)&&new Set(c.items.map(x=>x.day)).size===5&&c.items.some(x=>x.day===0),'Five sessions fit selected seven-day cycle, day offset '+offset);
        quality(c.dates.every((date,i)=>date===datePlus(anchor,i)),'Calendar dates remain consecutive, offset '+offset);
        quality(c.dates.every(date=>mealCalendarDate((new Date(date+'T12:00:00').getDay()+6)%7+1,c)===date),'Nutrition keeps actual weekday mapping, offset '+offset);
      }
      s=initial();s.profile.trainingWeekStart=today();
      s.profile.preferredRestDays=[(new Date(today()+'T12:00:00').getDay()+6)%7];
      s.plans=[buildPlan({...profile('Strength','Build strength','Intermediate','Gym',5,45),startsOn:today()})];
      let preferenceCalendar=calendarEntries();
      quality(preferenceCalendar.items.every(x=>x.day!==0)&&preferenceCalendar.items.filter(x=>x.day>=0).length===5,'Explicit rest weekdays take priority over default first day');
      s.profile.preferredRestDays=[0,1,2,3,4,5];
      preferenceCalendar=calendarEntries();
      quality(preferenceCalendar.items.filter(x=>x.day>=0).length===1&&preferenceCalendar.items.filter(x=>x.day<0).length===4,'Limited availability defers sessions instead of stacking them');
      s=initial();s.profile.trainingWeekStart=datePlus(today(),-2);
      const overduePlan=buildPlan({...profile('Strength','Build strength','Intermediate','Gym',3,45),startsOn:s.profile.trainingWeekStart});
      s.plans=[overduePlan];
      const beforeMove=calendarEntries(),proposal=missedWorkoutProposal(beforeMove);
      quality(proposal.proposals.length===1&&proposal.proposals[0].from===beforeMove.dates[0]&&proposal.proposals[0].to>today(),'Missed session proposal finds a future free day without displacing scheduled work');
      quality(beforeMove.items.every(x=>x.day===calendarEntries().items.find(y=>y.key===x.key).day)&&s.logs.length===0,'Preview never mutates the saved calendar or completion history');
      quality(proposal.items.filter(x=>x.day>=0).length===new Set(proposal.items.filter(x=>x.day>=0).map(x=>x.day)).size,'Missed-workout preview never double books');
      s=initial();const future=datePlus(today(),3);s.profile.trainingWeekStart=future;
      s.plans=[buildPlan({...profile('Strength','Build strength','Intermediate','Gym',5,45),startsOn:future})];
      quality(weekDates()[0]===future&&nextSlot(s.plans[0])===undefined&&calendarEntries().items.every(x=>x.day>=0),'Future start reserves seven days without enabling a premature session');
      quality(validateBackup(s).plans[0].startsOn===future,'Selected start survives backup validation');
      s=initial();s.profile.strengthBenchmarks={bench:{load:185,reps:1,unit:'lb',date:today()},squat:{load:100,reps:5,unit:'kg',date:today()},deadlift:{load:140,reps:1,unit:'kg',date:today()},press:{load:80,reps:1,unit:'lb',date:today()}};
      const pBar=buildPlan({...profile('Strength','Build strength','Intermediate','Gym',5,60),barbellLifts:Object.keys(barbellMoves)});
      s.plans=[pBar];
      quality(Object.values(barbellMoves).every(ex=>weekTargets(pBar,0).some(t=>t.exercises.includes(ex))),'Known barbell lifts actually appear in prescribed workouts');
      quality(suggestedLoad('Barbell bench press',pBar,6).load===125&&suggestedLoad('Barbell bench press',pBar,6).unit==='lb','Reported bench max drives rounded conservative initial load');
      quality(suggestedLoad('Barbell squat',pBar,8).load===70&&suggestedLoad('Barbell squat',pBar,8).unit==='kg','Reported working set drives unit-correct bounded estimate');
      quality(suggestedLoad('Dumbbell bench press',pBar,6).load==='','Never transfer a barbell max directly to dumbbells');
      s.checks=[{date:today(),energy:'Low',soreness:'High',sleep:4}];
      quality(suggestedLoad('Barbell bench press',pBar,6).load<125,'Recovery reduces benchmark-based suggestion');
      s.checks=[];s.logs=[{id:'barbell-actual',date:today(),sport:'Strength',environment:'Gym',sets:[{exercise:'Barbell bench press',reps:6,load:95,unit:'lb',rpe:5}]}];
      quality(suggestedLoad('Barbell bench press',pBar,6).load===95,'Actual completed sets supersede benchmark estimates');
      quality(validateBackup(s).profile.strengthBenchmarks.squat.unit==='kg','Benchmark values survive backup validation');
      s.logs=[];s.profile.strengthBenchmarks.bench.date=datePlus(today(),-91);
      quality(suggestedLoad('Barbell bench press',pBar,6).load==='','Stale max is not treated as current');
      s=initial();
      // Small recovery outings and other plans must not redefine a long-run baseline.
      const run=profile('Running','Marathon','Intermediate','Road',3,120),base=prescription(run,2,2);
      const log=(id,minutes,slot,planId=run.id)=>({id,sport:'Running',environment:'Road',date:today(),minutes,rpe:4,planId,planWeek:1,planSlot:slot});
      s.logs=[log('short-a',10,0),log('short-b',12,0)];
      quality(adaptiveSession(run,2,2).minutes===base.minutes,'Short easy logs cannot collapse a long run');
      s.logs=[log('other-a',10,2,'other-plan'),log('other-b',12,2,'other-plan')];
      quality(adaptiveSession(run,2,2).minutes===base.minutes,'Another plan cannot redefine a long-run target');
      s.logs=[log('long-a',70,2),log('long-b',72,2)];
      quality(adaptiveSession(run,2,2).minutes<=76&&adaptiveSession(run,2,2).minutes>=70,'Comparable comfortable long runs bound progression');
      s.logs=[];
      // Frozen targets use the original timer contract across an application update.
      const oldRun={name:'Controlled intervals',minutes:30,effort:6,recovery:false,detail:'Previously saved controlled intervals.'};
      const oldClimb={name:'Movement & footwork',minutes:30,effort:4,recovery:false,detail:'Previously saved movement practice.'};
      const oldRunPhases=[['Warm up',300],...Array.from({length:4},()=>[['Controlled effort',120],['Easy recovery',180]]).flat(),['Cool down',300]];
      const oldClimbPhases=[['Warm up',300],['Quiet feet',180],['Rest on the ground',120],['Weight shift',180],['Rest on the ground',120],['Easy movement',180],['Rest on the ground',120],['Quiet feet',180],['Rest on the ground',120],['Cool down',300]];
      for(const [sp,target,expected] of [['Running',oldRun,oldRunPhases],['Climbing',oldClimb,oldClimbPhases]]){
        const p=buildPlan(profile(sp,sp==='Running'?'10K':'Technique'));
        p.weeks=p.weeks.map((w,i)=>({week:i+1,recovery:(i+1)%4===0,sessions:Array(p.days).fill('Previously saved session text'),progression:'Previously saved progression'}));
        s={...initial(),plans:[p]};const before=JSON.stringify(s);
        validateBackup(s);prescription(p,2,1);planLabel(p);planScope(p);
        quality(JSON.stringify(s)===before,sp+' old saved plan stays valid and unchanged');
        localStorage.setItem(ENDURANCE_KEY,JSON.stringify({id:p.id,week:0,slot:1,targetMinutes:30,target,elapsed:650000,started:null}));
        enduranceTimer=null;loadEndurance();s.checks=[{date:today(),energy:'Low',soreness:'High',sleep:4}];
        const frozen=sessionPrescription(p,0,1),actual=enduranceBlocks(p,frozen).map(b=>[b.name,b.seconds]);
        quality(same(frozen,target)&&same(actual,expected),sp+' legacy timer restores exact frozen work despite new recovery rules');
        quality(prescribedText(p,0,1).includes(target.name+' · 30 min'),sp+' active plan preview uses the same frozen timer target');
        s.logs=[{id:'completed-'+sp,sport:sp,date:today(),environment:p.environment,planId:p.id,planWeek:0,planSlot:0}];
        const priorSport=sport;sport=sp;const preview=planView();sport=priorSport;
        quality(preview.includes('✓ Completed · Previously saved session text')&&!preview.includes('Previously saved progression')&&preview.includes('Week 4 · Recovery'),sp+' completed descriptions remain original while future phase and progression update');
        enduranceTimer=null;localStorage.removeItem(ENDURANCE_KEY);
      }
      const strength=buildPlan(profile('Strength','Build muscle','Intermediate','Gym',5,45));
      const frozenTarget={name:'Light technique & core',minutes:45,exercises:['Light cable row','Dead bug','Glute bridge'],sets:1,reps:10,effort:5,rest:90,recovery:false};
      const frozenDraft={id:strength.id,sessionId:'legacy-strength',date:today(),week:0,slot:4,target:frozenTarget,exercises:frozenTarget.exercises.slice(),index:1,set:0,records:[{exercise:'Light cable row',reps:10,load:10,unit:'lb',rpe:5}],skipped:0};
      s={...initial(),plans:[strength]};localStorage.setItem(DRAFT_KEY,JSON.stringify({draft:frozenDraft,restUntil:0}));workoutDraft=null;restoreDraft();
      quality(same(workoutDraft,frozenDraft)&&same(sessionPrescription(strength,0,4),frozenTarget),'Old strength draft keeps its original movement count, reps and recorded sets');
      quality(prescribedText(strength,0,4).includes('Light cable row, Dead bug, Glute bridge · 1 × 10 · RPE 5 · 90 sec rest'),'Old strength preview retains the exact frozen exercises, reps and rest');
      s.logs=[0,1].map(i=>({id:'prior-'+i,sport:'Strength',environment:'Gym',date:today(),sets:[{exercise:'Light cable row',reps:8,load:10,unit:'lb',rpe:5}]}));
      quality(suggestedLoad('Light cable row',strength).load===10,'Frozen target reps govern load suggestions instead of the new plan default');
      workoutDraft=null;localStorage.removeItem(DRAFT_KEY);s=initial();
      for(const [sp,goal,level] of [['Running','Marathon','Beginner'],['Running','Marathon','Intermediate'],['Running','5K','Intermediate'],['Strength','Build strength','Intermediate'],['Strength','Build muscle','Intermediate'],['Climbing','Technique','Beginner'],['Climbing','Bouldering performance','Intermediate'],['Climbing','Route endurance','Intermediate']]){
        const p=profile(sp,goal,level);examples.push({sport:sp,goal:planLabel(p),level,weeks:[0,1,2,3].map(w=>({week:w+1,sessions:weekTargets(p,w)}))});
      }
      check(recipes.every(r=>Array.isArray(r.nutritionSource)&&r.nutritionSource.length>0),'USDA source coverage');check(recipes.length===44&&snackIdeas.length===12&&Object.keys(nutrientData).length===56,'Expanded USDA recipe/snack coverage');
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
        check(writtenGuides.has(name)?g.includes(esc(exerciseLibrary[name][2]))&&g.includes(esc(exerciseLibrary[name][3]))&&exerciseLibrary[name][4].length>0:demoPhotos[name]?.length===2||name==='Prone Y-T raise'&&g.includes('prone-guide')||originalBarbellGuides.has(name)&&g.includes('Original body-position schematic only')&&g.includes('pose-grid'),'original visuals or complete written guide with swaps');
        assets++;
      }
      const advancedPlan={...profile('Strength','Build muscle','Intermediate','Gym',5,60),...programOptions({priority:'Back',split:'Specialization',block:'Alternating blocks'},'Strength')};
      const v3=buildPlan(advancedPlan);
      quality(Object.keys(exerciseLibrary).length>=100&&Object.keys(exerciseLibrary).every(n=>muscleMap[n]),'All movements have muscle tags');
      quality(trainingPhase(v3,0)==='Hypertrophy'&&trainingPhase(v3,4)==='Strength'&&prescription(v3,4,0).rest>prescription(v3,0,0).rest,'Alternating blocks change prescription');
      quality(muscleMap[prescription(v3,0,1).exercises[0]][0]==='Back'&&strengthTargets(v3,0).Back>strengthTargets({...v3,priority:'Balanced'},0).Back,'Priority changes order and target');
      quality(validateBackup({...initial(),plans:[v3]}).plans[0].priority==='Back','Program options survive restore');
      for(const split of splits)for(const environment of envs.Strength)for(const duration of [15,30,60])for(const days of [1,2,3,4,5]){
        const p={...advancedPlan,split,environment,duration,days};
        for(let w=0;w<8;w++)for(const t of weekTargets(p,w)){
          check(t.minutes<=duration&&t.exercises.length>0&&new Set(t.exercises).size===t.exercises.length&&t.exercises.every(n=>exerciseAvailable(n,p)),'split fits time and equipment');
          check(!t.recovery||t.sets===1,'light week');
        }
      }
      s.plans=[v3];
      const six=prescription(v3,0,0);
      const freshDraft={id:v3.id,week:0,slot:0,sessionId:'test-six',date:today(),target:six,exercises:six.exercises.slice(),index:0,set:0,records:[],skipped:0};
      localStorage.setItem(DRAFT_KEY,JSON.stringify({draft:freshDraft,restUntil:0}));
      restoreDraft();
      quality(six.exercises.length===6&&same(workoutDraft,freshDraft),'Six-movement draft resumes intact');
      workoutDraft=null;localStorage.removeItem(DRAFT_KEY);s=initial();
      const loggedSet={exercise:'Goblet squat',reps:10,load:100,unit:'lb',rpe:7};
      s.logs=[1,2].map(i=>({id:'log'+i,date:today(),sport:'Strength',environment:'Gym',sets:[{...loggedSet},{...loggedSet}]}));
      quality(suggestedLoad(loggedSet.exercise,v3,10).load===102.5,'Two comfortable sessions allow load progression');
      s.logs[1].sets[0].rpe=9;
      quality(suggestedLoad(loggedSet.exercise,v3,10).load===90,'Hard sets ease next load');
      s=initial();
      s=initial();sport='Strength';
      const easyPlan=buildPlan({...profile('Strength','Build muscle','Beginner','Gym',3,30),...programOptions({},'Strength'),startsOn:today()});
      s.plans=[easyPlan];s.profile.trainingWeekStart=today();
      quality(nextAction('').includes('calendarStart')&&todayView().indexOf('Start workout')<todayView().indexOf('DAILY MINDSET'),'Due workout before motivation');
      quality(nextAction('Saved session')==='Saved session','Resume wins over starting another workout');
      s.checks=[{date:today(),sleep:4,energy:'Low',soreness:'High'}];
      quality(!nextAction('').includes('calendarStart'),'Recovery protects direct start');
      s.checks=[];
      const firstExercise=prescription(easyPlan,0,0).exercises[0];
      s.profile.avoidMoves=[firstExercise];
      quality(!prescription(easyPlan,0,0).exercises.includes(firstExercise)&&validateBackup(s).profile.avoidMoves[0]===firstExercise,'Exercise avoidance works after generation and survives backup');
      s.profile.avoidMoves=[];
      quality(prescription(easyPlan,0,0).exercises[0]===firstExercise,'Restore a preferred movement');
      quality(explainTraining(easyPlan,prescription(easyPlan,0,0)).includes('pubmed')&&underTarget(easyPlan).includes('planned'),'Coaching explains the plan and identifies a volume gap');
      s.logs=[1,2,3].map(i=>({id:'ux'+i,date:datePlus(today(),-i),sport:'Strength',environment:'Gym',sets:[{exercise:firstExercise,load:30,reps:8,unit:'lb',rpe:7}]}));
      quality(plateau(firstExercise,easyPlan),'Three unchanged top sets trigger a review');
      s.logs[0].sets[0].reps=9;
      quality(!plateau(firstExercise,easyPlan),'A rep increase clears the review');
      s.logs=[];s.profile.trainingWeekStart=datePlus(today(),-1);easyPlan.startsOn=s.profile.trainingWeekStart;
      quality(nextAction('').includes('rescheduleMissed'),'Missed workout has an adjustment action');
      s=initial();

      return {training:n,nutrition:meals,exerciseGuides:assets,optionCases,semanticChecks:semantic.length,semantic,examples,source_commit:window.STRIDE_APP_VERSION||null}
    }""")
    print('Program invariants PASS:',{key:value for key,value in result.items() if key not in ('semantic','examples')},flush=True)
    meal_result=page.evaluate((root/'tests'/'meal_matrix.js').read_text(),
                              json.loads((root/'data'/'recipe-portions.json').read_text()))
    print('Independent meal quality PASS:',{key:value for key,value in meal_result.items() if key not in ('checks','examples')},flush=True)
    loaded=page.evaluate("""async()=>{const paths=[...new Set(Object.values(demoPhotos).flat())];await Promise.all(paths.map(src=>new Promise((ok,fail)=>{let i=new Image();i.onload=()=>i.naturalWidth>0?ok():fail(Error(src));i.onerror=()=>fail(Error(src));i.src=src})));return paths.length}""")
    assert loaded==32,loaded
    page.locator('[data-action=tab][data-value=Profile]').click()
    assert page.get_by_text('Privacy and use',exact=True).count()==1
    assert page.get_by_text('Subscriptions',exact=True).count()==1
    assert not errors,errors
    report={**result,'status':'passed','physical_devices':False,'visual_assets':loaded}
    (root/'audit-results').mkdir(exist_ok=True)
    (root/'audit-results'/'program-matrix.json').write_text(json.dumps(report,indent=2)+'\n')
    (root/'audit-results'/'meal-matrix.json').write_text(json.dumps(meal_result,indent=2)+'\n')
    print(f'All {loaded} visual assets decode; privacy and payment disclosures present PASS',flush=True)
    browser.close()
