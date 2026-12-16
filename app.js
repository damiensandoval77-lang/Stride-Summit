'use strict';
const KEY='stride-summit-v1';
const today=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`};
const initial=()=>({logs:[],plans:[],meals:[],checks:[],photos:[],measurements:[],profile:{name:'',goal:'General fitness',journey:true,diet:'Any',exclude:''},shopping:[],mealPlan:[],demo:false});
const storageKeys=[KEY,'stride-summit-draft-v2','stride-endurance-timer-v1'];let storageBaseline=new Map(),storageConflict=false,localMutationVersion=0,localTransaction=null;try{for(const k of storageKeys)storageBaseline.set(k,localStorage.getItem(k))}catch(e){}
let s;try{s={...initial(),...JSON.parse(storageBaseline.get(KEY)||'{}')};if(!s.profile||typeof s.profile!=='object'||['logs','plans','meals','checks','photos','measurements','shopping','mealPlan'].some(k=>!Array.isArray(s[k])))s=initial()}catch(e){s=initial()}
let tab='Today', sport='Strength', section='overview', prog='Strength', mealGoal=['Balanced','Higher protein','More endurance fuel'].includes(s.profile.fuelGoal)?s.profile.fuelGoal:'Balanced', servings=Number.isInteger(s.profile.portionOverride)?s.profile.portionOverride:1, swapKey='', toastTimer;
const $=id=>document.getElementById(id), esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function notify(m){if(localTransaction){localTransaction.message=m;return}$('toast').textContent=m;$('toast').style.display='block';clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').style.display='none',2400)}
function storageFresh(){if(storageConflict)return false;try{for(const k of storageKeys)if(localStorage.getItem(k)!==(storageBaseline.get(k)??null)){storageConflict=true;return false}return true}catch(e){return false}}
function storageWrite(key,value){
 try{if(!localTransaction)throw Error('A protected save is required');if(!storageFresh())throw Error('Storage changed or is unavailable');localTransaction.writes.set(key,value)}
 catch(error){if(localTransaction)localTransaction.failed=error;throw error}
}
function conflictNotice(){storageConflict=true;render();notify('Another window changed your data. Reload before continuing.');return false}
function save(){try{storageWrite(KEY,JSON.stringify(s));return true}catch(e){notify(storageConflict?'Another window changed your data. Reload before continuing.':'Storage full or unavailable. Export your data.');return false}}
function commit(change,message){if(!storageFresh())return conflictNotice();const old=JSON.stringify(s);change();if(!save()){s=JSON.parse(old);if(storageConflict)conflictNotice();return false}render();if(message)notify(message);return true}
function localSnapshotToken(){return localMutationVersion}
function localFormValues(){
 return [...(document.querySelectorAll?.('#app form')||[])].filter(f=>!f.id.startsWith('cloud-')&&!['restore','encrypted-export'].includes(f.id)).map(f=>({id:f.id,values:[...f.elements].map((el,index)=>({index,name:el.name,type:el.type,value:el.type==='file'||el.type==='password'?null:el.value}))}));
}
function mutationSnapshot(){
 return {state:JSON.stringify(s),draft:workoutDraft?JSON.stringify(workoutDraft):null,restUntil,timer:enduranceTimer?JSON.stringify(enduranceTimer):null,view:{tab,sport,section,prog,mealGoal,servings,swapKey,recipeLibraryMode,recipeSearch,guided:guided?{...guided}:null,guideMotion,exerciseSwap,movingSession,measurementPage},forms:localFormValues()};
}
function restoreMutation(snapshot){
 stopRest();if(enduranceInterval!==null)clearInterval(enduranceInterval);enduranceInterval=null;
 s=JSON.parse(snapshot.state);workoutDraft=snapshot.draft?JSON.parse(snapshot.draft):null;restUntil=snapshot.restUntil;enduranceTimer=snapshot.timer?JSON.parse(snapshot.timer):null;
 ({tab,sport,section,prog,mealGoal,servings,swapKey,recipeLibraryMode,recipeSearch,guided,guideMotion,exerciseSwap,movingSession,measurementPage}=snapshot.view);
 if(restUntil>Date.now())restInterval=setInterval(restTick,250);
 if(enduranceTimer?.started)enduranceInterval=setInterval(tickEndurance,500);
 render();
 for(const form of snapshot.forms){const el=$(form.id);if(!el?.elements)continue;for(const old of form.values){const field=el.elements[old.index];if(old.value!==null&&field?.name===old.name&&field.type===old.type)field.value=old.value}}
 for(const [name,value,checked] of shared){const el=$('onboard')?.elements.namedItem(name);if(el){el.value=value;if(el.type==='checkbox')el.checked=checked}}
 setupVisibility();
 syncOnboardingWeightBounds();
}
// A renderer's localStorage view can lag another window even after a Web Lock
// is granted. This separate committed snapshot is authoritative for freshness;
// it also retains the previous acknowledged values if an unfinished save fails.
const LOCAL_COMMIT_DB='stride-summit-local-commits-v1';
function localValues(values=storageBaseline){return storageKeys.map(key=>values.get(key)??null)}
function validLocalCommit(record){return record?.schema===1&&typeof record.revision==='string'&&Array.isArray(record.values)&&record.values.length===storageKeys.length&&record.values.every(value=>value===null||typeof value==='string')}
function openLocalCommits(){
 return new Promise((resolve,reject)=>{
  if(!globalThis.indexedDB){reject(Error('Shared save protection is unavailable'));return}
  let request,finished=false;
  const timer=setTimeout(()=>finish(Error('Shared save protection timed out')),5000);
  function finish(error,db){if(finished){db?.close();return}finished=true;clearTimeout(timer);if(error)reject(error);else resolve(db)}
  try{
   request=indexedDB.open(LOCAL_COMMIT_DB,1);
   request.onupgradeneeded=()=>{if(finished){request.transaction.abort();return}if(!request.result.objectStoreNames.contains('commits'))request.result.createObjectStore('commits')};
   request.onsuccess=()=>{request.result.onversionchange=()=>request.result.close();finish(null,request.result)};
   request.onerror=()=>finish(Error('Shared save protection is unavailable'));
   request.onblocked=()=>finish(Error('Shared save protection is busy'));
  }catch(error){finish(error)}
 });
}
async function localCommitRecord(next,expectedRevision){
 const db=await openLocalCommits();
 try{return await new Promise((resolve,reject)=>{
  let transaction,record,failure,finished=false;
  const timer=setTimeout(()=>{
   failure=Error('Shared save protection timed out');
   // Keep the lock until the database reports its terminal outcome. If the
   // commit already finished, abort can throw while oncomplete is still queued.
   if(transaction){try{transaction.abort()}catch(_){}}else finish(failure);
  },5000);
  function finish(error){if(finished)return;finished=true;clearTimeout(timer);if(error)reject(error);else resolve(next||record)}
  try{
   transaction=db.transaction('commits',next?'readwrite':'readonly');
   transaction.oncomplete=()=>finish();
   transaction.onabort=()=>finish(failure||Error('Shared save protection could not be committed'));
   transaction.onerror=()=>{failure=Error('Shared save protection could not be committed')};
   const store=transaction.objectStore('commits'),request=store.get('snapshot');
   request.onsuccess=()=>{
    try{
     record=request.result;
     if(record!==undefined&&!validLocalCommit(record))throw Error('Saved-data protection needs recovery');
     if(!next)return;
     if(record?.revision!==expectedRevision){storageConflict=true;throw Error('Another saved-data commit replaced this version')}
     store.put(next,'snapshot');
    }catch(error){failure=error;try{transaction.abort()}catch(_){}}
   };
  }catch(error){failure=error;if(transaction){try{transaction.abort()}catch(_){}}else finish(error)}
 })}finally{db.close()}
}
async function verifiedLocalCommit(){
 let record=await localCommitRecord();
 if(record===undefined)record=await localCommitRecord({schema:1,revision:uid(),values:localValues()},undefined);
 const values=localValues();if(record.values.some((value,index)=>value!==values[index])){storageConflict=true;return null}
 return record;
}
async function withLocalMutation(action,expectedBaseline=localSnapshotToken()){
 const locks=globalThis.navigator?.locks;
 if(typeof locks?.request!=='function'){notify('Safe saving is unavailable in this browser. Open the app in an updated browser; you can still export existing data.');return false}
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),5000);
 try{return await locks.request('stride-summit-local-write-v1',{mode:'exclusive',signal:controller.signal},async()=>{
  clearTimeout(timeout);
  if(expectedBaseline!==localMutationVersion){notify('Your data changed while this action was waiting. Review it and try again.');return false}
  if(!storageFresh()){if(storageConflict)return conflictNotice();notify('Storage is unavailable. Your saved data has not been changed.');return false}
  const committed=await verifiedLocalCommit();if(!committed)return conflictNotice();
  const snapshot=mutationSnapshot(),transaction={before:new Map(storageBaseline),writes:new Map(),failed:null,render:false,message:null},written=[];
  localTransaction=transaction;let result;
  try{
   result=await action();
   if(transaction.render&&tab==='Train'&&section==='guided'&&guided){const p=s.plans.find(x=>x.id===guided.id);if(p?.sport==='Strength'&&p.currentWeek===guided.week&&!doneSlots(p).has(guided.slot))prepareDraft(p,sessionPrescription(p,guided.week,guided.slot))}
   if(transaction.failed)throw transaction.failed;
   if(!storageFresh())throw Error('Storage changed during this action');
   // Persist the main record before clearing a draft or timer. A failed main
   // write therefore cannot erase unfinished work. Other windows use this lock.
   for(const key of storageKeys){if(!transaction.writes.has(key))continue;const value=transaction.writes.get(key);if(value===(transaction.before.get(key)??null))continue;if(value===null)localStorage.removeItem(key);else localStorage.setItem(key,value);written.push(key)}
   const nextBaseline=new Map(transaction.before);for(const [key,value] of transaction.writes)nextBaseline.set(key,value);
   if(written.length)await localCommitRecord({schema:1,revision:uid(),values:localValues(nextBaseline)},committed.revision);
   storageBaseline=nextBaseline;
   if(written.length)localMutationVersion++;
  }catch(error){
   for(const key of written.reverse()){try{const value=transaction.before.get(key)??null;if(value===null)localStorage.removeItem(key);else localStorage.setItem(key,value)}catch(_){storageConflict=true}}
   storageBaseline=new Map(transaction.before);localTransaction=null;restoreMutation(snapshot);
   if(storageConflict)return conflictNotice();
   notify('Could not save this change. Your previous data and entered values are kept. Free some storage, then try again.');return false;
  }finally{localTransaction=null}
  // Presentation must not roll back a committed save if a view itself fails.
  try{
   if(transaction.render)render();
   if(transaction.focusStep)focusWorkoutStep();else if(transaction.focusInput)document.querySelector('#guided-set input')?.focus();else if(transaction.focusHeading)document.querySelector('#app h1')?.focus({preventScroll:true});
   if(transaction.message)notify(transaction.message);
  }catch(error){console.error('Saved view could not refresh',error?.name);notify('Your change was saved. Reopen the app to refresh the screen.')}
  return result;
 })}catch(error){notify(error?.name==='AbortError'?'Another window is saving. Wait a moment, then try again.':'Safe saving is unavailable. Your data has not been changed.');return false}
 finally{clearTimeout(timeout)}
}
const pendingLocalControls=new WeakSet();
async function localEvent(control,action){
 if(pendingLocalControls.has(control))return;pendingLocalControls.add(control);
 try{return await withLocalMutation(()=>control.isConnected?action():false)}finally{pendingLocalControls.delete(control)}
}
const uid=()=>globalThis.crypto?.randomUUID?.()||`${Date.now()}-${Math.random()}`;
const isCalendarDate=v=>/^\d{4}-\d{2}-\d{2}$/.test(v||'')&&Number.isFinite(Date.parse(v+'T00:00:00Z'))&&new Date(v+'T00:00:00Z').toISOString().slice(0,10)===v;
const validDate=v=>isCalendarDate(v)&&v<=today();
// Restored records may come from UTC+14 while this device is still two local dates behind.
const validRecordedDate=v=>isCalendarDate(v)&&v<=new Date(Date.now()+14*60*60*1000).toISOString().slice(0,10);
const num=v=>Number(v), fmt=v=>Number(v).toFixed(1).replace(/\.0$/,''), cap=(v,a,b)=>Math.max(a,Math.min(b,v));
// Inline icons stay crisp on every device and are available offline.
const interfaceIcons={
 Today:'<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
 Train:'<rect x="4" y="5" width="16" height="16" rx="3"/><path d="M8 3v4m8-4v4M4 11h16m-12 5 2 2 5-4"/>',
 Fuel:'<path d="M5 3v6m3-6v6M3 3v6a3 3 0 0 0 6 0V3M6 12v9m13 0V3c-3 2-4 5-4 9h4"/>',
 Progress:'<path d="M4 20h16M7 16v-5m5 5V5m5 11v-8"/>',
 Profile:'<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/>',
 Strength:'<path d="m6 6 12 12M4 8l4-4m8 16 4-4M2 6l4-4m12 20 4-4M3 9l6-6m6 18 6-6"/>',
 Running:'<circle cx="15" cy="4" r="2"/><path d="m5 10 4-3 4 2 3 4h4m-7-4-3 5 4 3-1 5m-3-8-4 5H2"/>',
 Climbing:'<path d="m2 20 8-15 5 9 3-5 4 11H2Z"/><path d="m7 11 3 2 3-2"/>'
};
const interfaceIcon=name=>'<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'+interfaceIcons[name]+'</svg>';
const tabs=['Today','Train','Fuel','Progress','Profile'].map(name=>[name,interfaceIcon(name)]);
const tabLabels={Today:'Today',Train:'My Plan',Fuel:'Meals',Progress:'Progress',Profile:'Profile'};
const sports=['Strength','Running','Climbing'];
const envs={Strength:['Gym','Home / bodyweight'],Running:['Treadmill','Indoor track','Road','Trail'],Climbing:['Indoor bouldering','Outdoor bouldering','Indoor roped','Outdoor roped']};
const goals={Strength:['Build strength','Build muscle','General fitness','Support fat loss'],Running:['Build endurance','5K','10K','Half marathon','Marathon'],Climbing:['Technique','Bouldering performance','Route endurance']};
const option=(v,sel)=>`<option ${v===sel?'selected':''}>${esc(v)}</option>`;
const select=(name,arr,sel)=>`<select name="${name}">${arr.map(v=>option(v,sel)).join('')}</select>`;
const field=(label,html)=>`<label class="field">${label}${html}</label>`;
const input=(name,type='text',attrs='')=>`<input name="${name}" type="${type}" ${attrs}>`;
const nfield=(label,name,min,max,step='1',value='')=>field(label,input(name,'number',`min="${min}" max="${max}" step="${step}" ${value!==''?`value="${value}"`:''} required`));
const chips=(arr,current,action)=>`<div class="chips">${arr.map(x=>`<button class="chip ${current===x?'active':''}" data-action="${action}" data-value="${esc(x)}" aria-pressed="${current===x}">${esc(action==='section'?({log:'Manual log',plan:'My training plan',library:'Exercise library',history:'History'}[x]||x):x)}</button>`).join('')}</div>`;
const empty=t=>`<p class="small">${t}</p>`;
const heading=(ey,title,sub)=>`<div class="page-heading"><div class="eyebrow">${ey}</div><h1 tabindex="-1">${title}</h1>${sub?`<p>${sub}</p>`:""}</div>`;
const button=(text,action,val='',cls='secondary',label='')=>`<button type="button" class="${cls}" data-action="${action}" data-value="${esc(val)}"${label?' aria-label="'+esc(label)+'"':text==="×"?' aria-label="Remove item"':""}>${text}</button>`;
function recent(days){let d=new Date();d.setDate(d.getDate()-days+1);d.setHours(0,0,0,0);return s.logs.filter(l=>new Date(l.date+'T00:00:00')>=d&&l.date<=today())}
function points(){return new Set(s.logs.map(x=>x.date)).size*20+new Set(s.checks.map(x=>x.date)).size*10}
function logSummary(l){if(l.sport==='Strength')return `${l.sets.map(x=>`${x.exercise}: ${x.reps} × ${x.load} ${x.unit}`).join('; ')}`;if(l.sport==='Running')return `${fmt(l.distance)} ${l.unit} · ${fmt(l.minutes)} min · ${fmt(l.minutes/l.distance)} min/${l.unit}`;return `${l.grade} ${l.system} · ${l.completed}/${l.attempts} completed${l.project?' · '+l.project:''}`}
function logsHTML(list){return list.length?list.slice().reverse().sort((a,b)=>b.date.localeCompare(a.date)).map(l=>`<div class="item"><div class="row"><strong>${esc(l.sport)} · ${esc(l.environment)}</strong><span class="small">${esc(l.date)}</span></div><p>${esc(logSummary(l))}</p>${l.notes?`<p class="small">${esc(l.notes)}</p>`:''}${button('Delete','deleteLog',l.id,'secondary danger')}</div>`).join(''):empty('No sessions logged yet. Your first session starts here.')}

let guided=null;
const scheduleDays={1:[0],2:[0,3],3:[0,2,4],4:[0,1,3,5],5:[0,1,3,4,6]};
const weekDays=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
function doneSlots(p,w=p.currentWeek){return new Set(s.logs.filter(l=>l.planId===p.id&&l.planWeek===w).map(l=>l.planSlot))}
function nextSlot(p){
 if(p.startsOn&&p.startsOn>today())return undefined;
 const calendar=calendarEntries(),next=calendar.items.filter(x=>x.p.id===p.id&&!x.done&&x.day>=0).sort((a,b)=>a.day-b.day||a.slot-b.slot)[0];
 if(next)return next.slot;
 if(calendar.plans.some(x=>x.id===p.id))return undefined;
 const done=doneSlots(p);return Array.from({length:p.days},(_,i)=>i).find(i=>!done.has(i));
}

function recentCheck(){return s.checks.find(x=>x.date===today())}
function lowRecovery(){let c=recentCheck();return c&&(c.energy==='Low'||c.soreness==='High'||c.sleep<5)}
const homeMoves=new Set(['Bodyweight squat','Push-up variation','Glute bridge','Prone Y-T raise','Reverse lunge','Incline push-up','Hip hinge','Bird dog','Dead bug']);
function exerciseAvailable(name,p){return p.environment==='Gym'||homeMoves.has(name)}
function planLabel(p){return p.sport==='Running'&&['Half marathon','Marathon'].includes(p.goal)?p.goal+' foundation':p.goal}
function planScope(p){return p.sport==='Running'&&['Half marathon','Marathon'].includes(p.goal)?'Build a running base within your available time. Race preparation also needs your recent weekly running, longest comfortable run and race date. This foundation block does not establish race readiness.':p.level==='Advanced'?'A general training template. Use your established capacity and recovery; this is not individualized performance coaching.':''}
function goalSelect(name,sp){return '<select name="'+name+'">'+goals[sp].map(goal=>'<option value="'+esc(goal)+'">'+esc(planLabel({sport:sp,goal}))+'</option>').join('')+'</select>'}
function trainingPhase(p,w){if(p.sport==="Strength"&&p.program===3)return w%4===3?"Recovery":emphasis(p,w);return (w+1)%4===0?'Recovery':w<2?'Foundation':'Build'}
function buildStep(w){return Math.max(0,w-Math.floor((w+1)/4))}
function planProgression(p,w){
 if(trainingPhase(p,w)==='Recovery')return 'Lighter week: reduce demand, keep practice comfortable and take extra rest.';
 if(p.program===3&&p.sport==='Strength')return plainPhase(p,w)+' · '+['Establish comfortable loads.','Check your last sets before progressing.','Consolidate with clean technique.'][w%4]+' Stop with several good reps left. Keep the load steady when reps rise. Take extra rest for one-sided work.';
 if(p.sport==='Strength')return 'Main lifts stay familiar while supporting movements rotate. Compare weights only for the same exercise. '+(p.goal==='Build strength'?'Keep the main movements repeatable. Increase load only after two comfortable, well-controlled sessions; repeat or reduce whenever needed.':'Use the displayed repetition target as a ceiling. Repeat the previous target until form and recovery are comfortable; avoid increasing load and repetitions together.');
 if(p.sport==='Running')return 'Build easy time or running continuity gradually. These are upper guides, not catch-up targets: repeat an earlier week or walk more if the previous work was not comfortable. Keep the longer session easy.';
 return 'Repeat familiar climbs while refining this week’s movement focus. Progress precision before difficulty; do not raise grade and volume together. Rest whenever technique or recovery deteriorates.';
}
function runningRoles(p){
 if(p.level==='Beginner')return ({1:['easy'],2:['easy','long'],3:['easy','skill','long'],4:['easy','walk','skill','long'],5:['easy','walk','skill','walk','long']})[p.days];
 return ({1:['easy'],2:['easy','long'],3:['easy','quality','long'],4:['easy','quality','recovery','long'],5:['easy','quality','recovery','easy','long']})[p.days];
}
function runningPrescription(p,w,j){
 const beginner=p.level==='Beginner',recovery=trainingPhase(p,w)==='Recovery',step=buildStep(w),phase=trainingPhase(p,w);
 let role=runningRoles(p)[j],quality=role==='quality'&&!recovery&&p.goal!=='Build endurance'&&p.duration>=25;
 if(role==='quality'&&!quality)role='skill';
 const longCap=({'Build endurance':75,'5K':60,'10K':90,'Half marathon':105,'Marathon':120})[p.goal];
 const cap=Math.min(p.duration,beginner?30:role==='long'?longCap:60);
 const scale=role==='long'?.8:role==='recovery'||role==='walk'?.45:role==='quality'||role==='skill'?.55:.65;
 const growth=role==='long'?.025:role==='walk'||role==='recovery'?0:.015;
 const minutes=Math.max(10,Math.round(cap*Math.min(1,scale+step*growth)*(recovery?.72:1)));
 const purposes={easy:'Build comfortable aerobic consistency.',skill:'Practice relaxed rhythm and controlled breathing.',quality:'Practice a bounded amount of controlled effort with easy recovery.',long:'Develop time on your feet at conversational effort.',recovery:'Recover with a shorter, very easy outing.',walk:'Walk comfortably or take a rest day; no running required.'};
 let name=({easy:'Easy aerobic run',skill:'Easy rhythm practice',quality:'Controlled intervals',long:'Long easy run',recovery:'Short recovery run / walk',walk:'Easy walking recovery'})[role];
 if(beginner&&role!=='walk')name=role==='long'?'Longer easy run / walk':role==='skill'?'Run / walk rhythm practice':'Easy run / walk';
 if(recovery&&role!=='walk')name='Cutback · '+name.toLowerCase();
 const t={version:2,role,phase,name,minutes,effort:quality?6:role==='walk'||role==='recovery'?3:4,recovery,purpose:purposes[role],progression:planProgression(p,w),runWalk:null,intervals:null};
 if(beginner&&role!=='walk')t.runWalk={runSeconds:Math.min(180,60+Math.floor(step/2)*30)+(role==='skill'&&!recovery?30:0),walkSeconds:role==='long'?120:90};
 if(quality){
  const spec=({'5K':[60,120,4,8],'10K':[120,120,3,6],'Half marathon':[180,120,2,4],'Marathon':[300,120,2,3]})[p.goal];
  const total=minutes*60,main=total-2*Math.min(300,Math.floor(total/4));
  const repeats=Math.min(spec[3],spec[2]+Math.floor(step/3),Math.floor(main/(spec[0]+spec[1])));
  if(repeats>0)t.intervals={workSeconds:spec[0],recoverySeconds:spec[1],repeats,workLabel:p.goal==='5K'?'Controlled short effort':p.goal==='10K'?'Controlled steady effort':'Comfortable steady segment',workCue:'Run under control, never sprint. Slow down if breathing or form becomes strained.'};
 }
 const pattern=t.intervals?t.intervals.repeats+' × '+t.intervals.workSeconds/60+' min controlled, each followed by '+t.intervals.recoverySeconds/60+' min easy. Remaining time stays easy.':t.runWalk?'Alternate '+t.runWalk.runSeconds+' sec easy jogging with '+t.runWalk.walkSeconds+' sec walking; walk more whenever needed.':role==='walk'?purposes.walk:'Keep a comfortable conversation; walk whenever needed.';
 t.detail=t.purpose+' '+pattern+' Warm up and cool down within the target time. Repeat the previous week if needed.';
 return t;
}
const climbingSkills=[
 {name:'Quiet foot placement',cue:'Look at each foothold and place your foot deliberately; repeat a familiar easy movement.'},
 {name:'Balance and weight shift',cue:'Move your hips over the supporting foot and push through your legs while keeping your grip relaxed.'},
 {name:'Route reading and smooth movement',cue:'Choose the next holds before moving. Link a few familiar easy moves smoothly, then rest.'}
];
function climbingPrescription(p,w,j){
 const beginner=p.level==='Beginner',recovery=trainingPhase(p,w)==='Recovery',step=buildStep(w),phase=trainingPhase(p,w),light=recovery||j>=3;
 const session=p.days===1?step%3:j,focus=(session+Math.floor(step/2))%climbingSkills.length,skill=climbingSkills[focus];
 let role=light?'recovery':p.goal==='Technique'?'technique':session===1?(p.goal==='Route endurance'?'endurance':beginner?'sequence':'project'):session===2?'easy-volume':'technique';
 const cap=Math.min(p.duration,beginner?45:p.level==='Advanced'?90:75),scale=light?.45:role==='project'?.65:role==='endurance'||role==='easy-volume'?.8:.65;
 const minutes=Math.max(10,Math.round(cap*Math.min(1,scale+(light?0:step*.015))*(recovery?.75:1)));
 let drills,name,purpose;
 if(role==='project'||role==='sequence'){
  name=p.environment.includes('bouldering')?(beginner?'Bouldering sequence practice':'Controlled bouldering practice'):'Roped sequence practice';purpose='Read and rehearse a short familiar sequence, with full rest between attempts.';
  drills=[{name:'Read the sequence',cue:'From the ground, identify stable holds and feet. Choose a familiar sequence below your limit; use the protection and supervision required by your setting.',workSeconds:60,restSeconds:120},{name:'One controlled attempt',cue:'Rehearse the planned sequence without maximal pulling. Stop when form fades; no repeated limit attempts.',workSeconds:60,restSeconds:180}];
 }else if(role==='endurance'||role==='easy-volume'){
  name=role==='endurance'?'Easy route endurance':'Easy repeat climbing';purpose='Accumulate comfortable movement with planned rests, staying well below your limit.';
  drills=[{name:p.environment.includes('bouldering')?'Easy linked movements':'Comfortable route practice',cue:p.environment.includes('bouldering')?'Use an approved low traverse or a familiar easy problem. Keep the movement comfortable.':'Use a familiar easy route with appropriate supervision and a qualified belayer. Keep movement relaxed.',workSeconds:beginner?120:180,restSeconds:180},{name:'Efficient repeat',cue:'Repeat familiar easy movement with relaxed hands and deliberate breathing. Take a full rest before continuing.',workSeconds:120,restSeconds:180}];
 }else{
  name=light?'Easy technique recovery':skill.name;purpose=light?'Reduce climbing demand and rehearse comfortable movement. Rest instead if sore.':'Improve one movement skill on familiar, easy climbs.';
  drills=[{...skill,workSeconds:light?60:120,restSeconds:light?180:120},{...climbingSkills[(focus+1)%3],workSeconds:light?60:120,restSeconds:light?180:120}];
 }
 return {version:2,role,phase,name,minutes,effort:light?3:role==='project'&&!beginner?6:4,recovery,purpose,progression:planProgression(p,w),drills,detail:purpose+' Focus: '+drills.map(d=>d.name).join(' / ')+'. One controlled attempt is enough; rest freely and never rush a climb or descent for the timer.'};
}
// Planned variation (Kassiano et al., PMID 35438660). Keep anchors.
// Stagger accessory changes and repeat the last build menu during recovery.
function strengthMenu(p,w,j,easy,slot){
 const home=p.environment!=='Gym', step=buildStep(w);
 const pick=(list,offset=0)=>list[(Math.floor((step+offset)/2)+slot)%list.length];
 if(easy){
  const side=Math.floor(j/2), n=(step+side*2)%4;
  return [home?['Prone Y-T raise','Hip hinge','Incline push-up','Bodyweight squat'][n]:
   ['Light cable row','Hip hinge','Incline push-up','Prone Y-T raise'][n],
   (step+side)%2?'Bird dog':'Dead bug',side?'Bodyweight squat':'Glute bridge']
   .map((ex,i)=>i===2&&side&&n===3&&home?'Glute bridge':ex);
 }
 const lift=(key,fallback)=>!home&&p.barbellLifts?.includes(key)?barbellMoves[key]:fallback;
 const knee=home?'Bodyweight squat':'Goblet squat', lunge='Reverse lunge';
 const push=home?'Push-up variation':'Dumbbell bench press';
 const pull=home?'Prone Y-T raise':'Seated cable row';
 const vertical=home?'Bird dog':'Lat pulldown';
 const hinge=home?'Hip hinge':'Dumbbell Romanian deadlift';
 const bridge=home?'Glute bridge':'Hip thrust';
 const short=p.duration<30;
 const back=short?(step+slot)%2?vertical:pull:pick([pull,vertical],1);
 const menus=[
  [lift('squat',knee),lift('bench',push),back,pick([hinge,bridge])],
  [lift('deadlift',home?lunge:'Leg press'),lift('press',home?'Incline push-up':'Dumbbell overhead press'),
   back,p.barbellLifts?.includes('deadlift')&&!home?pick([knee,lunge]):pick([bridge,hinge])],
  [lunge,home?push:pick(['Incline push-up',push]),back,home?pick(['Dead bug',bridge]):bridge]
 ];
 return menus[slot].slice(0,short?3:4);
}
function prescription(p,w,j){
 if(p.sport==='Strength'&&p.program===3)return structuredClone(strengthWeek(p,w).sessions[j]);
 const recovery=(w+1)%4===0, beginner=p.level==='Beginner';
 if(p.sport==='Strength'){
  const easy=p.days>=4&&j%2===1;
  const alternate=p.days===1?buildStep(w)%3:p.days>=4?Math.floor(j/2)%3:j%3;
  const exercises=preferredMoves(strengthMenu(p,w,j,easy,alternate),p);
  const reps=easy?8:p.goal==='Build strength'?6:p.goal==='Build muscle'?Math.min(12,8+buildStep(w)):Math.min(10,8+buildStep(w)),rest=p.goal==='Build strength'?120:90;
  let sets=recovery||easy?1:beginner||p.duration<45?2:3;
  const estimate=()=>Math.ceil((300+exercises.length*sets*reps*3+Math.max(0,exercises.length*sets-1)*rest)/60);
  while(sets>1&&estimate()>p.duration)sets--;
  return {version:2,role:easy?'technique':'strength',phase:trainingPhase(p,w),name:easy?'Light technique & core':'Full-body '+['A','B','C'][alternate],minutes:Math.min(p.duration,estimate()),exercises,sets,reps,effort:recovery||easy?5:7,rest,recovery,purpose:p.goal==='Support fat loss'?'Build and maintain strength with the same balanced foundation used for general fitness; extra training is not a substitute for adequate fueling.':p.goal==='Build muscle'?'Accumulate controlled repetitions with repeatable movements.':'Practice repeatable full-body movements with comfortable, controlled effort.',progression:planProgression(p,w)};
 }
 return p.sport==='Running'?runningPrescription(p,w,j):climbingPrescription(p,w,j);
}
function prescribedText(p,w,j){const frozen=p.id&&workoutDraft?.id===p.id&&workoutDraft.week===w&&workoutDraft.slot===j?workoutDraft.target:p.id&&enduranceTimer?.id===p.id&&enduranceTimer.week===w&&enduranceTimer.slot===j?enduranceTimer.target:null;const t=frozen||prescription(p,w,j);return t.exercises?t.name+' · '+t.exercises.join(', ')+' · '+t.sets+' × '+t.reps+(t.version===3?' · Effort '+t.effort+'/10':' · RPE '+t.effort)+' · '+t.rest+' sec rest':t.name+' · '+t.minutes+' min · RPE '+t.effort+' · '+t.detail}
const barbellMoves={bench:'Barbell bench press',squat:'Barbell squat',deadlift:'Barbell deadlift',press:'Barbell overhead press'};
function validBenchmark(value){return value&&typeof value==='object'&&Number.isFinite(value.load)&&value.load>=1&&value.load<=2000&&Number.isInteger(value.reps)&&value.reps>=1&&value.reps<=10&&['lb','kg'].includes(value.unit)&&isCalendarDate(value.date)}
function benchmarkFields(){
 const saved=s.profile.strengthBenchmarks||{};
 return '<details class="settings-group" id="strength-benchmarks"><summary>Optional strength benchmarks</summary><div class="settings-body"><p>For lifts you already know, enter a current one-rep maximum or a recent comfortable working set (1–10 reps). Do not test a new max for this app. Leave unfamiliar lifts blank. Suggestions are conservative starting estimates, not strength tests.</p>'+Object.entries(barbellMoves).map(([key,name])=>{const b=validBenchmark(saved[key])?saved[key]:null;return '<div class="item"><h3>'+esc(name)+'</h3>'+field('Weight (optional)',input('benchmark_'+key,'number','min="1" max="2000" step="0.1" value="'+(b?b.load:'')+'"'))+'<div class="grid">'+field('Reps at that weight',input('benchmarkReps_'+key,'number','min="1" max="10" step="1" value="'+(b?b.reps:1)+'"'))+field('Unit',select('benchmarkUnit_'+key,['lb','kg'],b?.unit||'lb'))+'</div></div>'}).join('')+'<p class="small">Gym plans can use the exact barbell movements you enter. Use suitable equipment and safety supports; skip or substitute unfamiliar movements.</p></div></details>';
}
function readStrengthBenchmarks(d){
 if(!Object.hasOwn(d,'benchmark_bench'))return s.profile.strengthBenchmarks||{};
 const result={};
 for(const key of Object.keys(barbellMoves)){
  const raw=d['benchmark_'+key];
  if(!String(raw??'').trim())continue;
  const v={load:Number(raw),reps:Number(d['benchmarkReps_'+key]),unit:d['benchmarkUnit_'+key],date:today()};
  if(!validBenchmark(v))return null;
  const old=s.profile.strengthBenchmarks?.[key];
  if(validBenchmark(old)&&old.load===v.load&&old.reps===v.reps&&old.unit===v.unit)v.date=old.date;
  result[key]=v;
 }
 return result;
}
function planBarbellLifts(benchmarks,sp,environment){return sp==='Strength'&&environment==='Gym'?Object.keys(barbellMoves).filter(k=>validBenchmark(benchmarks[k])):[]}
function benchmarkSuggestion(ex,p,target){
 if(p.sport!=='Strength'||p.environment!=='Gym')return null;
 const key=Object.keys(barbellMoves).find(k=>barbellMoves[k]===ex),b=key&&s.profile.strengthBenchmarks?.[key];
 if(!validBenchmark(b)||dayDifference(today(),b.date)>90||b.date>today())return null;
 const est=b.reps===1?b.load:b.load*(1+b.reps/30);
 const fraction=Math.min(p.level==='Beginner'?.50:.70,target>=12?.55:target>=8?.60:.70);
 let load=Math.min(est*fraction,b.reps>1?b.load*.9:b.load);
 if(lowRecovery()||(p.currentWeek+1)%4===0)load*=.9;
 const increment=b.unit==='kg'?2.5:5;
 const rounded=load>=increment?Math.floor(load/increment)*increment:Math.floor(load*10)/10;
 if(rounded<=0)return null;
 return {load:rounded,unit:b.unit,note:'Conservative starting suggestion from your '+(b.reps===1?'reported max':'reported '+b.reps+'-rep set')+'. Warm up with lighter loads; reduce or skip if form or effort is not comfortable. Actual completed sets take priority.'};
}
function basics(combined){
 const lifting=sport==='Strength';
 const priority=field('Focus muscle (optional)',select('priority',['Balanced',...groups]));
 return field('Goal',goalSelect('goal',sport))+field('Experience',select('level',['Beginner','Intermediate','Advanced']))+
 field('Where will you train?',select('environment',envs[sport]))+
 '<div class="grid">'+nfield('Days per week','days',1,5,'1',3)+nfield('Minutes per session','duration',15,120,'5',30)+'</div>'+
 (lifting?priority:'')+
 '<details class="settings-group" id="training-options"><summary>Customize schedule'+(lifting?', split & weights':'')+'</summary>'+
 startDateField()+nfield('Weeks','weeks',2,12,'1',4)+preferredRestFields()+(combined?additionalSportsHTML():'')+
 (lifting?programmingFields()+benchmarkFields():combined?'<div id="extra-strength" hidden>'+priority+programmingFields()+benchmarkFields()+'</div>':'')+'</details>';
}
function setupVisibility(){
 const f=$('onboard'),extra=$('extra-strength');
 if(extra&&f){
  extra.hidden=!(Number(f.elements.extraStrength?.value)>0);
  for(const el of extra.querySelectorAll('input,select'))el.disabled=extra.hidden;
 }
}
function nextAction(resume){
 if(resume)return resume;
 if(!s.plans.length)return button('Build my plan','onboard','','btn full');
 const c=calendarEntries(),i=c.dates.indexOf(today()),free=!lowRecovery()&&!s.logs.some(l=>l.date===today());
 const due=c.items.find(x=>!x.done&&i>=0&&x.day===i);
 if(free&&due)return button('Start workout','calendarStart',due.key,'btn full');
 const r=missedWorkoutProposal(c);
 if(free&&r.proposals.length)return '<p>'+r.proposals.map(x=>esc(x.sport+' · '+weekdayLabel(x.from)+' → '+weekdayLabel(x.to))).join(' · ')+'</p>'+button('Move missed workouts','rescheduleMissed','','btn full');
 return button('Open My Plan','planOverview','','btn full');
}
function plainPhase(p,w){
 const phase=trainingPhase(p,w);
 return phase==='Hypertrophy'?'Build muscle':phase==='Strength'?'Build strength':phase==='Foundation'?'Practice the basics':phase;
}
function explainTraining(p,t){
 if(p.sport!=='Strength')return '';
 const focus=groups.includes(p.priority)&&t.exercises.some(n=>muscleMap[n]?.[0]===p.priority);
 const why=t.recovery||t.effort<=5?'This lighter workout gives you practice with less fatigue.':focus?'Your chosen muscle comes first so you can train it while fresh.':'Familiar lifts let you track progress. Supporting exercises change to train muscles in different ways.';
 return '<details class="settings-group"><summary>Why am I doing this?</summary><p>'+why+'</p><p>'+esc(t.purpose)+'</p><p class="small">Aim for '+t.effort+' out of 10 effort. Stop if it hurts. Rest longer whenever needed.</p><a href="https://pubmed.ncbi.nlm.nih.gov/41843416/" target="_blank" rel="noopener">Strength training review</a> · <a href="https://pubmed.ncbi.nlm.nih.gov/35438660/" target="_blank" rel="noopener">Exercise variety review</a></details>';
}
function lastAttempts(ex,p){
 return s.logs.filter(l=>l.sport==='Strength'&&l.environment===p.environment&&l.date<=today()&&dayDifference(today(),l.date)<=56&&l.notes!=='Partial guided workout')
 .reverse().sort((a,b)=>b.date.localeCompare(a.date)).map(l=>({date:l.date,sets:l.sets.filter(x=>x.exercise===ex)})).filter(a=>a.sets.length);
}
function plateau(ex,p){
 const attempts=lastAttempts(ex,p),three=attempts.filter((a,i)=>attempts.findIndex(x=>x.date===a.date)===i).slice(0,3);
 if(three.length!==3)return false;
 const top=three.map(a=>a.sets.reduce((best,x)=>x.load>best.load||x.load===best.load&&x.reps>best.reps?x:best));
 return three.every(a=>a.sets.length===three[0].sets.length)&&top.every(x=>x.unit===top[0].unit&&x.load===top[0].load&&x.reps===top[0].reps&&x.rpe>=7)&&top[0].rpe>=top[2].rpe;
}
function underTarget(p){
 if(p?.program!==3||p.sport!=='Strength'||p.currentWeek%4===3)return '';
 const {planned,targets}=strengthWeek(p,p.currentWeek);
 const gaps=groups.filter(g=>(planned[g]||0)<targets[g]).sort((a,b)=>Number(b===p.priority)-Number(a===p.priority)||((planned[a]||0)/targets[a]-(planned[b]||0)/targets[b]));
 if(!gaps.length)return '';
 const g=gaps[0];
 return '<p class="small">'+g+' · '+(planned[g]||0)+' of '+targets[g]+' weekly sets planned. '+(g===p.priority?'Your available time limits this focus.':'Choose this focus next time if it matters to you.')+' No catch-up sets needed.</p>';
}
function preferredMoves(names,p){
 const avoid=s.profile.avoidMoves||[],out=names.slice();
 for(const [i,n] of names.entries()){
  if(!avoid.includes(n))continue;
  const alt=exerciseLibrary[n][4].find(x=>muscleMap[x]?.[0]===muscleMap[n][0]&&!avoid.includes(x)&&!out.includes(x)&&exerciseAvailable(x,p)&&!originalBarbellGuides.has(x));
  if(alt)out[i]=alt;
 }
 return out;
}
function preferencePanel(){
 const list=s.profile.avoidMoves||[];
 return list.length?'<details class="settings-group"><summary>Skipped exercises ('+list.length+')</summary><p>We substitute these when a suitable option is available. Restore one for future sessions.</p>'+list.map(n=>button('Restore '+esc(n),'restoreMove',n)).join('')+'</details>':'';
}
function swapPanel(ex,choices){
 const same=choices.filter(n=>muscleMap[n]?.[0]===muscleMap[ex]?.[0]&&!s.profile.avoidMoves?.includes(n)&&!originalBarbellGuides.has(n));
 const ordered=[...same,...choices.filter(n=>!same.includes(n))];
 const pick=n=>button(esc(n),'chooseExercise',n);
 return '<div class="swap-options"><p>Equipment busy? Pick a replacement for today.</p>'+ordered.slice(0,3).map(pick).join('')+(ordered.length>3?'<details><summary>More alternatives</summary>'+ordered.slice(3).map(pick).join('')+'</details>':'')+(same.length?button('Avoid this exercise in future','avoidMove',ex):'')+'</div>';
}

function onboardingView(){return '<div class="card hero"><div class="eyebrow">START HERE</div><h2>Choose your sport</h2><p>Start today with four weeks of training. You can change the dates below.</p>'+chips(sports,sport,'onboardSport')+(sport==='Running'?'<p class="notice">Half-marathon and marathon choices build a foundation. A race schedule requires running history and a race date. Available minutes are a ceiling, not a target for every workout.</p>':'')+'<form id="onboard">'+basics(true)+'<details class="settings-group" id="meal-options"><summary>Meals, preferences & ingredients to avoid</summary><p>We can suggest meals with your plan. Check ingredients before eating.</p>'+field('Meal suggestions',select('includeMeals',['Include meals','Training only']))+field('Food preference',select('diet',['Any','Vegetarian','Vegan','Omnivore'],s.profile.diet))+field('Ingredients to avoid',input('exclude','text','maxlength="200" value="'+esc(s.profile.exclude)+'"'))+field('Fuel goal',select('fuelGoal',['Balanced','Higher protein','More endurance fuel'],sport==='Strength'?'Higher protein':sport==='Running'?'More endurance fuel':'Balanced'))+field('Body weight (optional)',input('bodyWeight','number','min="77.2" max="551.1" step=".1" placeholder="Optional"'))+field('Weight unit',select('weightUnit',['lb','kg']))+'<p class="small">Weight is optional and used only for an estimated protein guide. No calorie targets, weight-loss prescriptions or food logging. For pregnancy, medical conditions, eating disorders or special dietary needs, use qualified advice.</p></details>'+field('Adult confirmation','<select name="adult" required><option value="">Select</option><option value="yes">I am 18 or older</option></select>')+'<button class="btn full">Build my plan</button></form></div>'}

function syncOnboardingWeightBounds(form=$('onboard')){
 const weight=form?.elements.namedItem('bodyWeight'),unit=form?.elements.namedItem('weightUnit');
 if(!weight||!unit)return;
 weight.min=unit.value==='lb'?'77.2':'35';
 weight.max=unit.value==='lb'?'551.1':'250';
}

function planHero(p){
 if(!p)return '<div class="card hero"><h2>Get your training plan</h2><p>Set up your workouts and meals together.</p>'+button('Build my complete program →','onboard','','btn full')+'<details><summary>Choose one sport instead</summary><div class="plan-choice">'+button('Strength only','start','Strength')+button('Running plan','start','Running')+button('Climbing plan','start','Climbing')+'</div></details></div>';
 const j=nextSlot(p),w=p.currentWeek,done=doneSlots(p).size,t=j===undefined?null:adaptiveSession(p,w,j);
 return '<div class="card hero"><div class="eyebrow">'+(t?'YOUR NEXT WORKOUT':done===p.days?'WEEK COMPLETE':'RECOVERY SPACING')+'</div><h2>'+esc(t?t.name:done===p.days?p.sport+' week complete':'Review deferred workouts')+'</h2><p>'+esc(p.sport)+' · '+(t?t.minutes+' min · ':'')+'Week '+(w+1)+' of '+p.weeks.length+'</p><p class="compact-note">'+done+'/'+p.days+' prescribed sessions completed this week.</p>'+(t?(t.adaptation?'<p class="notice">'+esc(t.adaptation)+'</p>':'')+button('Start prescribed workout →','guided',p.id,'btn full'):'<p>Take your recovery days before moving forward.</p>')+button('View my plan','planOverview')+'</div>';
}
function suggestedLoad(ex,p,target=workoutDraft?.id===p.id?workoutDraft.target.reps:prescription(p,p.currentWeek||0,0).reps){
 const history=s.logs.filter(l=>l.sport==='Strength'&&l.environment===p.environment&&l.date<=today()).slice().sort((a,b)=>b.date.localeCompare(a.date)||s.logs.indexOf(b)-s.logs.indexOf(a)).map(l=>l.sets.filter(x=>x.exercise.toLowerCase()===ex.toLowerCase()&&x.load>0)).filter(a=>a.length);const last=history[0]?.[0];
 if(!last&&p.program===3&&homeMoves.has(ex)){
  const prior=s.logs.filter(l=>l.sport==='Strength'&&l.environment===p.environment&&l.date<=today()&&l.sets.some(x=>x.exercise===ex)).sort((a,b)=>b.date.localeCompare(a.date))[0];
  if(prior){
   const hard=prior.sets.some(x=>x.exercise===ex&&(x.rpe>=9||x.reps<target));
   return {load:0,unit:'lb',note:hard||lowRecovery()?'Prior effort was high or recovery is low. Use an easier swap or fewer reps.':'Stay at bodyweight. Add reps only within the target and with control.'};
  }
 }
 if(!last)return benchmarkSuggestion(ex,p,target)||{load:'',unit:'lb',note:'Choose a comfortable starting load; enter 0 for bodyweight.'};
 if(p.program===3){
  const recent=history.slice(0,2),hard=recent[0].some(x=>x.rpe>=9||x.reps<target-1);
  const stale=dayDifference(today(),s.logs.find(l=>l.sets?.includes(last)).date)>=14;
  const ease=hard||stale||lowRecovery()||p.currentWeek%4===3||workoutDraft?.id===p.id&&workoutDraft.target.effort<=5;
  const up=!ease&&recent.length===2&&recent.every(a=>a.length>=2&&a.every(x=>x.load===last.load&&x.unit===last.unit&&x.reps>=target&&x.rpe<=7));
  const load=ease?Math.floor(last.load*9)/10:up?Math.min(2000,Math.floor(last.load*10.25)/10):last.load;
  return {load,unit:last.unit,note:'Last time '+last.load+' '+last.unit+' · '+(ease?'Ease back for recovery, missed reps or a long break.':load>last.load?'Two controlled sessions. Try a small increase only if comfortable.':'Hold the load and focus on clean reps.')};
 }
 const reduction=lowRecovery()||history[0].some(x=>x.rpe>=9||x.reps<target-2)||((p.currentWeek+1)%4===0);
 const ready=history.length>=2&&history.slice(0,2).every(a=>a.every(x=>x.unit===last.unit&&x.load===last.load&&x.reps>=target&&x.rpe<=6));const load=reduction?Math.floor(last.load*.9*10)/10:ready?Math.min(2000,Math.floor(last.load*1.025*10)/10):last.load;
 return {load,unit:last.unit,note:'Previous '+last.load+' '+last.unit+' · '+(reduction?'reduced target; rest if needed':ready&&load>last.load?'small suggested increase if equipment and form allow; otherwise repeat':'repeat until comfortable')};
}

const exerciseLibrary={"Goblet squat":["squat","Quads, glutes, core","Hold a light dumbbell close to your chest. Bend hips and knees together, keeping feet planted; stand up smoothly.","Do not force depth or let knees collapse inward.",["Bodyweight squat","Leg press"]],"Bodyweight squat":["squat","Quads, glutes, core","Stand with feet comfortably apart. Sit down between your hips, then stand tall. Use a stable support if needed.","Keep heels down and use a comfortable range.",["Reverse lunge"]],"Leg press":["legpress","Quads, glutes","Adjust the seat so your back is supported. Place feet on the platform, lower under control, then press away.","Do not lock knees forcefully or let your lower back lift.",["Goblet squat","Bodyweight squat"]],"Reverse lunge":["lunge","Quads, glutes","Step one foot back, bend both knees comfortably, then push through the front foot to return. Alternate sides.","Use support if balance is difficult; avoid twisting.",["Bodyweight squat"]],"Dumbbell bench press":["bench","Chest, triceps, front shoulders","Lie on a stable bench, feet planted. Lower light dumbbells toward the sides of the chest, then press up smoothly.","Avoid bouncing, excessive elbow flare and unstable loads.",["Incline push-up","Push-up variation"]],"Push-up variation":["push","Chest, triceps, shoulders","Place hands on a stable surface, brace your trunk and lower your chest, then press away. Use knees or an incline if needed.","Do not let your hips sag or shrug your shoulders.",["Incline push-up"]],"Incline push-up":["incline","Chest, triceps, shoulders","Use a stable, fixed elevated surface. Keep body in a straight line, lower chest toward support and press away.","Check the support cannot slip; do not let hips sag.",["Push-up variation"]],"Dumbbell Romanian deadlift":["hinge","Hamstrings, glutes, back stabilizers","Hold light dumbbells close to your legs. Soften knees, push hips back until a comfortable hamstring stretch, then stand tall.","Avoid rounding the back or chasing floor depth.",["Hip hinge","Glute bridge"]],"Hip hinge":["hinge","Hamstrings, glutes","With soft knees, move hips backward while keeping your spine comfortable. Stand by bringing hips forward.","Do not turn this into a deep squat or force the stretch.",["Glute bridge"]],"Seated cable row":["row","Upper back, lats, biceps","Sit supported with feet braced. Pull the handle toward your lower ribs, then let arms extend slowly.","Avoid rocking backward or jerking the handle.",["Light cable row"]],"Light cable row":["row","Upper back, lats, biceps","Choose a light resistance. Pull elbows back while staying upright; return slowly.","Avoid leaning back to move the weight.",["Seated cable row"]],"Prone Y-T raise":["prone","Upper back, rear shoulders","Lie face down with neck relaxed. Lift arms slightly in a Y, lower, then lift in a T. Use no load at first.","Do not lift the chest or arch your lower back to gain height.",["Bird dog"]],"Glute bridge":["bridge","Glutes, hamstrings","Lie on your back with knees bent and feet down. Lift hips until trunk and thighs align comfortably, then lower.","Do not arch the lower back at the top.",["Hip hinge"]],"Hip thrust":["thrust","Glutes, hamstrings","Use a secure bench supporting the upper back. Feet stay planted as hips rise and lower; start unloaded.","Do not extend the lower back or use an unstable bench.",["Glute bridge"]],"Bird dog":["bird","Core, back, glutes","Start on hands and knees. Reach opposite arm and leg without rotating the trunk; return and alternate.","Keep the movement small if balance or back position changes.",["Dead bug"]],"Dead bug":["dead","Core","Lie on your back with arms up and knees bent. Slowly reach opposite arm and leg away, return, then switch.","Stop the reach before your lower back arches.",["Bird dog"]],"Dumbbell overhead press":["overhead","Shoulders, triceps","Start with light dumbbells near shoulder height. Brace your trunk and press overhead in a comfortable path, then lower.","Avoid excessive back arch or forcing painful overhead motion.",["Incline push-up"]],"Lat pulldown":["pull","Lats, upper back, biceps","Secure thighs beneath the pad. Pull the bar toward the upper chest, then return slowly.","Avoid pulling behind the neck or swinging.",["Seated cable row"]]};
// These four guides use original simplified body-position illustrations, not barbell photographs.
const originalBarbellGuides=new Set(Object.values(barbellMoves));
Object.assign(exerciseLibrary,{
 'Barbell bench press':['bench','Chest, triceps, shoulders','Use a stable bench in a rack with appropriate safety arms or a trained spotter. Warm up with a light load; plant feet, lower under control to a comfortable position and press smoothly.','Do not bounce the bar, lift alone without appropriate safeties or force painful range. Seek in-person instruction if unfamiliar.',['Dumbbell bench press','Incline push-up']],
 'Barbell squat':['squat','Quads, glutes, trunk','Use a suitable squat rack and set safety arms for your comfortable depth. Begin with a manageable load, brace, keep feet stable, descend under control and stand smoothly.','Do not force depth or grind through poor technique. Seek in-person instruction for bar placement and rack setup.',['Goblet squat','Leg press','Bodyweight squat']],
 'Barbell deadlift':['hinge','Glutes, hamstrings, back and trunk','With a manageable load and stable footing, set the bar near your body, brace and hinge at the hips; bend the knees as needed. Stand smoothly, then lower under control.','Do not jerk the bar or chase heavy loads. Seek instruction for setup, bracing and an appropriate starting height.',['Dumbbell Romanian deadlift','Hip hinge','Glute bridge']],
 'Barbell overhead press':['overhead','Shoulders, triceps, trunk','Start with a light bar in a suitable rack. Brace your trunk, press smoothly overhead within a comfortable range, then lower under control.','Avoid painful range, excessive back arch and loads you cannot control. Learn setup with a qualified coach.',['Dumbbell overhead press','Incline push-up']]
});
for(const [ex,alt] of [['Goblet squat','Barbell squat'],['Dumbbell bench press','Barbell bench press'],['Dumbbell Romanian deadlift','Barbell deadlift'],['Dumbbell overhead press','Barbell overhead press']])exerciseLibrary[ex][4].push(alt);
// Primary muscle, secondary muscles, existing guides. A leading * means no gym equipment.
const movementGroups=`
#Chest|Triceps,Shoulders|Dumbbell bench press,Barbell bench press,Incline push-up,Push-up variation
Incline dumbbell press|Set a low incline. Lower the bells beside your upper chest and press up.|Keep shoulders on the pad.
Machine chest press|Set handles at chest height. Press forward and return slowly.|Keep wrists over elbows.
Cable chest press|Face away from chest-high pulleys in a split stance. Press handles forward.|Keep your torso still.
Dumbbell floor press|Lie on the floor with knees bent. Lower upper arms gently to the floor and press up.|Never bounce your elbows.
Neutral-grip dumbbell press|Lie on a bench with palms facing in. Lower beside your ribs and press up.|Keep forearms vertical.
*Wall push-up|Place hands on a wall at chest height. Bend elbows and press away in a straight line.|Keep hips from sagging.
*Kneeling push-up|Support yourself on hands and knees. Lower chest between hands and press up.|Keep a straight line from knees to head.
*Paused push-up|Lower from a plank or knees. Pause briefly above the floor and press up.|Stop before your back arches.
#Chest|| 
Pec deck fly|Set the seat so elbows sit below shoulders. Bring the pads together slowly.|Avoid stretching behind the torso.
Standing cable fly|Step forward between pulleys. Sweep slightly bent arms together at chest height.|Keep elbow angle steady.
Low cable fly|Sweep low handles up and together to chest height with soft elbows.|Avoid swinging the torso.
#Back|Biceps|Seated cable row,Lat pulldown,Light cable row
Chest-supported dumbbell row|Lie chest down on an incline bench. Pull bells toward your ribs and lower.|Keep chest in contact.
One-arm dumbbell row|Support one hand on a bench. Row the opposite weight to your hip. Repeat both sides.|Avoid twisting.
Machine high row|Brace against the pad. Pull the handles down toward your sides.|Keep shoulders away from ears.
Neutral-grip pulldown|Sit under the thigh pad. Pull parallel handles toward the upper chest.|Avoid rocking backward.
Underhand pulldown|Grip palms toward you. Drive elbows down until bar nears upper chest.|Keep wrists straight.
Single-arm cable row|Sit tall facing a low pulley. Draw one elbow toward your hip. Repeat both sides.|Keep ribs facing forward.
Assisted pull-up|Set generous assistance. Pull your chest toward the handles and lower slowly.|Follow machine entry instructions. Avoid swinging.
Wide cable row|Sit tall and pull a wide handle toward lower chest, leading with elbows.|Avoid leaning back.
#Back||Prone Y-T raise
Straight-arm pulldown|Stand facing a high cable. Sweep the bar down toward thighs with soft elbows.|Keep ribs down.
Machine pullover|Brace against the pad. Drive the lever down in an arc toward your hips.|Avoid forcing overhead range.
*Prone W raise|Lie face down with bent elbows forming a W. Lift hands and elbows slightly, then lower.|Keep forehead supported.
*Reverse snow angel|Lie face down. Sweep arms slowly from sides toward overhead and back.|Stay in a painless range.
*Prone lat sweep|Lie face down with arms forward. Draw elbows toward ribs and reach out again.|Keep your chest down.
*Wall slide|Place forearms against a wall. Slide upward and return with gentle pressure.|Avoid arching the lower back.
#Shoulders|Triceps|Dumbbell overhead press,Barbell overhead press
Machine shoulder press|Set handles near shoulder height. Press upward smoothly and return.|Keep back against pad.
Seated neutral-grip press|Sit supported. Press palms-facing dumbbells overhead and return beside ears.|Avoid flaring ribs.
Half-kneeling dumbbell press|Kneel on one knee. Press one bell overhead and lower. Repeat both sides.|Keep torso vertical.
#Shoulders||
Dumbbell lateral raise|Raise light bells out slightly forward to shoulder height and lower.|Avoid shrugging.
Cable lateral raise|Stand sideways to a low cable. Lift the outer arm to shoulder level. Repeat both sides.|Avoid leaning.
Machine lateral raise|Place upper arms against pads. Lift elbows outward and return slowly.|Keep neck relaxed.
Reverse pec deck|Face the pad. Open the handles outward with softly bent elbows.|Avoid pulling elbows far behind you.
Rear delt fly|Lie face down on an incline bench. Spread light bells outward then lower.|Keep chest supported.
Rope face pull|Pull a face-height rope toward your eyebrows with elbows wide.|Use a light load without leaning.
*Prone T raise|Lie face down, arms out like a T. Lift hands slightly and lower.|Keep neck neutral.
*Wall shoulder tap|Lean into a wall on straight arms. Tap opposite shoulders alternately.|Keep hips square.
*Arm scaption|Stand tall with thumbs up. Raise arms slightly forward of your sides and lower.|Stay below painful ranges.
#Biceps||
Dumbbell curl|With palms forward bend elbows and lower bells slowly.|Avoid swinging.
Hammer curl|Keep palms facing each other. Curl bells toward shoulders and lower.|Keep wrists straight.
Incline dumbbell curl|Sit on an inclined bench with arms hanging. Curl and lower slowly.|Avoid forcing shoulders backward.
Cable curl|Face a low pulley. Curl the bar up and return under control.|Keep elbows by your sides.
Rope hammer curl|Hold a low rope with palms facing. Curl toward shoulders then lower.|Keep shoulders quiet.
Machine preacher curl|Align elbows with the pivot. Curl against the pad then slowly extend.|Never snap into lockout.
Concentration curl|Sit and brace upper arm against inner thigh. Curl one bell. Repeat both sides.|Keep elbow supported.
*Self-resisted curl|Resist one upward curl gently with the other hand. Switch sides.|Use smooth, modest pressure.
*Self-resisted hammer curl|Hold thumb up. Resist with opposite palm as you bend the elbow. Switch sides.|Avoid jerking.
#Triceps||
Rope pressdown|Face a high pulley. Straighten elbows with upper arms tucked and return.|Avoid rocking.
Cable bar pressdown|Press a high straight bar down to thighs and return slowly.|Keep wrists neutral.
Overhead rope extension|Face away from a cable with rope behind head. Extend elbows forward and up.|Keep ribs stacked.
Dumbbell kickback|Brace one hand on a bench. Hold upper arm by torso and straighten elbow. Switch sides.|Keep upper arm steady.
Machine triceps extension|Support upper arms on pad. Extend elbows and slowly return.|Align elbows with pivot.
Cross-body cable extension|Hold opposite high handle. Straighten elbow diagonally down. Repeat both sides.|Avoid twisting.
*Wall triceps extension|Lean forearms against a wall. Push through palms to straighten elbows.|Start close to wall.
*Close-grip wall push-up|Place hands shoulder width on wall. Lower with tucked elbows then press away.|Keep body straight.
#Quads|Glutes|Goblet squat,Barbell squat,Leg press,Bodyweight squat,Reverse lunge
Dumbbell front squat|Rest bells beside shoulders. Sit down between feet and stand.|Keep heels planted.
Hack squat machine|Set safety stops and brace against pad. Bend knees comfortably and stand.|Learn release controls before loading.
Dumbbell split squat|Stand staggered holding bells. Lower back knee and rise. Switch sides.|Keep front foot planted.
Dumbbell reverse lunge|Hold bells at sides. Step back and lower, then push through front foot. Alternate.|Keep feet hip width apart.
Low step-up|Use a low fixed platform. Step up through whole foot and lower slowly. Switch sides.|Avoid pushing off trailing foot.
*Split squat|Stand staggered. Lower rear knee and rise through front foot. Switch sides.|Use wall support as needed.
*Chair sit-to-stand|Use a firm chair against a wall. Stand fully then sit down slowly.|Avoid dropping onto the seat.
*Paused squat|Squat comfortably. Pause briefly at the bottom before standing.|Maintain heel contact.
*Lateral lunge|Step sideways, bend stepping knee and sit hips back. Return and alternate.|Keep knee tracking toes.
#Quads||
Leg extension|Align machine pivot with knee and pad above ankle. Straighten knees and lower.|Avoid kicking.
Single-leg extension|Set a light leg extension load. Extend one knee and lower. Switch sides.|Keep hips on seat.
#Hamstrings|Glutes|Dumbbell Romanian deadlift,Hip hinge,Barbell deadlift
Staggered Romanian deadlift|Hold bells and stagger feet. Push hips back over front foot then stand. Switch sides.|Keep weights close.
Cable pull-through|Face away from low rope. Hinge with rope between legs and stand tall.|Avoid leaning back.
*Single-leg hip hinge|Touch wall for balance. Hinge while trailing leg reaches back. Switch sides.|Keep hips square.
*Heel-dig bridge|Lie on back with heels farther out than a normal bridge. Dig heels down and lift hips.|Shorten range if cramping.
#Hamstrings||
Seated leg curl|Set thigh pad snugly. Draw heels under seat then return slowly.|Keep hips down.
Lying leg curl|Lie face down with pad above heels. Curl heels toward hips and lower.|Avoid arching back.
Standing leg curl|Set roller behind lower leg. Bend one knee against resistance. Switch sides.|Keep thighs aligned.
*Prone knee curl|Lie face down. Bend one knee toward glutes and lower slowly. Alternate.|Keep hips still.
*Bridge walkout|Start in a low bridge. Walk heels a short way out and back for one rep.|Stop if hips drop.
#Glutes||Glute bridge,Hip thrust
Dumbbell glute bridge|Lie down holding a padded bell across hips. Lift hips then lower slowly.|Keep ribs down.
Machine hip thrust|Secure hip pad per machine instructions. Drive hips up then lower.|Avoid back extension.
Cable kickback|Secure ankle cuff and hold frame. Extend leg slightly behind you. Switch sides.|Keep pelvis level.
Hip abduction machine|Sit against backrest. Press knees apart and return slowly.|Avoid bouncing pads.
*Single-leg bridge|Lie down with one foot planted. Lift hips level and lower. Switch sides.|Avoid rotating.
*Side-lying hip abduction|Lie on side. Lift straight top leg slightly and lower. Switch sides.|Keep toes facing forward.
*Clamshell|Lie on side with bent knees. Keep feet together and open top knee. Switch sides.|Avoid rolling back.
*Quadruped hip extension|On hands and knees raise one bent leg behind you. Switch sides.|Keep spine still.
#Calves||
Standing calf machine|Set pads and stops. Rise onto forefeet then lower slowly.|Avoid bouncing.
Seated calf raise|Set pad above knees. Raise heels and return to comfortable depth.|Keep forefeet supported.
Dumbbell calf raise|Hold bells at sides on flat ground. Rise onto toes then slowly lower.|Keep ankles upright.
*Calf raise|Use wall support. Rise onto balls of feet and lower smoothly.|Avoid rocking outward.
*Single-leg calf raise|Hold wall and lift one heel standing on one foot. Switch sides.|Use both legs if unsteady.
*Bent-knee calf raise|Hold wall with knees slightly bent. Lift heels and lower smoothly.|Keep knee angle steady.
#Core||Bird dog,Dead bug
Pallof press|Stand sideways to chest-high cable. Press handle forward without turning. Switch sides.|Keep resistance light.
Cable crunch|Kneel facing high rope. Bring ribs toward pelvis then return slowly.|Avoid pulling neck.
*Heel tap|Lie on back with knees over hips. Tap one heel down then alternate.|Shorten range if back arches.
*Reverse crunch|Lie on back with knees bent. Curl pelvis slightly toward ribs and lower.|Avoid swinging.
*Quadruped shoulder tap|On hands and knees tap opposite shoulder. Alternate.|Keep hips still.
*Modified curl-up|Lie with one knee bent. Lift head and shoulders slightly together then lower.|Avoid pulling on neck.
`;
const muscleMap={},writtenGuides=new Set();
{
 let primary,secondary;
 for(const row of movementGroups.trim().split('\n')){
  let [name,cue,warning]=row.split('|');
  if(name.startsWith('#')){
   primary=name.slice(1);secondary=cue?cue.split(','):[];
   for(const ex of warning.trim().split(',').filter(Boolean))muscleMap[ex]=[primary,...secondary];
   continue;
  }
  if(name.startsWith('*')){name=name.slice(1);homeMoves.add(name)}
  muscleMap[name]=[primary,...secondary];
  writtenGuides.add(name);
  exerciseLibrary[name]=['written',muscleMap[name].join(', '),cue,warning,[]];
 }
 for(const [name,[group]] of Object.entries(muscleMap)){
  const swaps=exerciseLibrary[name][4];
  for(const alt of Object.keys(muscleMap))if(alt!==name&&muscleMap[alt][0]===group&&!originalBarbellGuides.has(alt)&&!swaps.includes(alt))swaps.push(alt);
 }
}
// Program choices are implementation defaults, not experimentally established cutoffs.
// ACSM 41843416, volume 41343037, order 32077380, splits 38595233,
// periodization 35044672, variation 35438660, autoregulation 35038063.
const groups=['Chest','Back','Quads','Hamstrings','Glutes','Shoulders','Biceps','Triceps','Calves','Core'];
const splits=['Automatic','Full body','Upper / lower','Push / pull / legs','Specialization'];
const blocks=['Goal based','Hypertrophy','Strength','Alternating blocks'];
function programmingFields(){
 return '<details class="settings-group"><summary>Strength split, priority & training blocks</summary><div class="settings-body">'+
 field('Weekly split',select('split',splits))+field('Training emphasis',select('block',blocks))+
 '<p>Automatic uses full body for 1–3 days, upper / lower for 4, and push / pull / legs plus upper and lower for 5. Short weeks use full body if a split cannot fit. Specialization gives extra slots to your priority (back by default). Alternating blocks start with muscle growth and switch every four weeks. Choose 8+ weeks to train both.</p></div></details>';
}
function programOptions(d,sp){
 if(sp!=='Strength')return {};
 const split=splits.includes(d.split)?d.split:splits[0];
 return {program:3,split,priority:groups.includes(d.priority)?d.priority:split==='Specialization'?'Back':'Balanced',block:blocks.includes(d.block)?d.block:blocks[0]};
}
function emphasis(p,w){
 if(p.block==='Alternating blocks')return Math.floor(w/4)%2?'Strength':'Hypertrophy';
 if(p.block!=='Goal based')return p.block;
 return p.goal==='Build strength'?'Strength':p.goal==='Build muscle'?'Hypertrophy':'Foundation';
}
function splitFor(p){
 if(p.days===1||p.split==='Push / pull / legs'&&p.days<3)return 'Full body';
 if(p.split!=='Automatic'&&p.split!=='Specialization')return p.split;
 return p.days===5?'Push / pull / legs':p.days===4?'Upper / lower':'Full body';
}
const patterns={
 Full:['Quads','Chest','Back','Hamstrings','Shoulders','Glutes','Core','Calves','Biceps','Triceps'],
 Upper:['Chest','Back','Shoulders','Biceps','Triceps'],
 Lower:['Quads','Hamstrings','Glutes','Calves','Core'],
 Push:['Chest','Shoulders','Triceps'],Pull:['Back','Biceps'],Legs:['Quads','Hamstrings','Glutes','Calves','Core']
};
function strengthTargets(p,w){
 const base=p.level==='Beginner'?6:emphasis(p,w)==='Hypertrophy'?10:8;
 return Object.fromEntries(groups.map((g,i)=>{
  const target=(i<5?base:Math.ceil(base*.65))+(g===p.priority?(p.split==='Specialization'?4:2):0);
  return [g,(w+1)%4?target:Math.ceil(target/2)];
 }));
}
function countSets(total,name,n){
 (muscleMap[name]||[]).forEach((g,i)=>total[g]=(total[g]||0)+n*(i?.5:1));
}
const gymAnchors={Chest:'Dumbbell bench press',Quads:'Goblet squat',Back:'Seated cable row',Shoulders:'Dumbbell overhead press',Hamstrings:'Dumbbell Romanian deadlift',Glutes:'Hip thrust'};
const homeAnchors={Chest:'Incline push-up',Quads:'Bodyweight squat',Back:'Prone Y-T raise',Hamstrings:'Hip hinge',Glutes:'Glute bridge'};
const liftKeys={Chest:'bench',Quads:'squat',Hamstrings:'deadlift',Shoulders:'press'};
const weekCache=new WeakMap();
function strengthWeek(p,w){
 const key=[w,p.split,p.block,p.priority,p.environment,p.goal,p.days,p.duration,p.level,p.barbellLifts,s.profile.avoidMoves].join('|');
 if(weekCache.get(p)?.key===key)return weekCache.get(p).week;
 const split=splitFor(p),mode=emphasis(p,w),recovery=w%4===3,step=buildStep(w),cycle=step%3;
 const home=p.environment!=='Gym',novice=p.level==='Beginner',heavy=mode==='Strength';
 const targets=strengthTargets(p,w),planned={},sessions=[],used=new Set();
 const days=split==='Full body'?Array(p.days).fill('Full'):split==='Upper / lower'?
  ['Lower','Upper',p.days===3?'Full':'Lower','Upper','Full']:p.days===5?['Lower','Upper','Legs','Push','Pull']:['Push','Pull','Legs','Full'];
 const pool=Object.keys(muscleMap).filter(n=>!originalBarbellGuides.has(n)&&exerciseAvailable(n,p)&&
  (home||!homeMoves.has(n)||muscleMap[n][0]==='Core')&&n!=='Light cable row');
 for(let j=0;j<p.days;j++){
  const day=days[j],light=day==='Full'&&p.days>=4&&(split==='Full body'?j%2===1:j===4);
  const rest=heavy&&!light?120:90,reps=light?8:heavy?(novice?[8,7,6]:[6,5,5])[cycle]:mode==='Hypertrophy'?[8,10,12][cycle]:[8,9,10][cycle];
  const cap=light?3:p.duration<30?3:p.duration<45?4:6;
  const budget=Math.floor(((p.duration-5)*60+rest)/(reps*3+rest));
  let sets=light?1:novice||p.duration<45?2:3;
  while(sets>1&&budget<sets*Math.min(4,cap))sets--;
  const slots=Math.min(cap,Math.floor(budget/sets));
  if(recovery)sets=1;
  const order=light?['Core','Glutes','Back']:day==='Full'&&j===1&&novice&&!home?['Quads','Back','Shoulders','Hamstrings','Chest','Calves','Core','Biceps','Triceps','Glutes']:day==='Full'&&j%2?['Hamstrings','Back','Shoulders','Quads','Chest','Glutes','Core','Calves','Biceps','Triceps']:patterns[day];
  const priority=order.includes(p.priority)&&!light?p.priority:null;
  const exercises=[],seen=[];
  for(let i=0;i<slots;i++){
   const available=order.filter(g=>(!seen.includes(g)||(!light&&seen.filter(a=>a===g).length<2&&(planned[g]||0)<targets[g]))&&pool.some(n=>muscleMap[n][0]===g&&!exercises.includes(n)));
   if(!available.length)break;
   const score=g=>{
    const times=seen.filter(x=>x===g).length,rank=order.indexOf(g);
    const debt=(targets[g]-(planned[g]||0))/targets[g];
    return (priority===g&&!times?100:0)+(rank<3&&!times?12-rank:0)+debt*5-rank*.16-times*4+
     (priority===g&&times===1&&p.split==='Specialization'?6:0);
   };
   const g=available.sort((a,b)=>score(b)-score(a))[0];
   const lift=liftKeys[g],anchor=home?homeAnchors[g]:p.barbellLifts?.includes(lift)?barbellMoves[lift]:gymAnchors[g];
   const choices=pool.filter(n=>muscleMap[n][0]===g&&!exercises.includes(n));
   // Select compound movements before isolation on the first working set.
   if(!light&&!seen.includes(g)&&['Chest','Back','Quads','Hamstrings','Shoulders'].includes(g)&&!home){
    const compound=choices.filter(n=>muscleMap[n].length>1);
    if(compound.length)choices.splice(0,choices.length,...compound);
   }
   const fresh=choices.filter(n=>!used.has(n)&&n!==anchor);
   const list=fresh.length?fresh:choices;
   const stable=!light&&anchor&&!seen.includes(g)&&!used.has(anchor)&&(i===0||originalBarbellGuides.has(anchor)||novice&&i===1);
   const ex=day==='Full'&&j===1&&novice&&!home&&g==='Quads'&&!priority?'Leg press':stable?anchor:list[(step+j+i*2)%list.length];
   exercises.push(ex);used.add(ex);seen.push(g);countSets(planned,ex,sets);
  }
  const adjusted=preferredMoves(exercises,p);
  exercises.splice(0,exercises.length,...adjusted);
  const minutes=Math.ceil((300+exercises.length*sets*(reps*3+rest)-rest)/60);
  sessions.push({version:3,role:light?'technique':'strength',phase:trainingPhase(p,w),name:(light?'Light practice':day==='Full'?'Full body':day)+' · '+muscleMap[exercises[0]][0],minutes,exercises,sets,reps,rest,effort:recovery||light?5:novice?6:7,recovery,
   purpose:light?'Practice comfortably.':plainPhase(p,w)+'. Finish with several good reps left. For one-sided movements train both sides and rest longer as needed.',progression:planProgression(p,w)});
 }
 const finalSets={};
 for(const t of sessions)for(const ex of t.exercises)countSets(finalSets,ex,t.sets);
 const week={targets,planned:finalSets,sessions};
 weekCache.set(p,{key,week});return week;
}
function volumePanel(p){
 if(p.program!==3||p.sport!=='Strength')return '';
 const w=p.currentWeek,{targets,planned}=strengthWeek(p,w),logged={};
 for(const l of s.logs)if(l.planId===p.id&&l.planWeek===w&&l.sport==='Strength')for(const x of l.sets)countSets(logged,x.exercise,1);
 const rows=groups.slice().sort((a,b)=>Number(b===p.priority)-Number(a===p.priority)).map(g=>
  '<tr><th scope="row" style="text-align:left">'+(g===p.priority?'★ ':'')+g+'</th><td>'+targets[g]+'</td><td>'+(planned[g]||0)+'</td><td>'+(logged[g]||0)+'</td></tr>').join('');
 return '<p class="accent">'+splitFor(p)+(p.split==='Specialization'?' · Specialization':'')+' · '+plainPhase(p,w)+(groups.includes(p.priority)?' · '+p.priority+' first':'')+'</p>'+
 '<details><summary>Weekly muscle targets</summary><div style="overflow:auto"><table style="width:100%;text-align:center;font-size:.85rem;line-height:1.9"><thead><tr><th>Muscle</th><th>Aim</th><th>Plan</th><th>Done</th></tr></thead><tbody>'+rows+'</tbody></table></div>'+
 '<p class="small">Estimates count one set for the main muscle and half for assisting muscles. Done includes completed guided sessions in this plan. Targets guide selection. Short sessions or recovery can leave gaps. Skip catch-up sets.'+(p.environment!=='Gym'?' Floor drills offer limited resistance for the back.':'')+'</p>'+
 '<a href="https://pubmed.ncbi.nlm.nih.gov/41843416/" target="_blank" rel="noopener">ACSM resistance training review</a></details>';
}

const exercisePoses={"squat":[[60,16,60,32,60,66,73,47,64,37,60,89,60,110],[57,35,55,50,42,78,70,66,65,54,76,83,68,110]],"lunge":[[60,15,60,32,60,65,67,47,67,62,60,88,60,110],[60,38,60,50,59,79,68,65,68,80,86,83,86,110]],"hinge":[[62,16,62,32,62,65,66,48,66,66,62,90,62,110],[94,50,82,59,41,67,82,77,82,91,60,88,62,110]],"bench":[[25,62,42,65,78,68,42,37,42,16,99,83,99,110],[25,62,42,65,78,68,63,65,63,45,99,83,99,110]],"push":[[27,49,40,57,78,75,40,85,40,110,102,91,116,110],[27,76,40,81,78,94,57,85,40,110,102,102,116,110]],"incline":[[29,35,42,43,79,68,32,65,22,77,102,89,116,110],[24,59,38,65,79,83,51,63,22,77,102,98,116,110]],"row":[[38,24,38,40,40,79,66,50,97,56,75,83,106,100],[38,24,38,40,40,79,19,58,48,60,75,83,106,100]],"prone":[[23,75,40,85,75,93,24,91,11,95,99,96,117,98],[23,75,40,85,75,93,25,65,8,51,99,96,117,98]],"bridge":[[20,97,38,100,72,100,49,105,62,105,91,77,106,110],[20,97,38,100,72,72,49,105,62,105,91,77,106,110]],"thrust":[[20,55,36,60,70,90,47,74,58,87,91,76,106,110],[20,55,36,60,70,60,47,72,58,65,91,76,106,110]],"bird":[[25,55,42,65,79,66,41,87,41,110,78,90,104,110],[25,55,42,65,79,66,23,65,5,65,103,65,118,65]],"dead":[[20,100,38,100,76,100,39,72,39,49,78,70,103,70],[20,100,38,100,76,100,17,82,3,75,99,96,118,98]],"overhead":[[60,19,60,35,60,72,86,40,86,20,60,91,60,110],[60,19,60,35,60,72,76,19,76,3,60,91,60,110]],"pull":[[60,35,60,51,60,86,84,27,84,6,87,90,87,110],[60,35,60,51,60,86,87,66,87,39,87,90,87,110]],"legpress":[[24,55,38,65,55,91,52,76,57,87,83,69,97,50],[24,55,38,65,55,91,52,76,57,87,72,52,92,22]]};
let workoutDraft=null,guideMotion=false,exerciseSwap=false,restUntil=0,restInterval=null;const DRAFT_KEY='stride-summit-draft-v2';
function saveDraft(){try{storageWrite(DRAFT_KEY,workoutDraft?JSON.stringify({draft:workoutDraft,restUntil}):null);return true}catch(e){notify('Workout draft could not be saved. Keep this page open or save a partial session.');return false}}
function clearDraft(){workoutDraft=null;stopRest();saveDraft()}
function restoreDraft(){try{let o=JSON.parse(localStorage.getItem(DRAFT_KEY)||'null'),d=o?.draft,p=s.plans.find(x=>x.id===d?.id);if(!p||d.week!==p.currentWeek||!Number.isInteger(d.slot)||d.slot<0||d.slot>=p.days||doneSlots(p).has(d.slot)||s.logs.some(x=>x.id===d.sessionId))return;let t=d.target;if(!t||!Array.isArray(d.exercises)||!Array.isArray(t.exercises)||d.exercises.length!==t.exercises.length||d.exercises.length<1||d.exercises.length>6||t.exercises.some(x=>!Object.hasOwn(exerciseLibrary,x)||!exerciseAvailable(x,p))||d.exercises.some(x=>!Object.hasOwn(exerciseLibrary,x)||!exerciseAvailable(x,p))||!Number.isInteger(t.sets)||t.sets<1||t.sets>3||!Number.isInteger(t.reps)||t.reps<1||t.reps>20||![90,120].includes(t.rest)||!Number.isInteger(d.index)||d.index<0||d.index>d.exercises.length||!Number.isInteger(d.set)||d.set<0||d.set>=t.sets||!Number.isInteger(d.skipped)||d.skipped<0||!Array.isArray(d.records)||d.records.length+d.skipped!==d.index*t.sets+d.set||d.records.some(x=>!Object.hasOwn(exerciseLibrary,x.exercise)||!Number.isInteger(x.reps)||x.reps<1||x.reps>200||!Number.isFinite(x.load)||x.load<0||x.load>2000||!['lb','kg'].includes(x.unit)||![5,7,9,10].includes(x.rpe))||typeof d.sessionId!=='string'||!validRecordedDate(d.date))return;workoutDraft=d;restUntil=Number.isFinite(o.restUntil)?Math.min(o.restUntil,Date.now()+120000):0;if(restUntil>Date.now())restInterval=setInterval(restTick,250);else restUntil=0}catch(e){/* invalid draft is ignored */}}
function stopRest(){restUntil=0;if(restInterval!==null){clearInterval(restInterval);restInterval=null}}
function restTick(){let left=Math.max(0,Math.ceil((restUntil-Date.now())/1000));const el=$('rest-clock');if(el)el.textContent=left?Math.floor(left/60)+':'+String(left%60).padStart(2,'0'):'Ready when you are';if(!left){clearInterval(restInterval);restInterval=null}}
function beginRest(seconds){stopRest();restUntil=Date.now()+seconds*1000;restInterval=setInterval(restTick,250)}
function poseSVG(kind,animate=false){const [a,b]=exercisePoses[kind]||exercisePoses.squat;const edges=[[1,2],[1,3],[3,4],[2,5],[5,6]];const draw=(p,q,active)=>{let line=(i,j)=>{let vals=[p[i*2],p[i*2+1],p[j*2],p[j*2+1]],next=[q[i*2],q[i*2+1],q[j*2],q[j*2+1]];let attrs=['x1','y1','x2','y2'];return '<line '+attrs.map((k,i)=>k+'="'+vals[i]+'"').join(' ')+'>'+(active?attrs.map((k,i)=>'<animate attributeName="'+k+'" values="'+vals[i]+';'+next[i]+';'+vals[i]+'" dur="3s" repeatCount="indefinite"/>').join(''):'')+'</line>'};return '<g fill="none" stroke="#38a8ff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">'+edges.map(([i,j])=>line(i,j)).join('')+'<circle cx="'+p[0]+'" cy="'+p[1]+'" r="8" stroke="#f5f7fc" stroke-width="3">'+(active?'<animate attributeName="cx" values="'+p[0]+';'+q[0]+';'+p[0]+'" dur="3s" repeatCount="indefinite"/><animate attributeName="cy" values="'+p[1]+';'+q[1]+';'+p[1]+'" dur="3s" repeatCount="indefinite"/>':'')+'</circle></g>'};
 const equipment=kind==='bench'?'<path d="M12 76H83M25 76V110M75 76V110"/>':kind==='thrust'?'<path d="M7 69H42M10 69V110M40 69V110"/>':kind==='incline'?'<path d="M2 77H24V110"/>':kind==='legpress'?'<path d="M15 48L56 100H76M85 16L112 39"/>':'';
 const frame=(p,q,active)=>'<svg viewBox="0 0 126 120" role="img" aria-label="Simplified movement position"><g stroke="#596579" stroke-width="3" fill="none"><path d="M3 113H123"/>'+equipment+'</g>'+draw(p,q,active)+'</svg>';
 return '<div class="pose-grid"><div>'+frame(a,b,false)+'<span>Start</span></div><div>'+frame(b,a,false)+'<span>End</span></div></div>'+(animate?'<div class="motion-demo">'+frame(a,b,true)+'<span>Slow schematic movement</span></div>':'');
}
const aceDemos={'Push-up variation':'https://www.acefitness.org/resources/everyone/exercise-library/41/push-up/','Dumbbell bench press':'https://www.acefitness.org/resources/everyone/exercise-library/19/chest-press/','Bird dog':'https://www.acefitness.org/resources/everyone/exercise-library/14/bird-dog/','Glute bridge':'https://www.acefitness.org/resources/everyone/exercise-library/49/glute-bridge/'};
const demoPhotos={"Goblet squat":["assets/exercises/Goblet_Squat/0.jpg","assets/exercises/Goblet_Squat/1.jpg"],"Bodyweight squat":["assets/exercises/Bodyweight_Squat/0.jpg","assets/exercises/Bodyweight_Squat/1.jpg"],"Leg press":["assets/exercises/Leg_Press/0.jpg","assets/exercises/Leg_Press/1.jpg"],"Dumbbell bench press":["assets/exercises/Dumbbell_Bench_Press/0.jpg","assets/exercises/Dumbbell_Bench_Press/1.jpg"],"Push-up variation":["assets/exercises/Pushups/0.jpg","assets/exercises/Pushups/1.jpg"],"Incline push-up":["assets/exercises/Incline_Push-Up/0.jpg","assets/exercises/Incline_Push-Up/1.jpg"],"Seated cable row":["assets/exercises/Seated_Cable_Rows/0.jpg","assets/exercises/Seated_Cable_Rows/1.jpg"],"Light cable row":["assets/exercises/Seated_Cable_Rows/0.jpg","assets/exercises/Seated_Cable_Rows/1.jpg"],"Glute bridge":["assets/exercises/Butt_Lift_Bridge/0.jpg","assets/exercises/Butt_Lift_Bridge/1.jpg"],"Dead bug":["assets/exercises/Dead_Bug/0.jpg","assets/exercises/Dead_Bug/1.jpg"],"Dumbbell overhead press":["assets/exercises/Dumbbell_Shoulder_Press/0.jpg","assets/exercises/Dumbbell_Shoulder_Press/1.jpg"],"Lat pulldown":["assets/exercises/Wide-Grip_Lat_Pulldown/0.jpg","assets/exercises/Wide-Grip_Lat_Pulldown/1.jpg"],"Reverse lunge":["assets/repdb/bodyweight-reverse-lunge-start.webp","assets/repdb/bodyweight-reverse-lunge-peak.webp"],"Dumbbell Romanian deadlift":["assets/repdb/dumbbell-romanian-deadlift-start.webp","assets/repdb/dumbbell-romanian-deadlift-peak.webp"],"Hip hinge":["assets/repdb/bodyweight-good-morning-start.webp","assets/repdb/bodyweight-good-morning-peak.webp"],"Hip thrust":["assets/repdb/hip-thrust-start.webp","assets/repdb/hip-thrust-peak.webp"],"Bird dog":["assets/repdb/bird-dog-start.webp","assets/repdb/bird-dog-peak.webp"]};
function photoGuide(name){let p=demoPhotos[name];if(!p)return '';let illustrated=p[0].includes('/repdb/');return '<div class="demo-photo-grid">'+p.map((src,i)=>'<figure><img loading="lazy" decoding="async" src="'+src+'" alt="'+esc(name)+' demonstration position '+(i+1)+'" width="400" height="300"><figcaption>Position '+(i+1)+'</figcaption></figure>').join('')+'</div><p class="small">'+(illustrated?'Illustrations: <a href="https://repdb.co" target="_blank" rel="noopener noreferrer">Exercise data by RepDB (repdb.co)</a>. '+(name==='Hip hinge'?'Bodyweight good morning shown as a hip-hinge example; use the written hand-position cues. ':''):'Photographs: <a href="https://github.com/yuhonas/free-exercise-db" target="_blank" rel="noopener noreferrer">Free Exercise DB</a> (upstream public-domain declaration). ')+'Follow the written cues; image variants may differ slightly.</p>'}
function proneGuide(){const pose=(label,arms)=>'<figure><svg viewBox="0 0 160 150" role="img" aria-label="'+label+' arm position viewed from above"><rect x="10" y="10" width="140" height="130" rx="12" fill="#101114"/><circle cx="80" cy="40" r="12" fill="#9aa9ba"/><path d="M60 56 Q80 49 100 56 L93 102 67 102Z" fill="#38a8ff"/><path d="M72 100L64 133M88 100L96 133" stroke="#9aa9ba" stroke-width="9" stroke-linecap="round"/><path d="'+arms+'" stroke="#9aa9ba" stroke-width="9" stroke-linecap="round" fill="none"/></svg><figcaption>'+label+'</figcaption></figure>';return '<div class="demo-photo-grid prone-guide">'+pose('Y position','M62 61L39 38 24 20 M98 61L121 38 136 20')+pose('T position','M62 61L39 61 17 61 M98 61L121 61 143 61')+'</div><p class="small">Top-down illustration. Lie face down; raise arms just slightly from the floor without lifting your chest. Lower before changing position.</p>'}
function exerciseGuide(name,interactive=false){const g=exerciseLibrary[name];if(!g)return '';
 if(writtenGuides.has(name))return '<div class="technique"><div class="eyebrow">'+esc(g[1])+'</div><h3>How to perform</h3><p>'+esc(g[2])+'</p><h3>Watch out for</h3><p>'+esc(g[3])+'</p><p class="small">Use a comfortable range. Match reps on both sides for single-sided moves. Stop if painful.</p></div>';
 return '<div class="technique"><div class="eyebrow">MOVEMENT GUIDE</div>'+(name==='Prone Y-T raise'?proneGuide():photoGuide(name)+poseSVG(g[0],interactive&&guideMotion))+'<p class="small">'+(originalBarbellGuides.has(name)?'Original body-position schematic only; it does not show barbell setup. Get qualified instruction for equipment and technique.':'Simplified illustration; not a precise anatomy or equipment diagram.')+'</p>'+(interactive&&name!=='Prone Y-T raise'?button(guideMotion?'Stop animation':'Play movement','guideMotion'):'')+''+(aceDemos[name]?'<a class="secondary" href="'+aceDemos[name]+'" target="_blank" rel="noopener noreferrer">View ACE demonstration</a>':'')+'<h3>How to perform</h3><p>'+esc(g[2])+'</p><h3>Muscles trained</h3><p>'+esc(g[1])+'</p><h3>Watch out for</h3><p>'+esc(g[3])+'</p><a href="https://www.nasm.org/resource-center/exercise-library" target="_blank" rel="noopener noreferrer">Watch professional demonstrations (NASM exercise library)</a><p class="small">For dumbbell movements, see the <a href="https://www.acefitness.org/resources/everyone/exercise-library/equipment/dumbbells/" target="_blank" rel="noopener noreferrer">ACE exercise library</a>. Illustrations are learning aids; qualified coaching is recommended for unfamiliar equipment.</p></div>'}
function libraryView(){return '<div class="card"><h2>Exercise library</h2><p>Learn each movement before you train. Start with a comfortable range and light resistance.</p>'+groups.map(g=>'<details><summary>'+g+' · '+Object.keys(muscleMap).filter(n=>muscleMap[n][0]===g).length+'</summary>'+Object.keys(muscleMap).filter(n=>muscleMap[n][0]===g).map(n=>'<details><summary>'+esc(n)+'</summary>'+exerciseGuide(n)+'</details>').join('')+'</details>').join('')+'</div>'+sportGuide('Running')+sportGuide('Climbing')}
function sportGuide(which){return which==='Running'?'<div class="card"><h2>Running technique</h2><p>Begin with an easy walk. Keep posture relaxed, take comfortable steps and run at a pace you can sustain. Walk whenever needed; finish with an easy walk.</p><p>For treadmill sessions, learn the stop control before starting. Do not adjust settings while distracted.</p><a href="https://www.nhs.uk/better-health/get-active/get-running-with-couch-to-5k/couch-to-5k-running-plan/" target="_blank" rel="noopener noreferrer">NHS beginner running guide</a></div>':'<div class="card"><h2>Climbing technique</h2><p>Warm up on easy climbs. Look at the next foothold, place feet deliberately, use legs to move and rest between attempts. Choose familiar grades and stop when tired.</p><p>For rope climbing and falling technique, get qualified in-person instruction; this guide does not teach belaying or anchors.</p><a href="https://www.rei.com/learn/expert-advice/rock-climbing-how-to-cross-train.html" target="_blank" rel="noopener noreferrer">REI climbing training guide</a></div>'}
function prepareDraft(p,t){if(!workoutDraft||workoutDraft.id!==p.id||workoutDraft.week!==guided.week||workoutDraft.slot!==guided.slot){stopRest();workoutDraft={id:p.id,sessionId:uid(),date:today(),week:guided.week,slot:guided.slot,target:{...t},exercises:t.exercises.slice(),index:0,set:0,records:[],skipped:0};guideMotion=false;exerciseSwap=false;saveDraft()}return workoutDraft}
function guidedStrength(p,t){const d=prepareDraft(p,t),total=d.exercises.length*t.sets,finished=d.index>=d.exercises.length;
 const progress='<div class="card"><div class="row"><strong>'+d.records.length+' sets completed</strong><span class="small">'+total+' planned</span></div><div class="bar"><i style="width:'+Math.min(100,100*(d.records.length+d.skipped)/total)+'%"></i></div></div>';
 if(finished)return progress+'<div class="card"><h2 id="session-summary-title" tabindex="-1">Session summary</h2><p>'+d.records.length+' sets performed · '+d.skipped+' skipped.</p>'+d.records.map(x=>'<p>'+esc(x.exercise)+' · '+x.reps+' reps · '+x.load+' '+x.unit+'</p>').join('')+(d.records.length?button('Save completed workout','finishGuided','','btn full'):'<p>No sets were recorded. You can restart this workout when ready.</p>'+button('Restart this workout','restartSkippedStrength','','btn full'))+button('Return to plan','section','plan')+'</div>';
 const ex=d.exercises[d.index],previous=d.records.slice().reverse().find(x=>x.exercise===ex),suggest=previous?(p.program===3&&previous.rpe>=9?{load:Math.floor(previous.load*9)/10,unit:previous.unit,note:'Hard set. Rest longer, reduce the load or stop here.'}:{load:previous.load,unit:previous.unit,note:'Last completed set'}):suggestedLoad(ex,p);
 const prior=lastAttempts(ex,p)[0]?.sets[0];
 const repeatReps=prior&&p.program===3?Math.min(prior.reps,t.reps):t.reps;
 const choices=(exerciseLibrary[ex]?.[4]||[]).filter(n=>exerciseAvailable(n,p)&&!d.exercises.includes(n));
 return progress+'<div class="card hero"><div class="eyebrow">EXERCISE '+(d.index+1)+' OF '+d.exercises.length+' · SET '+(d.set+1)+' OF '+t.sets+'</div><h2 id="current-exercise" tabindex="-1">'+esc(ex)+'</h2><div class="grid"><div><span class="small">Target reps</span><div class="metric">'+t.reps+'</div></div><div><span class="small">Rest</span><div class="metric">'+t.rest+'s</div></div></div>'+('<details id="movement-guide"'+(guideMotion?' open':'')+'><summary>How to do this exercise</summary>'+exerciseGuide(ex,true)+'</details>')+(d.set===0&&choices.length?button('Swap exercise','exerciseSwap'):'')+(exerciseSwap&&d.set===0?swapPanel(ex,choices):'')+'</div>'+(restUntil?'<div class="card"><h2 id="rest-heading" tabindex="-1">Rest timer</h2><div class="metric" id="rest-clock" aria-live="off">'+Math.max(0,Math.ceil((restUntil-Date.now())/1000))+'s</div><p>Rest until ready. You can take longer.</p>'+button('Skip timer','skipRest')+'</div>':'')+'<div class="card"><form id="guided-set"><p class="small">'+(prior&&d.set===0?'Last session · '+prior.reps+' reps at '+prior.load+' '+esc(prior.unit)+'. ':'')+'Confirm actual reps and load. '+esc(suggest.note)+(plateau(ex,p)?' Same top set three times. Check recovery and technique before adding weight.':'')+'</p><div class="grid">'+nfield('Reps performed','reps',1,200,'1',previous?.reps??repeatReps)+nfield('Load (0 for bodyweight)','load',0,2000,'.1',suggest.load)+'</div>'+field('Unit',select('unit',['lb','kg'],suggest.unit))+field(d.set+1===t.sets?'How did this exercise feel?':'How did this set feel?','<select name="rpe" required><option value="">Choose effort</option>'+[ [5,'Easy'],[7,'Just right'],[9,'Too hard'],[10,'Maximum effort'] ].map(([v,label])=>'<option value="'+v+'" '+(previous?.rpe===v?'selected':'')+'>'+label+'</option>').join('')+'</select>')+'<button class="btn full">Complete set</button></form>'+button('Skip remaining sets of exercise','skipExercise')+' '+(d.records.length?button('Finish early','finishGuided'):'')+'</div>';
}
function abandonDraft(){if(workoutDraft?.records.length&&!confirm('Discard the saved unfinished workout? Choose Cancel to keep it.'))return false;clearDraft();guideMotion=false;exerciseSwap=false;return true}
function restartSkippedStrength(){
 const d=workoutDraft,p=s.plans.find(x=>x.id===guided?.id);
 if(!d||!p||p.sport!=='Strength'||d.id!==p.id||d.week!==p.currentWeek||d.week!==guided.week||d.slot!==guided.slot||doneSlots(p).has(d.slot)||d.records.length||d.index!==d.exercises.length)return;
 if(!confirm('Restart this skipped workout? No sets have been recorded.'))return;
 stopRest();guideMotion=false;exerciseSwap=false;
 workoutDraft={...d,sessionId:uid(),date:today(),index:0,set:0,records:[],skipped:0};
 saveDraft();render();focusWorkoutStep();notify('Workout restarted');
}
function finishStrength(){let d=workoutDraft,p=s.plans.find(x=>x.id===guided?.id);if(!d||!p||!d.records.length||p.currentWeek!==d.week||doneSlots(p).has(d.slot))return;let t=d.target,complete=d.records.length===t.sets*t.exercises.length&&d.skipped===0;if(!complete&&!confirm('Save the performed sets as a partial session? The planned workout will remain available.'))return;let l={id:d.sessionId,sport:'Strength',date:d.date,environment:p.environment,sets:d.records.slice(),notes:complete?'Guided workout':'Partial guided workout'};if(complete)Object.assign(l,{planId:p.id,planWeek:d.week,planSlot:d.slot});if(s.logs.some(x=>x.id===l.id))return;if(commit(()=>{if(complete)p.weeks[d.week].sessions[d.slot]=prescribedText(p,d.week,d.slot);s.logs.push(l)},complete?'Workout completed':'Partial workout saved')){clearDraft();guided=null;section='plan';move('Today')}}

function adaptiveSession(p,w,j){
 let t=prescription(p,w,j);
 const history=s.logs.filter(l=>l.sport===p.sport&&l.environment===p.environment&&l.date<=today()).slice().sort((a,b)=>b.date.localeCompare(a.date)||s.logs.indexOf(b)-s.logs.indexOf(a));
 const last=history[0],stale=last&&(new Date(today()+'T12:00:00')-new Date(last.date+'T12:00:00'))/86400000>=14;
 const low=lowRecovery(),hard=p.sport==='Strength'?last?.sets?.some(x=>x.rpe>=9):p.sport==='Running'?last?.rpe>=8:!!(last&&last.attempts>=5&&last.completed/last.attempts<.25);
 if(low||hard||stale){
  const before={...t};t={...t,effort:Math.min(t.effort,p.sport==='Strength'?5:4),adaptation:low?'Low recovery: choose rest or a lighter session.':stale?'Return after a break: rebuild gradually.':'Last session was hard; reduce demand.'};
  if(p.sport==='Strength'){t.sets=Math.max(1,t.sets-1);t.minutes=Math.min(t.minutes,Math.ceil((300+t.exercises.length*t.sets*t.reps*3+Math.max(0,t.exercises.length*t.sets-1)*t.rest)/60));}
  else{
   t.minutes=Math.max(10,Math.round(t.minutes*.8));
   if(p.sport==='Running'){
    t.role=p.level==='Beginner'||t.role==='walk'?'walk':'recovery';t.name=t.role==='walk'?'Easy walking recovery':'Easy recovery run / walk';t.intervals=null;t.runWalk=null;
    t.purpose='Recover with comfortable movement or take a rest day.';t.detail=t.role==='walk'?'Walk easily; no running required. Rest instead if needed.':'Keep a comfortable conversation, walk freely and stop if you feel unwell.';
   }else{
    t.role='recovery';t.name='Easy movement practice';t.purpose='Reduce demand and rest freely.';
    t.drills=[{...climbingSkills[0],workSeconds:60,restSeconds:180}];t.detail='Use familiar easy movement with generous rests. Rest instead if sore; no demanding attempts.';
   }
  }
  t.adaptation+=' '+(p.sport==='Strength'?'Sets per movement: '+before.sets+' → '+t.sets+'.':'Duration: '+before.minutes+' → '+t.minutes+' min.')+' Target effort: '+before.effort+' → '+t.effort+'/10.';
 }else if(p.sport==='Running'&&!t.recovery&&t.effort<=4&&w>0){
  const comparable=history.filter(l=>l.planId===p.id&&Number.isInteger(l.planWeek)&&Number.isInteger(l.planSlot)&&Date.parse(today()+'T12:00:00Z')-Date.parse(l.date+'T12:00:00Z')<=28*86400000&&prescription(p,l.planWeek,l.planSlot).role===t.role);
  if(comparable.length>=2&&comparable.slice(0,2).every(x=>x.rpe<=5&&x.minutes>=10)){
   const ceiling=Math.round(Math.max(comparable[0].minutes,comparable[1].minutes)*1.05);
   t.minutes=Math.max(10,Math.min(t.minutes,ceiling));t.adaptation='Recent sessions with this purpose were comfortable. The target stays within a gradual increase; repeat or shorten it whenever needed.';
  }
 }else if(p.sport==='Climbing'&&!t.recovery&&history.length>=2&&history.slice(0,2).every(x=>x.attempts>=4&&x.completed/x.attempts>=.75)){
  t.detail+=' If recovered, refine one movement on a familiar climb; keep grade and volume stable.';t.adaptation='Recent climbs were consistent; optional technique refinement.';
 }
 return t;
}
const ENDURANCE_KEY='stride-endurance-timer-v1';let enduranceTimer=null,enduranceInterval=null,enduranceStopPending=false;
function timerElapsed(t=enduranceTimer){return t?Math.max(0,t.elapsed+(t.started?Date.now()-t.started:0)):0}
function storeEndurance(){try{storageWrite(ENDURANCE_KEY,enduranceTimer?JSON.stringify(enduranceTimer):null)}catch(e){notify('Timer cannot be saved on this device.')}}
function clearEndurance(){enduranceTimer=null;if(enduranceInterval!==null)clearInterval(enduranceInterval);enduranceInterval=null;storeEndurance()}
function loadEndurance(){try{let t=JSON.parse(localStorage.getItem(ENDURANCE_KEY)||'null'),p=s.plans.find(x=>x.id===t?.id);if(p&&p.sport!=='Strength'&&t.week===p.currentWeek&&Number.isInteger(t.slot)&&t.slot>=0&&t.slot<p.days&&!doneSlots(p).has(t.slot)&&Number.isFinite(t.elapsed)&&t.elapsed>=0&&t.elapsed<=86400000&&(t.started===null||Number.isFinite(t.started)&&t.started<=Date.now())&&Number.isFinite(t.targetMinutes)&&t.targetMinutes>=10&&t.targetMinutes<=120){enduranceTimer=t;if(t.started)enduranceInterval=setInterval(tickEndurance,500)}}catch(e){}}
function timerLabel(ms){let n=Math.floor(ms/1000);return Math.floor(n/60)+':'+String(n%60).padStart(2,'0')}

function legacyEnduranceBlocks(p,t){const total=t.minutes*60,warm=Math.min(300,Math.floor(total/4)),cool=Math.min(300,Math.floor(total/4)),main=total-warm-cool,blocks=[],add=(name,seconds,cue)=>{if(seconds>0)blocks.push({name,seconds,cue})};add('Warm up',warm,p.sport==='Running'?'Walk briskly, then ease into a comfortable pace.':'Mobilize shoulders and hips; begin on familiar easy climbs.');
 if(p.sport==='Running'){if(t.name==='Controlled intervals'){let work=p.goal==='10K'?120:60,rest=p.goal==='10K'?180:120,left=main;while(left>0){let a=Math.min(work,left);add('Controlled effort',a,'Run steadily, not a sprint; keep your shoulders relaxed.');left-=a;let b=Math.min(rest,left);add('Easy recovery',b,'Walk or jog easily until breathing settles.');left-=b}}else if(t.name==='Easy walking recovery'||p.level==='Beginner'&&t.name==='Easy recovery run / walk'){add('Comfortable walk',main,'Walk easily; no running required. Rest instead if needed.')}else{let left=main;while(left>0){let a=Math.min(p.level==='Beginner'?60:240,left);add(p.level==='Beginner'?'Easy jog or walk':'Conversational run / walk',a,'Use short relaxed steps. Slow down or walk to maintain a comfortable conversation.');left-=a;let b=Math.min(p.level==='Beginner'?90:60,left);add(p.level==='Beginner'?'Walking recovery':'Easy check-in',b,'Walk and let breathing settle; take longer if needed.');left-=b}}}
 else{let left=main,drills=[['Quiet feet','Choose a familiar easy climb. Look at each foothold and place your foot deliberately.'],['Weight shift','Move hips toward the supporting foot and push with legs; keep grip relaxed.'],['Easy movement','Practice smooth movement on familiar climbs. No forced grade or repeated maximal attempts.']];let i=0;while(left>0){let a=Math.min(180,left),dr=drills[i++%drills.length];add(dr[0],a,dr[1]+' One easy attempt is enough; rest during the block as needed. Never rush a climb or descent to match the timer. Use a qualified belayer or supervised facility when required.');left-=a;let b=Math.min(120,left);add('Rest on the ground',b,'Rest, shake out arms, and check your next route. Extend rest whenever needed.');left-=b}}
 add('Cool down',cool,p.sport==='Running'?'Walk easily and allow breathing to settle.':'Finish with very easy movement or rest; check for discomfort.');return blocks}
function enduranceBlocks(p,t){
 if(t.version!==2)return legacyEnduranceBlocks(p,t);
 const total=t.minutes*60,warm=Math.min(300,Math.floor(total/4)),cool=warm,blocks=[];
 let left=total-warm-cool;
 const add=(name,seconds,cue)=>{if(seconds>0)blocks.push({name,seconds,cue})};
 const take=(name,seconds,cue)=>{const n=Math.min(seconds,left);add(name,n,cue);left-=n};
 add('Warm up',warm,p.sport==='Running'?'Walk briskly and ease into a comfortable pace.':'Mobilize gently and begin with familiar, easy movement.');
 if(p.sport==='Running'){
  const easy='Keep a comfortable conversation. Slow down or walk whenever needed; this is not a pace test.';
  if(t.role==='walk')take('Comfortable walk',left,'Walk easily or rest instead. No running required.');
  else if(t.intervals){
   for(let i=0;i<t.intervals.repeats&&left>=t.intervals.workSeconds+t.intervals.recoverySeconds;i++){
    take(t.intervals.workLabel,t.intervals.workSeconds,t.intervals.workCue);
    take('Easy recovery',t.intervals.recoverySeconds,'Walk or jog easily until breathing settles. Extend recovery if needed.');
   }
   take('Easy finish',left,easy);
  }else if(t.runWalk){while(left>0){take(t.role==='skill'?'Relaxed running rhythm':'Easy jog or walk',t.runWalk.runSeconds,easy);take('Walking recovery',t.runWalk.walkSeconds,'Walk comfortably and let your breathing settle. Keep walking if you need more recovery.')}}
  else take(t.role==='long'?'Long easy endurance':t.role==='skill'?'Relaxed rhythm practice':t.role==='recovery'?'Recovery pace':'Conversational running',left,easy);
 }else{
  const caution=' One comfortable attempt is enough. Rest within the block as needed; never rush a climb or descent for the timer. Use a supervised facility or qualified belayer when required.';
  let i=0;while(left>0){const drill=t.drills[i++%t.drills.length];take(drill.name,drill.workSeconds,drill.cue+caution);take('Rest on the ground',drill.restSeconds,'Rest fully and review the next movement. Extend the rest or stop if needed.');}
 }
 add('Cool down',cool,p.sport==='Running'?'Walk easily and allow breathing to settle.':'Finish with comfortable movement or rest; check for discomfort.');
 return blocks;
}
function currentBlock(blocks,ms){let sec=Math.max(0,ms/1000),end=0;for(let i=0;i<blocks.length;i++){end+=blocks[i].seconds;if(sec<end)return {...blocks[i],index:i,left:Math.ceil(end-sec),next:blocks[i+1]?.name||'Finish at your pace'}}return {name:'Target reached',cue:'Cool down if needed and confirm only the work you actually completed.',index:blocks.length,left:0,next:'Save your actual results'}}
function matchingTimer(){return enduranceTimer&&guided&&enduranceTimer.id===guided.id&&enduranceTimer.week===guided.week&&enduranceTimer.slot===guided.slot}
function tickEndurance(){
 const ms=Math.min(timerElapsed(),86400000);
 if(ms>=86400000&&enduranceTimer?.started&&!enduranceStopPending){
  enduranceStopPending=true;const timer=enduranceTimer;
  withLocalMutation(()=>{
   if(enduranceTimer!==timer||!enduranceTimer.started)return;
   enduranceTimer.elapsed=86400000;enduranceTimer.started=null;storeEndurance();
   clearInterval(enduranceInterval);enduranceInterval=null;
   if(tab==='Train'&&section==='guided'&&matchingTimer())render();
  }).finally(()=>{enduranceStopPending=false});
 }
 if(tab!=='Train'||section!=='guided'||!matchingTimer())return;
 const el=$('endurance-clock'),stage=$('endurance-stage'),cue=$('endurance-cue'),remaining=$('endurance-left'),next=$('endurance-next'),p=s.plans.find(x=>x.id===guided.id);
 if(!p)return;
 const t=enduranceTimer.target||{...adaptiveSession(p,guided.week,guided.slot),minutes:enduranceTimer.targetMinutes},blocks=enduranceBlocks(p,t),b=currentBlock(blocks,ms);
 if(el)el.textContent=timerLabel(ms);if(stage)stage.textContent=b.name;if(cue)cue.textContent=b.cue;if(remaining)remaining.textContent=timerLabel(b.left*1000);if(next)next.textContent='Next: '+b.next;
}
function timedSessionCard(p,t){let match=matchingTimer(),target=match?(enduranceTimer.target||{...t,minutes:enduranceTimer.targetMinutes}):t,blocks=enduranceBlocks(p,target),b=currentBlock(blocks,match?timerElapsed():0);return '<div class="card"><div class="eyebrow">GUIDED '+esc(p.sport.toUpperCase())+'</div><h2 id="endurance-stage">'+esc(b.name)+'</h2><div class="metric" id="endurance-left">'+timerLabel(b.left*1000)+'</div><p id="endurance-cue">'+esc(b.cue)+'</p><p id="endurance-next" class="small">Next: '+esc(b.next)+'</p><p class="small">Elapsed <span id="endurance-clock">'+timerLabel(match?timerElapsed():0)+'</span> · Target '+target.minutes+' min</p>'+(match&&timerElapsed()>=86400000?'<p class="notice">Timer stopped at 24 hours. Save your actual results or reset the timer.</p>':button(match&&enduranceTimer.started?'Pause timer':match?'Resume timer':'Start timer','enduranceToggle',p.id,'btn full'))+(match?button('Use elapsed time','enduranceUse')+button('Reset timer','enduranceReset'):'')+'<details><summary>Session blocks</summary><ol>'+blocks.map(x=>'<li>'+esc(x.name)+' · '+timerLabel(x.seconds*1000)+'</li>').join('')+'</ol></details><p class="small">The timer guides your practice; take extra breaks or stop whenever needed. Confirm actual results when finished.</p></div>'}
function sessionPrescription(p,w,j){
 if(p.sport==='Strength'&&workoutDraft?.id===p.id&&workoutDraft.week===w&&workoutDraft.slot===j)return workoutDraft.target;
 if(p.sport!=='Strength'&&enduranceTimer?.id===p.id&&enduranceTimer.week===w&&enduranceTimer.slot===j)return enduranceTimer.target||{...adaptiveSession(p,w,j),minutes:enduranceTimer.targetMinutes};
 return adaptiveSession(p,w,j);
}
function guidedView(){
 const p=s.plans.find(x=>x.id===guided?.id);
 if(!p||guided.week!==p.currentWeek||doneSlots(p).has(guided.slot)){guided=null;section='plan';return planView()}
 const t=sessionPrescription(p,guided.week,guided.slot);
 const start='<div class="card hero"><div class="eyebrow">GUIDED SESSION · WEEK '+(guided.week+1)+' · '+(guided.slot+1)+'/'+p.days+'</div><h2>'+esc(t.name)+'</h2><p>'+esc(p.environment)+' · '+t.minutes+' min · '+(t.phase|| (t.recovery?'Recovery week':'Training week'))+'</p><p>Warm up first. Adjust or stop if you have pain, dizziness or unusual fatigue. Record only what you actually complete.</p>'+(t.purpose?'<p>'+esc(t.purpose)+'</p>':'')+(t.progression?'<details><summary>How this session progresses</summary><p>'+esc(t.progression)+'</p></details>':'')+(lowRecovery()?'<p class="notice">Low recovery: consider resting instead.</p>':'')+'</div>';
 const common=field('Date',input('date','date','required max="'+today()+'" value="'+today()+'"'))+field('Setting',select('environment',envs[p.sport],p.environment));
 let body='';
 if(p.sport==='Strength')return '<p class="small">'+esc(t.name)+' · '+t.minutes+' min · Warm up first. Stop for pain, dizziness or unusual fatigue.</p>'+(t.adaptation?'<p class="notice">'+esc(t.adaptation)+'</p>':'')+guidedStrength(p,t)+explainTraining(p,t);
 if(false){
  body='<div id="sets">'+t.exercises.flatMap(ex=>Array.from({length:t.sets},()=>({ex,...suggestedLoad(ex,p)}))).map((x,i)=>setFields(i,{exercise:x.ex,reps:t.reps,load:x.load,unit:x.unit,rpe:t.effort,note:x.note})).join('')+'</div><p class="small">Target: '+t.reps+' reps; rest about '+t.rest+' seconds between sets. Edit reps, load and effort to match actual performance. Remove unperformed sets.</p>'+button('+ Add another set','addSet');
 }else if(p.sport==='Running'){
  body='<p>'+esc(t.detail)+'</p><p>Target: '+t.minutes+' min, RPE '+t.effort+'/10. Enter your actual distance and duration.</p>'+nfield('Actual distance','distance',.01,500,'.01')+field('Distance unit',select('unit',['mi','km']))+nfield('Actual duration (minutes)','minutes',.1,1440,'.1',t.minutes)+nfield('Incline (%)','incline',-30,40,'.1',0)+nfield('Elevation gain (m)','elevation',0,15000,'1',0)+nfield('Actual effort (RPE 1–10)','rpe',1,10,'1',t.effort);
 }else{
  body='<p>'+esc(t.detail)+'</p><p>Target: '+t.minutes+' min, comfortable intensity. Use the grade appropriate to your current ability; no mandatory grade target.</p>'+field('Grading system',select('system',['V-scale','Font','YDS','French','Other'],p.environment.includes('bouldering')?'V-scale':'YDS'))+field('Actual grade',input('grade','text','required maxlength="20" placeholder="V3 / 5.10a"'))+nfield('Actual attempts','attempts',1,300)+nfield('Actual completions','completed',0,300,'1',0)+field('Project name',input('project','text','maxlength="80"'))+nfield('Actual duration (minutes)','minutes',1,720,'1',t.minutes);
 }
 return start+(t.adaptation?'<p class="notice">'+esc(t.adaptation)+'</p>':'')+timedSessionCard(p,t)+sportGuide(p.sport)+'<div class="card"><form id="log">'+common+body+field('Session notes','<textarea name="notes" maxlength="500" rows="2"></textarea>')+'<button class="btn full">Finish & save completed workout</button></form></div>';
}

function todayMeals(){let d=s.mealPlan.find(x=>x.day===currentMealDay());if(!d)return '';return d.recipes.map((id,j)=>{let r=eligible().find(x=>x.id===id);return r?'<div class="item"><span class="small">'+['Breakfast','Lunch','Dinner'][j]+'</span><br><strong>'+esc(r.name)+'</strong></div>':''}).join('')}

function dateKey(d){return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
function dayDifference(a,b){return Math.round((Date.parse(a+'T12:00:00Z')-Date.parse(b+'T12:00:00Z'))/86400000)}
function datePlus(date,days){let d=new Date(date+'T12:00:00');d.setDate(d.getDate()+days);return dateKey(d)}
function weekdayLabel(date){return weekDays[(new Date(date+'T12:00:00').getDay()+6)%7]}
function validStartDate(date){return isCalendarDate(date)&&date>=today()&&dayDifference(date,today())<=365}
function startDateField(){return field('Program start date',input('startDate','date','required min="'+today()+'" max="'+datePlus(today(),365)+'" value="'+today()+'"'))+'<p class="small">Your first seven-day training cycle starts on this date. Existing programs in other sports keep their coordinated calendar.</p>'}
function preferredRestFields(){
 const days=s.profile.preferredRestDays||[];
 return '<details class="settings-group" id="preferred-rest-days"><summary>Optional preferred rest days</summary><div class="settings-body"><p class="small">Choose weekdays you need free. The planner will keep them open and defer sessions rather than stack missed work. Leave all unchecked for flexible scheduling.</p><input type="hidden" name="restPreferences" value="1">'+weekDays.map((day,i)=>'<label class="field"><span>'+day+'</span><input type="checkbox" name="rest_'+i+'" value="yes" '+(days.includes(i)?'checked':'')+'></label>').join('')+'</div></details>';
}
function readRestPreferences(d){return d.restPreferences==='1'?weekDays.map((_,i)=>i).filter(i=>d['rest_'+i]==='yes'):s.profile.preferredRestDays||[]}
function setTrainingAnchor(startDate,replacingSports){if(coordinatedPlans().every(p=>replacingSports.includes(p.sport))){s.profile.trainingWeekStart=startDate;delete s.profile.calendarMoves}}
function weekDates(){
 const anchor=s.profile.trainingWeekStart;
 if(isCalendarDate(anchor)){const elapsed=dayDifference(today(),anchor),first=datePlus(anchor,Math.max(0,Math.floor(elapsed/7))*7);return Array.from({length:7},(_,i)=>datePlus(first,i))}
 let d=new Date();d.setHours(12,0,0,0);d.setDate(d.getDate()-(d.getDay()+6)%7);return Array.from({length:7},(_,i)=>{let x=new Date(d);x.setDate(x.getDate()+i);return dateKey(x)})
}
function canReanchorWeek(){return coordinatedPlans().length>0&&!workoutDraft&&!enduranceTimer&&coordinatedPlans().every(p=>!p.startsOn||p.startsOn<=today())}
function missedWorkoutProposal(c=calendarEntries()){
 const ti=c.dates.indexOf(today()),items=c.items.map(x=>({...x})),proposals=[];
 if(ti<0||workoutDraft||enduranceTimer)return {proposals,remaining:0};
 const missed=items.filter(x=>!x.done&&x.day>=0&&x.day<ti).sort((a,b)=>a.day-b.day||a.slot-b.slot);
 for(const x of missed){const from=x.day,available=c.dates.findIndex((date,i)=>i>=ti&&!(i===ti&&(lowRecovery()||s.logs.some(l=>l.date===date)))&&!calendarPlacementReason(x,i,items,c.dates));if(available<0)continue;x.day=available;proposals.push({key:x.key,sport:x.p.sport,from:c.dates[from],to:c.dates[available]})}
 return {proposals,remaining:missed.length-proposals.length,items};
}
function rescheduleControl(){const r=missedWorkoutProposal();return r.proposals.length?'<div class="notice"><p>'+r.proposals.map(p=>esc(p.sport+': '+weekdayLabel(p.from)+' → '+weekdayLabel(p.to))).join(' · ')+'</p>'+(r.remaining?'<p class="small">'+r.remaining+' missed session(s) have no safe open day; do not cram them in.</p>':'')+button('Apply missed-workout adjustment','rescheduleMissed')+'</div>':r.remaining?'<p class="small">No open training day for '+r.remaining+' missed session(s). Keep your recovery days; advance or repeat when ready.</p>':''}
function reanchorControl(){return canReanchorWeek()&&weekDates()[0]!==today()?'<p class="small">Start a fresh seven-day training cycle today. Completed workouts stay saved.</p>'+button('Start training week today','reanchorWeek'):''}
function coordinatedPlans(){return sports.map(sp=>s.plans.filter(p=>p.sport===sp).at(-1)).filter(Boolean)}
function calendarRun(x){return x.p.sport==='Running'&&prescription(x.p,x.p.currentWeek,x.slot).role!=='walk'}
function calendarPlacementReason(x,day,items,dates){
 if(!Number.isInteger(day)||day<0||day>6)return 'Choose a day in this week.';
 if(x.p.startsOn&&dates[day]<x.p.startsOn)return 'This program has not started on that date.';
 if((s.profile.preferredRestDays||[]).includes((new Date(dates[day]+'T12:00:00').getDay()+6)%7))return 'This is one of your preferred rest days.';
 const others=items.filter(y=>y.key!==x.key&&y.day>=0);
 if(others.some(y=>y.day===day))return 'That day already has a workout.';
 if(new Set(others.map(y=>y.day)).size>=6)return 'Leave at least one recovery day each week.';
 if(calendarRun(x)){
  if(others.some(y=>calendarRun(y)&&(x.p.level==='Beginner'||y.p.level==='Beginner')&&Math.abs(y.day-day)<=1))return 'Leave a rest or walking day between beginner runs.';
  const date=Date.parse(dates[day]+'T12:00:00Z');
  if(s.logs.some(l=>{
   if(l.sport!=='Running'||Math.abs(Date.parse(l.date+'T12:00:00Z')-date)>86400000)return false;
   const plan=s.plans.find(p=>p.id===l.planId);
   if(plan&&Number.isInteger(l.planWeek)&&Number.isInteger(l.planSlot)&&prescription(plan,l.planWeek,l.planSlot).role==='walk')return false;
   return x.p.level==='Beginner'||plan?.level==='Beginner';
  }))return 'Leave a rest or walking day after the recorded run.';
 }
 return '';
}
function calendarEntries(){const dates=weekDates(),plans=coordinatedPlans(),items=[],occupied=new Set(),moves=s.profile.calendarMoves||[];
 for(let slot=0;slot<5;slot++)for(const p of plans){if(slot>=p.days)continue;let log=s.logs.find(l=>l.planId===p.id&&l.planWeek===p.currentWeek&&l.planSlot===slot),key=p.id+':'+p.currentWeek+':'+slot,day=log?dates.indexOf(log.date):-1;items.push({key,p,slot,done:!!log,day,log});if(day>=0)occupied.add(day)}
 for(const x of items.filter(x=>!x.done)){const m=moves.find(m=>m.key===x.key&&m.week===dates[0]);if(m&&!calendarPlacementReason(x,m.day,items,dates)){x.day=m.day;occupied.add(m.day)}}
 const target=items.length>=6?[0,1,2,3,4,5,6]:(scheduleDays[items.length]||[0,2,4,6]),order=[...target,...[0,1,2,3,4,5,6].filter(x=>!target.includes(x))];
 // Allocate the runs that need spacing before flexible walks/other sports.
 const pending=items.filter(x=>!x.done&&x.day<0).sort((a,b)=>Number(b.p.level==='Beginner'&&calendarRun(b))-Number(a.p.level==='Beginner'&&calendarRun(a)));
 for(const x of pending){const day=order.find(d=>!calendarPlacementReason(x,d,items,dates));if(day===undefined){x.deferredReason='Recovery spacing or weekly availability';continue}x.day=day;occupied.add(day)}
 return {dates,items,plans};
}
let movingSession='';
function calendarView(showHero=true,showCalendar=true){const c=calendarEntries(),ti=c.dates.indexOf(today()),pending=c.items.filter(x=>!x.done).sort((a,b)=>(a.day<0?8:a.day)-(b.day<0?8:b.day)),due=pending.find(x=>x.day>=0&&x.day<=ti),next=due||pending.find(x=>x.day>=0),done=c.items.filter(x=>x.done).length,blocked=c.items.filter(x=>!x.done&&x.day<0);let hero='';
 if(next){let t=adaptiveSession(next.p,next.p.currentWeek,next.slot);hero='<div class="card hero"><div class="eyebrow">'+(due?(next.day===ti?'TODAY’S NEXT ACTION':'FLEXIBLE NEXT SESSION'):'UPCOMING SESSION')+'</div><h2>'+esc(next.p.sport+' · '+t.name)+'</h2><p>'+esc(weekdayLabel(c.dates[next.day]))+' · '+t.minutes+' min'+(t.exercises?' · '+t.sets+' sets per movement':'')+'</p>'+(due&&next.day<ti?'<p>Originally planned earlier this week. Move it or rest if needed; no need to catch up all at once.</p>':!due?'<p>Today can be a recovery day.</p>':'')+(t.adaptation?'<p class="notice">'+esc(t.adaptation)+'</p>':'')+(next.p.startsOn&&next.p.startsOn>today()?'<p>Program starts '+esc(next.p.startsOn)+'.</p>':button(due?'Start next workout':'Start when ready','calendarStart',next.key,'btn full'))+'</div>'}else hero='<div class="card hero"><h2>'+(!pending.length?'Program week complete':'Recovery day')+'</h2><p>Review your programs before advancing.</p>'+button('Review programs','tab','Train')+'</div>';
 if(!showCalendar)return showHero?hero:'';
 return (showHero?hero:'')+'<div class="card"><div class="row"><h2>Your weekly calendar</h2><span class="small">'+done+'/'+c.items.length+' complete</span></div><p>'+c.dates[0].slice(5)+' – '+c.dates[6].slice(5)+' · One coordinated schedule across sports.</p>'+c.dates.map((d,i)=>{let entries=c.items.filter(x=>x.day===i);return '<div class="calendar-day'+(d===today()?' is-today':'')+'"><div class="calendar-date"><strong>'+weekdayLabel(d)+'</strong><span class="small">'+d.slice(5)+'</span></div><div class="calendar-workouts">'+(entries.length?entries.map(x=>'<div class="calendar-session"><strong>'+esc(x.p.sport)+'</strong><span class="small">'+esc(sessionPrescription(x.p,x.p.currentWeek,x.slot).name)+' · '+(x.done?'Completed':sessionPrescription(x.p,x.p.currentWeek,x.slot).minutes+' min')+'</span>'+(!x.done?'<div class="calendar-actions">'+(x.p.startsOn&&x.p.startsOn>today()?'':button('Start','calendarStart',x.key))+button('Move','calendarMove',x.key)+'</div>':'')+(movingSession===x.key?'<div class="chips">'+c.dates.map((dt,j)=>calendarPlacementReason(x,j,c.items,c.dates)?'':button(weekdayLabel(dt),'calendarPlace',x.key+'|'+j,'chip')).join('')+'</div>':'')+'</div>').join(''):'<span class="small">Rest / flexible day</span>')+'</div></div>'}).join('')+(blocked.length?'<div class="notice"><p>'+blocked.length+' session(s) deferred for recovery spacing or weekly availability. Review frequency; nothing is marked complete.</p>'+blocked.map(x=>'<div class="row"><span>'+esc(x.p.sport+' · '+sessionPrescription(x.p,x.p.currentWeek,x.slot).name)+'</span>'+button('Review plan','start',x.p.sport)+'</div>').join('')+'</div>':'')+c.items.filter(x=>x.done&&x.day<0).map(x=>'<p class="small">'+esc(x.p.sport)+' session '+(x.slot+1)+' completed earlier ('+esc(x.log.date)+').</p>').join('')+'</div>'}
function resumeCards(){let out='';if(workoutDraft&&s.plans.some(x=>x.id===workoutDraft.id&&x.currentWeek===workoutDraft.week&&!doneSlots(x).has(workoutDraft.slot)))out+='<div class="card"><h2>Continue your workout</h2>'+button('Resume workout','resumeDraft','','btn full')+'</div>';if(enduranceTimer&&s.plans.some(x=>x.id===enduranceTimer.id&&x.currentWeek===enduranceTimer.week&&!doneSlots(x).has(enduranceTimer.slot)))out+='<div class="card"><h2>Continue timed session</h2>'+button('Resume timed workout','enduranceResume','','btn full')+'</div>';return out}
function recapView(){const d=weekDates(),prev=new Date(d[0]+'T12:00:00');prev.setDate(prev.getDate()-7);const start=dateKey(prev),cur=s.logs.filter(l=>l.date>=d[0]&&l.date<=today()),prior=s.logs.filter(l=>l.date>=start&&l.date<d[0]);let run=a=>a.filter(l=>l.sport==='Running').reduce((n,l)=>n+l.distance*(l.unit==='km'?.621371:1),0),sets=a=>a.filter(l=>l.sport==='Strength').reduce((n,l)=>n+l.sets.length,0),climb=a=>a.filter(l=>l.sport==='Climbing').reduce((n,l)=>n+l.completed,0);const row=(name,a,b,unit)=>'<div class="row item"><span>'+name+'</span><strong>'+fmt(a)+' '+unit+'</strong><span class="small">'+(prior.length?'Last week: '+fmt(b):'Baseline')+'</span></div>';return '<div class="card"><div class="eyebrow">WEEKLY RECAP</div><h2>'+cur.length+' sessions completed</h2><p>'+new Set(cur.map(l=>l.date)).size+' active '+(new Set(cur.map(l=>l.date)).size===1?'day':'days')+' · '+(prior.length?prior.length+' sessions last week':'Build a baseline this week')+'</p>'+row('Strength',sets(cur),sets(prior),'sets')+row('Running',run(cur),run(prior),'mi')+row('Climbing',climb(cur),climb(prior),'sends')+'<p class="small">Activity volume, not a claim of fitness improvement. See comparable exercise and pace trends below.</p><h3>What changes next</h3>'+coordinatedPlans().map(p=>{let j=nextSlot(p),w=p.currentWeek;if(j===undefined&&doneSlots(p).size===p.days&&w<p.weeks.length-1){w++;j=0}if(j===undefined)return '<p>'+esc(p.sport)+': '+(doneSlots(p).size===p.days?'program finished. Review before starting another.':'review deferred workouts and recovery spacing in My Plan.')+'</p>';let t=adaptiveSession(p,w,j);return '<p><strong>'+esc(p.sport)+':</strong> '+esc(t.adaptation||(t.recovery?'Recovery week: reduce demand.':'Repeat comfortable work and progress when ready.'))+'</p>'}).join('')+'</div>'}
function additionalSportsHTML(){return '<details><summary>Combine other sports in your week</summary><p>Optional disciplines. Up to six scheduled days; additional sessions are visibly deferred.</p>'+sports.filter(sp=>sp!==sport).map(sp=>field(sp+' sessions (0 to skip)',input('extra'+sp,'number','min="0" max="5" step="1" value="0" required'))+field(sp+' goal',goalSelect('goal'+sp,sp))+field(sp+' setting',select('env'+sp,envs[sp]))).join('')+'</details>'}


function trainingTools(showSports=true,showBuilder=true){
 return '<details class="settings-group" id="training-tools"><summary>Training tools</summary><div class="settings-body">'+(showSports?'<h3>Choose a sport</h3>'+chips(sports,sport,'sport'):'')+chips(['plan','library','log','history'],section,'section')+(showBuilder?button('Build a complete program','onboard'):'')+'</div></details>';
}
function myPlanView(){
 const c=calendarEntries(),done=c.items.filter(x=>x.done).length;
 let week='';
 if(c.plans.length)week='<div class="card week-overview"><div class="row"><h2>This week</h2><span class="small">'+done+'/'+c.items.length+' complete</span></div><div class="week-grid">'+c.dates.map((d,i)=>{const entries=c.items.filter(x=>x.day===i),label=entries.length===0?'Rest':entries.length>1?entries.length+'×':entries[0].done?'Done':({Strength:'Lift',Running:'Run',Climbing:'Climb'}[entries[0].p.sport]);return '<div class="day '+(entries.length?'training-day ':'')+(d===today()?'is-today':'')+'" aria-label="'+esc(weekdayLabel(d)+' '+d+': '+(entries.map(x=>x.p.sport+(x.done?' completed':'')).join(', ')||'Rest'))+'"><strong>'+weekdayLabel(d)+'</strong><span>'+esc(label)+'</span></div>'}).join('')+'</div><details class="settings-group" id="weekly-calendar"><summary>View or move workouts</summary><div class="settings-body">'+calendarView(false)+rescheduleControl()+reanchorControl()+'</div></details></div>';
 const cards=c.plans.map(p=>'<article class="card plan-summary"><div class="row"><h2><span class="sport-mark" aria-hidden="true">'+interfaceIcon(p.sport)+'</span>'+esc(p.sport)+'</h2><span class="badge">Week '+(p.currentWeek+1)+'/'+p.weeks.length+'</span></div><p>'+esc(planLabel(p))+'</p>'+(planScope(p)?'<p class="small">'+esc(planScope(p))+'</p>':'')+'<div class="plan-summary-meta">'+p.days+' '+(p.days===1?'session':'sessions')+' / week · '+doneSlots(p).size+' completed</div><div class="plan-summary-actions">'+(nextSlot(p)!==undefined?button('Start next workout','guided',p.id,'btn'):'<span class="small">'+(doneSlots(p).size===p.days?'Week complete':'Review deferred workouts in your calendar')+'</span>')+button('Open plan','start',p.sport)+'</div></article>').join('');
 return heading('YOUR TRAINING','My Plan','Your week, in one place.')+'<section id="my-plan-overview" aria-label="Your training overview">'+resumeCards()+(c.plans.length?week+'<div class="overview-section"><h2>Your programs</h2>'+cards+'</div>':planHero(null))+preferencePanel()+trainingTools(true,!!c.plans.length)+'</section>';
}
// Short quotations checked against these primary sources. Keep the source
// beside each excerpt so attribution also remains available offline.
const motivationQuotes=[
 {id:'goggins-potential',text:'We all have the potential to be so much more.',author:'David Goggins',source:'https://davidgoggins.com/wp-content/uploads/2022/05/CantHurtMe-Intro.pdf#page=8'},
 {id:'clear-votes',text:'Every action you take is a vote for the type of person you wish to become.',author:'James Clear',source:'https://jamesclear.com/quotes/every-action-you-take-is-a-vote-for-the-type-of-person-you-wish-to-become'},
 {id:'federer-trust',text:'Trusting yourself is a talent.',author:'Roger Federer',source:'https://home.dartmouth.edu/news/2024/06/2024-commencement-address-roger-federer'},
 {id:'kipyegon-yourself',text:'Work hard every time. And be yourself.',author:'Faith Kipyegon',source:'https://about.nike.com/en/magazine/marathon-champion-eliud-kipchoge-track-star-faith-kipyegon-breaking4'},
 {id:'kipchoge-wins',text:'One of our values at camp is that we take time to celebrate our wins.',author:'Eliud Kipchoge',source:'https://about.nike.com/en/magazine/marathon-champion-eliud-kipchoge-track-star-faith-kipyegon-breaking4'},
 {id:'hill-enjoyment',text:'But try to have fun in whatever you do.',author:'Lynn Hill',source:'https://www.agelessathlete.co/43-lynn-hill-it-goes-boys-rewriting-history-shattering-ceilings-mentoring-is-the-greatest/'},
 {id:'obama-learning',text:'One thing I want you all to remember is that failure is an important part of success.',author:'Michelle Obama',source:'https://obamawhitehouse.archives.gov/the-press-office/2016/09/01/remarks-first-lady-nick-cannon-and-seth-meyers-discussion-howard'}
];
let motivationDay='',motivationOffset=0;
function motivationQuote(){
 const day=today();
 if(motivationDay!==day){motivationDay=day;motivationOffset=0}
 const elapsed=Math.round((Date.parse(day+'T00:00:00Z')-Date.UTC(2026,11,13))/86400000);
 return motivationQuotes[((elapsed+motivationOffset)%motivationQuotes.length+motivationQuotes.length)%motivationQuotes.length];
}
function dailyMotivationHTML(){
 const q=motivationQuote();
 return '<section class="card daily-motivation" id="daily-motivation" aria-label="Daily motivation" data-quote-id="'+esc(q.id)+'"><div class="eyebrow">DAILY MINDSET</div><div aria-live="polite" aria-atomic="true"><blockquote class="quote-copy" id="daily-quote"><p>“'+esc(q.text)+'”</p></blockquote><div class="quote-footer"><a id="quote-source" href="'+esc(q.source)+'" target="_blank" rel="noopener noreferrer">— '+esc(q.author)+'</a>'+button('Another quote','nextQuote','','secondary quote-next')+'</div></div></section>';
}
// This is a read-only explanation of the existing plan, not a readiness score.
// Do not regenerate prescriptions, schedule makeup work or change an active draft here.
function todayCoachHTML(hasResume){
 const c=calendarEntries();
 if(!c.plans.length)return '';
 const day=today(),ti=c.dates.indexOf(day),check=recentCheck(),low=lowRecovery();
 const pending=c.items.filter(x=>!x.done&&x.day>=0).sort((a,b)=>a.day-b.day||a.slot-b.slot);
 const due=pending.find(x=>x.day===ti)||pending.find(x=>x.day<ti),upcoming=pending.find(x=>x.day>ti);
 const completed=c.items.filter(x=>x.done).length;
 let focus,detail;
 if(hasResume){
  focus='Continue your saved session';
  detail='Your saved target has not changed. Resume only when comfortable.';
 }else if(low){
  focus='Recovery comes first';
  detail='Consider resting or reducing demand today. Missed sessions do not need to be made up all at once.';
 }else if(s.logs.some(l=>l.date===day)){
  focus='Session recorded today';
  detail='Review your remaining plan when ready; there is no need to add extra work for a missed session.';
 }else if(due&&due.day<ti){
  focus='A flexible next session';
  detail='A '+due.p.sport.toLowerCase()+' session was planned earlier this week. Review the remaining days in My Plan instead of stacking missed sessions.';
 }else if(due){
  const t=sessionPrescription(due.p,due.p.currentWeek,due.slot);
  focus=due.p.sport+' · '+t.name;
  detail=t.minutes+' min'+(t.exercises?' · '+t.exercises.length+' exercises · '+[...new Set(t.exercises.map(n=>muscleMap[n]?.[0]).filter(Boolean))].slice(0,3).join(', '):'')+(t.adaptation?' · '+t.adaptation:'');
 }else if(upcoming&&upcoming.p.startsOn&&upcoming.p.startsOn>day){
  focus='Your program starts '+upcoming.p.startsOn;
  detail='Your first training cycle begins on your selected date.';
 }else if(upcoming){
  focus='Recovery or flexible day';
  detail='Next scheduled session: '+weekdayLabel(c.dates[upcoming.day])+' · '+upcoming.p.sport+'.';
 }else if(c.items.some(x=>!x.done)){
  focus='Review deferred sessions';
  detail='Some sessions could not fit within the schedule. Review frequency and recovery spacing before advancing.';
 }else{
  focus='Program week complete';
  detail='Review your plan and recover before advancing.';
 }
 const status=check?(low?'Low recovery reported':'Recovery check-in recorded'):'No recovery check-in today; readiness unknown';
 return '<section class="card" id="today-coach" aria-label="Daily coaching"><div class="eyebrow">TODAY’S PLAN</div><h2 id="coach-focus">'+esc(focus)+'</h2><p id="coach-detail">'+esc(detail)+'</p><p class="small" id="coach-recovery">'+esc(status)+'</p><p class="small" id="coach-progress">'+completed+' of '+c.items.length+' workouts complete</p></section>';
}
function todayView(){
 const check=s.checks.find(x=>x.date===today()),resume=resumeCards();
 const primary='<div class="today-action" id="today-action">'+nextAction(resume)+'</div>';
 const recovery='<details class="settings-group" id="recovery-panel"'+(lowRecovery()?' open':'')+'><summary>Feeling tired? Recovery check-in'+(check?' · Recorded':'')+'</summary><div class="settings-body"><form id="recovery">'+field('Energy',select('energy',['Low','Okay','High'],check?.energy||'Okay'))+field('Soreness',select('soreness',['None','Mild','High'],check?.soreness||'None'))+nfield('Sleep (hours)','sleep',0,24,'.5',check?.sleep??7)+'<button class="btn full">Save check-in</button></form></div></details>';
 return heading('TODAY', 'Ready to move'+(s.profile.name?', '+esc(s.profile.name):'')+'?','')+todayCoachHTML(Boolean(resume))+primary+(lowRecovery()?'<p class="notice">Consider a lighter session or rest today.</p>':'')+recovery+dailyMotivationHTML();
}
function journeyCard(){let p=points(),level=Math.floor(p/100)+1;return `<div class="card"><div class="eyebrow">YOUR JOURNEY</div><div class="row"><h2>Level ${level} · ${level>5?'Summiteer':level>2?'Trailblazer':'Explorer'}</h2><span class="badge">${p} XP</span></div><div class="bar"><i style="width:${p%100}%"></i></div><p>${100-p%100} XP to next level. One daily training reward and one daily recovery reward; no extra-volume bonus.</p><div class="chips">${s.logs.length?'<span class="badge">First session</span>':''}${s.checks.length?'<span class="badge">Recovery matters</span>':''}${new Set(s.logs.map(x=>x.sport)).size===3?'<span class="badge">All-terrain athlete</span>':''}${new Set(s.logs.map(x=>x.date)).size>=7?'<span class="badge">Seven active days</span>':''}</div></div>`}
function setFields(i,p={}){return `<div class="set card"><div class="row"><strong>Set ${i+1}${p.exercise?' · '+esc(p.exercise):''}</strong><button type="button" class="secondary danger" data-action="removeSet">Remove</button></div>${p.note?'<p class="small">'+esc(p.note)+'</p>':''}${field('Exercise',input('exercise','text','required maxlength="80" placeholder="e.g. Bench press" value="'+esc(p.exercise||'')+'"'))}<div class="grid">${nfield('Reps','reps',1,200,'1',p.reps??8)}${nfield('Load (0 for bodyweight)','load',0,2000,'.1',p.load??0)}</div>${field('Unit',select('unit',['lb','kg'],p.unit||'lb'))}${nfield('Effort (RPE 1–10)','rpe',1,10,'1',p.rpe??7)}</div>`}
function trainView(){
 if(section==='overview')return myPlanView();
 if(section==='onboard')return heading('GET STARTED','Build my plan','Choose what fits your week.')+button('Back to My Plan','planOverview')+onboardingView();
 if(section==='guided')return heading('YOUR SESSION',sport+' workout','Follow one step at a time.')+button('Back to My Plan','planOverview')+guidedView();
 return heading('MY PLAN',section==='plan'?sport+' plan':section==='library'?'Exercise library':section==='log'?'Log a workout':sport+' history','')+'<div class="training-toolbar">'+button('Back to My Plan','planOverview')+chips(sports,sport,'sport')+'</div>'+trainingTools(false)+(section==='guided'?guidedView():section==='library'?libraryView():section==='log'?`<div class="card"><h2>Log ${sport.toLowerCase()} session</h2><form id="log">${field('Date',input('date','date',`required max="${today()}" value="${today()}"`))}${field('Setting',select('environment',envs[sport]))}${sport==='Strength'?`<div id="sets">${setFields(0)}</div>${button('+ Add another set','addSet')}`:sport==='Running'?`${nfield('Distance','distance',.01,500,'.01')}${field('Distance unit',select('unit',['mi','km']))}${nfield('Duration (minutes)','minutes',.1,1440,'.1')}${nfield('Incline (%)','incline',-30,40,'.1',0)}${nfield('Elevation gain (m)','elevation',0,15000,'1',0)}${nfield('Effort (RPE 1–10)','rpe',1,10,'1',5)}`:`${field('Grading system',select('system',['V-scale','Font','YDS','French','Other']))}${field('Grade',input('grade','text','required maxlength="20" placeholder="V3 / 5.10a"'))}${nfield('Attempts','attempts',1,300)}${nfield('Completions','completed',0,300,'1',0)}${field('Project name',input('project','text','maxlength="80"'))}${nfield('Duration (minutes)','minutes',1,720,'1',45)}`}${field('Session notes','<textarea name="notes" maxlength="500" rows="2"></textarea>')}<button class="btn full">Save session</button></form></div>`:section==='plan'?planView():`<div class="card"><h2>${sport} history</h2>${logsHTML(s.logs.filter(l=>l.sport===sport))}</div>`)}
function buildPlan(x){let weeks=[];for(let i=0;i<x.weeks;i++)weeks.push({week:i+1,recovery:trainingPhase(x,i)==='Recovery',sessions:Array.from({length:x.days},(_,j)=>prescribedText(x,i,j)),progression:planProgression(x,i)});return {...x,id:uid(),currentWeek:0,weeks,created:today()}}

function planView(){
 const plans=s.plans.filter(p=>p.sport===sport).slice().reverse();
 const form='<div class="card"><h2>'+ (plans.length?'Create another program':'Build my training program')+'</h2><p>Choose your goals and schedule. These templates include recovery weeks and are not individualized medical or professional coaching.</p>'+(sport==='Running'?'<p class="notice">Half-marathon and marathon choices build a foundation. A race schedule requires running history and a race date.</p>':'')+'<form id="plan">'+basics(false)+'<button class="btn full">Generate my program</button></form></div>';
 const card=p=>'<div class="card"><div class="row"><h2>'+esc(planLabel(p))+'</h2><span class="badge">Week '+(p.currentWeek+1)+'/'+p.weeks.length+'</span></div><p>'+esc(p.environment)+' · '+p.days+' days/week · '+doneSlots(p).size+'/'+p.days+' done</p>'+underTarget(p)+volumePanel(p)+(planScope(p)?'<p class="notice">'+esc(planScope(p))+'</p>':'')+(nextSlot(p)!==undefined?button('Start next prescribed workout','guided',p.id,'btn full'):'<p>'+(doneSlots(p).size===p.days?'Week complete. Recover before advancing.':'No session is currently scheduled. Review deferred workouts and recovery spacing in My Plan.')+'</p>')+'<details><summary>Weeks &amp; plan settings</summary>'+p.weeks.map(w=>'<details '+(w.week===p.currentWeek+1?'open':'')+'><summary>Week '+w.week+' · '+plainPhase(p,w.week-1)+'</summary><ol>'+w.sessions.map((t,j)=>'<li>'+(doneSlots(p,w.week-1).has(j)?'✓ Completed · ':'')+esc(doneSlots(p,w.week-1).has(j)?t:prescribedText(p,w.week-1,j))+'</li>').join('')+'</ol><p>'+esc(planProgression(p,w.week-1))+'</p></details>').join('')+(p.currentWeek<p.weeks.length-1?button('Advance week','advance',p.id):'<span class="badge">Final week</span>')+' '+button('Remove plan','deletePlan',p.id,'secondary danger')+'</details></div>';
 return (plans.length?card(plans[0]):'')+(plans.length>1?'<details class="settings-group"><summary>Earlier '+esc(sport.toLowerCase())+' programs</summary><div class="settings-body">'+plans.slice(1).map(card).join('')+'</div></details>':'')+(plans.length?'<details class="settings-group"><summary>Create a new program</summary><div class="settings-body">'+form+'</div></details>':form);
}
const recipes=[
{"id":"oats","name":"Berry overnight oats","type":"Vegetarian","kcal":352.4,"protein":25.1,"carbs":49,"fat":7.2,"ingredients":["40 g dry rolled oats (about ½ cup)","170 g plain nonfat Greek yogurt","74 g blueberries (about ½ cup)","12 g dried chia seeds (about 1 tbsp)"],"steps":"Mix oats, yogurt, blueberries and chia in a clean covered container. Refrigerate overnight at 40°F / 4°C or below. Serve cold."},
{"id":"chicken","name":"Chicken rice bowl","type":"Omnivore","kcal":547.3,"protein":54.5,"carbs":55.7,"fat":10.9,"ingredients":["150 g cooked skinless chicken breast (weight after cooking)","158 g cooked long-grain white rice with salt (about 1 cup)","156 g cooked, drained broccoli without added salt (about 1 cup)","4.5 g olive oil (about 1 tsp)"],"steps":"If preparing chicken from raw, cook its center to 165°F / 74°C using a food thermometer, then weigh the cooked portion. Cook the rice and broccoli and measure the prepared portions. Serve together and drizzle with the olive oil. Reheat previously cooked leftovers to 165°F / 74°C."},
{"id":"tofu","name":"Tofu & quinoa bowl","type":"Vegan","kcal":671.6,"protein":44.9,"carbs":54.8,"fat":33.8,"ingredients":["200 g firm tofu prepared with calcium sulfate","139 g cooked quinoa (about ¾ cup)","150 g cooked, drained mixed vegetables without added salt","13.5 g olive oil (about 1 tbsp)"],"steps":"Prepare quinoa and mixed vegetables according to their package directions and measure the cooked portions. Use the olive oil to sauté the tofu and vegetables until hot; serve over quinoa. Check the mixed-vegetable ingredients for your exclusions."},
{"id":"eggs","name":"Egg & avocado toast","type":"Vegetarian","kcal":416.1,"protein":21.1,"carbs":31.4,"fat":23.6,"ingredients":["100 g peeled hard-boiled egg (about 2 large eggs)","56 g whole-wheat bread (weight before toasting)","75 g avocado flesh (about ½ avocado)"],"steps":"Hard-boil the eggs until both whites and yolks are firm, then peel and measure the edible portion. Toast the bread and top with sliced eggs and avocado."},
{"id":"lentils","name":"Lentil tomato stew","type":"Vegan","kcal":404.6,"protein":21.6,"carbs":69.1,"fat":5.8,"ingredients":["198 g cooked lentils without added salt (about 1 cup)","180 g chopped tomatoes (about 1 cup)","79 g cooked long-grain white rice with salt (about ½ cup)","4.5 g olive oil (about 1 tsp)"],"steps":"Warm the olive oil and tomatoes, then add the cooked lentils and simmer until hot. Serve with the measured cooked rice. Reheat previously cooked leftovers to 165°F / 74°C."},
{"id":"salmon","name":"Salmon & potatoes","type":"Omnivore","kcal":573.2,"protein":38.7,"carbs":51.4,"fat":23.4,"ingredients":["150 g cooked Atlantic farmed salmon (weight after cooking)","250 g boiled potato flesh without added salt (cooked weight)","30 g raw spinach (about 1 cup)","4.5 g olive oil (about 1 tsp)"],"steps":"Bake or roast the salmon until its center reaches 145°F / 63°C using a food thermometer, then weigh the cooked portion. Boil the potatoes until tender and measure the cooked edible flesh. Serve with washed spinach and the olive oil."},
{"id":"yogurt","name":"Greek yogurt fruit bowl","type":"Vegetarian","kcal":438.4,"protein":30.9,"carbs":62.7,"fat":8.9,"ingredients":["245 g plain nonfat Greek yogurt","118 g peeled banana (about 1 medium banana)","30 g granola (about ¼ cup; reference uses a generic homemade granola)","74 g blueberries (about ½ cup)"],"steps":"Combine yogurt, sliced banana, granola and blueberries. Check the granola label for its ingredients and allergens; nutrient estimates vary by granola recipe or brand."},
{"id":"peanut-oats","name":"Peanut butter banana oats","type":"Vegan","kcal":507.4,"protein":18.8,"carbs":64.3,"fat":22.3,"ingredients":["40 g dry rolled oats (about ½ cup)","118 g peeled banana (about 1 medium banana)","32 g smooth peanut butter without added salt (about 2 tbsp)","180 g unsweetened fortified soy milk (about ¾ cup)"],"steps":"Cook the oats with soy milk according to the oats package directions, adding water if needed. Top with sliced banana and peanut butter. Choose a plant-based soy milk for the vegan preference."},
{"id":"bean-wrap","name":"Black bean & avocado wrap","type":"Vegan","kcal":483,"protein":19.8,"carbs":68.6,"fat":16.8,"ingredients":["50 g whole-wheat tortilla (choose a plant-based product for the vegan preference)","129 g cooked black beans without added salt (about ¾ cup)","75 g avocado flesh (about ½ avocado)","130 g ready-to-serve salsa (about ½ cup)"],"steps":"Prepare the tortilla according to its package directions; cook it fully if the package requires cooking. Warm the cooked beans, then fill the tortilla with beans, avocado and salsa."},
{"id":"turkey","name":"Turkey pasta bowl","type":"Omnivore","kcal":612.3,"protein":47.4,"carbs":72.5,"fat":14.9,"ingredients":["120 g cooked ground turkey (weight after cooking)","210 g cooked enriched wheat pasta without added salt","125 g no-salt-added tomato sauce (about ½ cup)","30 g raw spinach (about 1 cup)"],"steps":"Cook raw ground turkey to 165°F / 74°C using a food thermometer, then measure the cooked portion. Toss with the cooked pasta, spinach and tomato sauce and heat through. Reheat previously cooked leftovers to 165°F / 74°C."},
{"id":"chickpea","name":"Chickpea couscous salad","type":"Vegan","kcal":478,"protein":16.5,"carbs":66.8,"fat":17.1,"ingredients":["123 g cooked chickpeas without added salt (about ¾ cup)","118 g cooked couscous (about ¾ cup)","75 g raw cucumber with peel","75 g raw tomato","13.5 g olive oil (about 1 tbsp)"],"steps":"Prepare couscous according to the package directions and measure it cooked. Mix with the cooked chickpeas, washed chopped cucumber and tomato, and olive oil. Serve promptly or refrigerate."},
{"id":"tempeh","name":"Tempeh sweet potato plate","type":"Vegan","kcal":474.2,"protein":33.7,"carbs":43.6,"fat":21.9,"ingredients":["150 g cooked tempeh (weight after cooking)","150 g baked sweet-potato flesh without added salt (cooked weight)","30 g raw spinach (about 1 cup)","4.5 g olive oil (about 1 tsp)"],"steps":"Cook tempeh according to package directions and measure the cooked portion. Bake the sweet potato until tender and measure the edible flesh. Use the olive oil to warm the tempeh; serve with sweet potato and washed spinach."},
{"id":"tofu-scramble","name":"Tofu scramble & potatoes","type":"Vegan","kcal":528.2,"protein":39.9,"carbs":51.4,"fat":22.5,"ingredients":["200 g firm tofu prepared with calcium sulfate","200 g boiled potato flesh without added salt (cooked weight)","75 g raw red bell pepper","30 g raw spinach (about 1 cup)","4.5 g olive oil (about 1 tsp)"],"steps":"Boil the potatoes until tender and measure the cooked edible flesh. Warm the olive oil in a pan; cook the chopped pepper, crumbled tofu and spinach until hot. Serve with the potatoes."},
{"id":"cottage-toast","name":"Cottage cheese & fruit toast","type":"Vegetarian","kcal":442.5,"protein":27.6,"carbs":69.2,"fat":6.4,"ingredients":["170 g low-fat 2% cottage cheese (about ¾ cup)","56 g whole-wheat toast (weight after toasting)","178 g edible pear (about 1 medium pear)","7 g honey (about 1 tsp)"],"steps":"Toast and measure the bread. Top with cottage cheese and drizzle with honey; serve with the washed, sliced pear."},
{"id":"chickpea-breakfast","name":"Chickpea breakfast skillet","type":"Vegan","kcal":446.1,"protein":18.2,"carbs":76.3,"fat":9,"ingredients":["164 g cooked chickpeas without added salt (about 1 cup)","150 g boiled potato flesh without added salt (cooked weight)","30 g raw spinach (about 1 cup)","4.5 g olive oil (about 1 tsp)"],"steps":"Boil the potatoes until tender and measure the cooked edible flesh. Use the olive oil to sauté the cooked chickpeas, potatoes and spinach until hot. Reheat previously cooked leftovers to 165°F / 74°C."},
{"id":"tuna-potato","name":"Tuna & potato salad","type":"Omnivore","kcal":519.8,"protein":37.6,"carbs":60.2,"fat":15.1,"ingredients":["120 g light tuna canned in water without added salt (drained weight)","250 g boiled potato flesh without added salt (cooked weight)","125 g cooked, drained green beans without added salt (about 1 cup)","13.5 g olive oil (about 1 tbsp)"],"steps":"Boil the potatoes and green beans until tender and measure their cooked, drained portions. Drain the tuna and measure the edible portion. Toss with the olive oil; serve promptly or refrigerate."},
{"id":"bean-pasta","name":"White bean pasta","type":"Vegan","kcal":539.8,"protein":27,"carbs":94.8,"fat":6.8,"ingredients":["179 g cooked white beans without added salt (about 1 cup)","140 g cooked enriched wheat pasta without added salt","125 g no-salt-added tomato sauce (about ½ cup)","4.5 g olive oil (about 1 tsp)"],"steps":"Choose egg-free pasta for the vegan preference. Prepare the pasta and measure the cooked portion. Warm the white beans, pasta, tomato sauce and olive oil together. Reheat previously cooked leftovers to 165°F / 74°C."},
{"id":"chicken-wrap","name":"Chicken hummus wrap","type":"Omnivore","kcal":572.2,"protein":49.6,"carbs":44.5,"fat":21.9,"ingredients":["120 g cooked skinless chicken breast (weight after cooking)","70 g whole-wheat tortilla","60 g prepared hummus (about ¼ cup)","30 g raw green-leaf lettuce","70 g raw cucumber with peel"],"steps":"If preparing chicken from raw, cook its center to 165°F / 74°C using a food thermometer, then weigh the cooked portion. Prepare the tortilla according to package directions, cooking it fully if required. Fill with chicken, hummus and washed, chopped lettuce and cucumber. Keep chilled until serving if using cold cooked chicken."},
{"id":"edamame-rice","name":"Edamame rice bowl","type":"Vegan","kcal":530.2,"protein":27,"carbs":78,"fat":13.2,"ingredients":["155 g cooked shelled edamame (about 1 cup)","158 g cooked long-grain white rice with salt (about 1 cup)","150 g cooked, drained mixed vegetables without added salt","4.5 g sesame oil (about 1 tsp)"],"steps":"Cook edamame and mixed vegetables according to their package directions, then measure the cooked portions. Serve over the cooked rice and add sesame oil. Check the mixed-vegetable ingredients for your exclusions. Reheat previously cooked leftovers to 165°F / 74°C."},
{"id":"egg-bean-bowl","name":"Egg & black bean bowl","type":"Vegetarian","kcal":585.7,"protein":29.6,"carbs":69,"fat":22.7,"ingredients":["100 g peeled hard-boiled egg (about 2 large eggs)","129 g cooked black beans without added salt (about ¾ cup)","79 g cooked long-grain white rice with salt (about ½ cup)","75 g avocado flesh (about ½ avocado)","130 g ready-to-serve salsa (about ½ cup)"],"steps":"Hard-boil the eggs until both whites and yolks are firm, then peel and measure the edible portion. Serve sliced eggs with warmed beans and rice, avocado and salsa. Reheat previously cooked leftovers to 165°F / 74°C."}
];
const recipeExpansion=window.STRIDE_RECIPE_EXPANSION||{recipes:[],snacks:[]};
recipes.push(...recipeExpansion.recipes);
const nutrientData=window.STRIDE_NUTRITION||{};for(const r of recipes){const n=nutrientData[r.id];if(n)Object.assign(r,{kcal:n.kcal,protein:n.protein,carbs:n.carbs,fat:n.fat,fiber:n.fiber,sodium:n.sodium,nutritionSource:n.ingredients})}
const breakfastIds=['oats','eggs','yogurt','peanut-oats','tofu-scramble','cottage-toast','chickpea-breakfast',...recipeExpansion.recipes.filter(r=>r.slot==='breakfast').map(r=>r.id)];
const snackIdeas=[
{"id":"snack-apple-yogurt","name":"Apple and plain Greek yogurt","type":"Vegetarian","ingredients":["182 g edible apple with skin (about 1 medium apple)","170 g plain nonfat Greek yogurt"],"protein":18,"carbs":31},
{"id":"snack-hummus-carrot","name":"Hummus and carrots","type":"Vegan","ingredients":["60 g prepared hummus (about ¼ cup)","128 g raw carrots (about 1 cup)"],"protein":6,"carbs":21},
{"id":"snack-edamame-fruit","name":"Edamame and orange","type":"Vegan","ingredients":["116 g cooked shelled edamame (about ¾ cup)","131 g peeled orange (about 1 medium orange)"],"protein":15,"carbs":26},
{"id":"snack-cottage-berries","name":"Cottage cheese and blueberries","type":"Vegetarian","ingredients":["170 g low-fat 2% cottage cheese (about ¾ cup)","74 g blueberries (about ½ cup)"],"protein":18,"carbs":19}
];
snackIdeas.push(...recipeExpansion.snacks);
for(const r of snackIdeas){const n=nutrientData[r.id];if(n)Object.assign(r,{kcal:n.kcal,protein:Math.round(n.protein),carbs:Math.round(n.carbs),fat:n.fat,fiber:n.fiber,sodium:n.sodium,nutritionSource:n.ingredients})}
function snackHTML(){const list=snackIdeas.filter(foodEligible);return '<div class="card"><h2>Extra fuel when you need it</h2><p>Optional snack ideas, not targets or limits. On longer sessions, consider additional carbohydrates and fluids before and after training.</p>'+list.map(r=>'<div class="item"><strong>'+esc(r.name)+'</strong><p>'+esc(r.ingredients.join(' · '))+' · ~'+r.protein+' g protein</p>'+(r.steps?'<details><summary>Preparation</summary><p>'+esc(r.steps)+'</p></details>':'')+'</div>').join('')+(list.length?'':empty('No matching snacks. Choose a suitable alternative without relaxing necessary ingredient exclusions.'))+'</div>'}

function mealChoices(j){const list=mealList(),preferred=list.filter(r=>j===0?breakfastIds.includes(r.id):!breakfastIds.includes(r.id));return preferred.length?preferred:list}
function excludedIngredients(profile=s.profile){let exclusions=String(profile.exclude||'').toLowerCase().split(/[,;\n]/).map(x=>x.trim().replace(/[-_]+/g,' ')).filter(Boolean);const aliases={'tree nuts':['almond','cashew','walnut','pecan','pistachio','hazelnut','macadamia','brazil nut','granola'],shellfish:['shrimp','prawn','crab','lobster','crayfish','shellfish'],'crustacean shellfish':['shrimp','prawn','crab','lobster','crayfish','shellfish'],soybeans:['soy','tofu','tempeh','edamame'],soybean:['soy','tofu','tempeh','edamame'],dairy:['dairy ingredient'],milk:['dairy ingredient'],soy:['soy','tofu','tempeh','edamame'],gluten:['wheat','bread','toast','pasta','couscous','tortilla','granola','oats'],wheat:['wheat','bread','toast','pasta','couscous','tortilla'],nuts:['almond','cashew','walnut','pecan','peanut','pistachio','hazelnut','macadamia','brazil nut','granola'],fish:['salmon','tuna','fish','cod'],egg:['egg'],eggs:['egg'],sesame:['sesame','hummus','tahini'],peanuts:['peanut'],peanut:['peanut'],tomato:['tomato','salsa'],tomatoes:['tomato','salsa'],chickpea:['chickpea','garbanzo','hummus'],chickpeas:['chickpea','garbanzo','hummus'],garbanzo:['chickpea','garbanzo','hummus'],'garbanzo beans':['chickpea','garbanzo','hummus'],berries:['berries','berry'],blueberry:['blueberry','blueberries'],blueberries:['blueberry','blueberries']};return [...new Set(exclusions.flatMap(x=>aliases[x]||[x]))]}
function foodSearchText(r){
 let text=(r.name+' '+r.ingredients.join(' ')+' '+(r.nutritionSource||[]).map(n=>n.description||'').join(' ')).toLowerCase().replace(/[-_]+/g,' ');
 // Plant milks are not dairy. Compound foods still need their known source
 // ingredients, and packaged-product labels remain the final authority.
 const dairyText=text.replace(/\b(?:soy|soya|almond|oat|coconut|rice|cashew)\s*milk\b/g,'plant drink').replace(/\bsoymilk\b/g,'plant drink');
 if(/\b(?:milk|yogurt|yoghurt|cheese|whey|casein|cream|buttermilk)\b/.test(dairyText)||(r.nutritionSource||[]).some(x=>['170894','172182'].includes(String(x.fdcId))))text+=' dairy ingredient';
 if(text.includes('hummus'))text+=' chickpea garbanzo sesame tahini';
 return text;
}
function foodEligibleForProfile(r,profile){return (['Any','Omnivore'].includes(profile.diet)||profile.diet==='Vegetarian'&&r.type!=='Omnivore'||profile.diet===r.type)&&!excludedIngredients(profile).some(x=>foodSearchText(r).includes(x))}
function foodEligible(r){return foodEligibleForProfile(r,s.profile)}
function eligible(){return recipes.filter(foodEligible)}
function mealList(){let a=eligible();if(mealGoal==='Higher protein')a.sort((a,b)=>b.protein*mealPortion(b)-a.protein*mealPortion(a));if(mealGoal==='More endurance fuel')a.sort((a,b)=>b.carbs*mealPortion(b)-a.carbs*mealPortion(a));return a}
function proteinGuide(){const kg=s.profile.nutritionWeight;if(!Number.isFinite(kg)||kg<35||kg>250)return null;return [Math.round(kg*1.4),Math.round(kg*2)]}
function mealPortion(r){if(Number.isInteger(s.profile.portionOverride)&&s.profile.portionOverride>=1&&s.profile.portionOverride<=8)return s.profile.portionOverride;let guide=proteinGuide();if(!guide)return 1;return Math.max(1,Math.min(2,Math.round((guide[0]/4)/r.protein*2)/2))}
function favoriteRecipeIds(){return [...new Set((Array.isArray(s.profile.favoriteRecipeIds)?s.profile.favoriteRecipeIds:[]).filter(id=>recipes.some(r=>r.id===id)))]}
function pinnedMeals(){
 const seen=new Set();return (Array.isArray(s.profile.pinnedMeals)?s.profile.pinnedMeals:[]).filter(pin=>{
  if(!pin||!Number.isInteger(pin.day)||pin.day<1||pin.day>7||!Number.isInteger(pin.slot)||pin.slot<0||pin.slot>2)return false;
  const key=pin.day+':'+pin.slot,entry=s.mealPlan.find(d=>d.day===pin.day),recipe=recipes.find(r=>r.id===pin.recipeId);
  if(seen.has(key)||entry?.recipes[pin.slot]!==pin.recipeId||!recipe||!foodEligible(recipe))return false;
  seen.add(key);return true;
 }).map(pin=>({day:pin.day,slot:pin.slot,recipeId:pin.recipeId}));
}
function mealPinned(day,slot){return pinnedMeals().some(pin=>pin.day===day&&pin.slot===slot)}
function toggleFavorite(id){if(!recipes.some(r=>r.id===id))return false;const list=favoriteRecipeIds(),saved=list.includes(id);return commit(()=>s.profile.favoriteRecipeIds=saved?list.filter(x=>x!==id):[...list,id],saved?'Favorite removed':'Recipe saved to favorites')}
function toggleMealPin(day,slot){
 const entry=s.mealPlan.find(d=>d.day===day),recipe=entry&&recipes.find(r=>r.id===entry.recipes[slot]);
 if(!Number.isInteger(slot)||slot<0||slot>2||!recipe||!foodEligible(recipe))return false;
 const pins=pinnedMeals(),saved=pins.some(p=>p.day===day&&p.slot===slot);
 return commit(()=>s.profile.pinnedMeals=saved?pins.filter(p=>p.day!==day||p.slot!==slot):[...pins,{day,slot,recipeId:recipe.id}],saved?'Meal unpinned':'Meal pinned for regeneration');
}
function changePlannedMeal(day,slot,id){
 const entry=s.mealPlan.find(d=>d.day===day);if(!entry||!Number.isInteger(slot)||slot<0||slot>2||!mealChoices(slot).some(r=>r.id===id))return false;
 const pins=pinnedMeals();for(const pin of pins)if(pin.day===day&&pin.slot===slot)pin.recipeId=id;
 return commit(()=>{entry.recipes[slot]=id;if(s.profile.pinnedMeals!==undefined||pins.length)s.profile.pinnedMeals=pins},'Meal swapped');
}
function weeklyMeals(){
 if(!mealList().length)return [];
 const fuelCalendar=calendarEntries();
 const revision=Number.isInteger(s.profile.menuRevision)?s.profile.menuRevision:0,usage=new Map(),menus=[],dayKeys=new Set(),pins=pinnedMeals();
 for(const pin of pins)usage.set(pin.recipeId,(usage.get(pin.recipeId)||0)+1);
 for(let day=0;day<7;day++){
  const ids=[];
  for(let slot=0;slot<3;slot++){
   const pin=pins.find(p=>p.day===day+1&&p.slot===slot);if(pin){ids.push(pin.recipeId);continue}
   const reserved=pins.filter(p=>p.day===day+1).map(p=>p.recipeId),pool=mealChoices(slot);let available=pool.filter(r=>!ids.includes(r.id)&&!reserved.includes(r.id));if(!available.length)available=pool.filter(r=>!ids.includes(r.id));if(!available.length)available=pool;
   const previous=s.mealPlan.find(d=>d.day===day+1)?.recipes[slot],replacement=available.filter(r=>r.id!==previous);if(replacement.length)available=replacement;
   const different=available.filter(r=>r.id!==menus[day-1]?.recipes[slot]);if(different.length)available=different;
   if(slot===2){const fresh=available.filter(r=>!dayKeys.has([...ids,r.id].join('|')));if(fresh.length)available=fresh}
   const weight=r=>mealGoal==='Balanced'?1:.75+1.25*(pool.length-1-pool.findIndex(x=>x.id===r.id))/Math.max(1,pool.length-1);
   const kind=trainingFuelForDay(day+1,fuelCalendar)?.kind;
   // Prefer carbohydrate-rich options on demanding days, protein on lifting days.
   // Keep recovery menus varied and never reduce portions because of a rest day.
   const fit=r=>['longer','quality','multiple'].includes(kind)?1+Math.min(1,r.carbs/80)*.25:kind==='strength'?1+Math.min(1,r.protein/35)*.2:1;
   const score=r=>((usage.get(r.id)||0)+1)/(weight(r)*fit(r));
   available.sort((a,b)=>score(a)-score(b)||a.id.localeCompare(b.id));
   // Every eligible recipe can participate. Goal ranking gives additional
   // turns to stronger matches instead of trapping the menu in its top three.
   const choices=day===0?available.slice(0,Math.min(3,available.length)):available.filter(r=>Math.abs(score(r)-score(available[0]))<1e-9);
   const recipe=choices[(revision+day+slot)%choices.length];ids.push(recipe.id);usage.set(recipe.id,(usage.get(recipe.id)||0)+1);
  }
  menus.push({day:day+1,recipes:ids});dayKeys.add(ids.join('|'));
 }
 return menus;
}
function replaceWeeklyMenu(){const pins=pinnedMeals();if(s.profile.pinnedMeals!==undefined||pins.length)s.profile.pinnedMeals=pins;s.profile.menuRevision=((s.profile.menuRevision||0)+(s.mealPlan.length?1:0))%1000000;s.profile.menuGoal=mealGoal;s.mealPlan=weeklyMeals()}
function menuVarietyNotice(){const list=eligible(),breakfast=list.filter(r=>breakfastIds.includes(r.id)).length,mains=list.length-breakfast;return list.length&&(breakfast<3||mains<3)?'<p class="small">Your preferences leave '+breakfast+' breakfast and '+mains+' main-meal recipes in this library. Some meals may repeat or appear in another meal slot. Keep necessary exclusions and choose suitable alternatives when needed.</p>':''}
function menuPreferenceNotice(){if(!s.mealPlan.length)return '';if(!s.profile.menuGoal)return '<p class="notice" id="menu-preference-notice">Your saved meals are kept. Regenerate the weekly menu to use the current fuel preference and updated recipe rotation.</p>';return s.profile.menuGoal===mealGoal?'':'<p class="notice" id="menu-preference-notice">This saved menu uses '+esc(s.profile.menuGoal)+'. Regenerate the weekly menu to apply '+esc(mealGoal)+'. Your swaps stay saved until you regenerate.</p>'}
function currentMealDay(){return (new Date().getDay()+6)%7+1}
function completedMeal(key){return s.meals.find(m=>m.date===today()&&m.planMeal===key)}
function alternatives(j,r){return mealChoices(j).filter(x=>x.id!==r.id).sort((a,b)=>mealDifference(a,r)-mealDifference(b,r))}
function mealDifference(a,b){let x=mealPortion(a),y=mealPortion(b);return Math.abs(a.kcal*x-b.kcal*y)/150+Math.abs(a.protein*x-b.protein*y)/10+Math.abs(a.carbs*x-b.carbs*y)/25+Math.abs(a.fat*x-b.fat*y)/10}
function recipeIngredient(text,portion){if(portion===1)return text;const match=text.match(/^(\d+(?:\.\d+)?) g (.+)$/);return match?Number((Number(match[1])*portion).toFixed(3))+' g '+match[2].replace(/\s*\(about [^)]*\)/g,''):text+' × '+portion}
function nutritionReference(r,portion,context='library'){if(!r.nutritionSource)return '<p class="small">General recipe estimates; reference data unavailable in this copy.</p>';return '<details data-disclosure-key="'+esc('nutrition:'+context+':'+r.id)+'"><summary>Nutrition estimate & source</summary><p>Approximate per suggested portion: '+Math.round(r.kcal*portion)+' kcal · '+Math.round(r.protein*portion)+' g protein · '+Math.round(r.carbs*portion)+' g carbs · '+Math.round(r.fat*portion)+' g fat'+(Number.isFinite(r.fiber)?' · '+Math.round(r.fiber*portion)+' g fiber':'')+'. Not an intake target.</p><p class="small">USDA FoodData Central SR Legacy reference foods. Gram weights are estimated from recipe portions; brands, preparation and actual portions vary.</p><ul>'+r.nutritionSource.map(x=>'<li><a href="https://fdc.nal.usda.gov/food-details/'+esc(x.fdcId)+'/nutrients" target="_blank" rel="noopener noreferrer">'+esc(x.description)+'</a> · '+Number((x.grams*portion).toFixed(3))+' g</li>').join('')+'</ul></details>'}

const convenience={oats:[5,1],chicken:[15,2],tofu:[15,2],eggs:[10,1],lentils:[15,1],salmon:[35,3],yogurt:[5,2],'peanut-oats':[10,1],'bean-wrap':[10,1],turkey:[25,2],chickpea:[10,1],tempeh:[35,2],'tofu-scramble':[35,2],'cottage-toast':[5,2],'chickpea-breakfast':[15,1],'tuna-potato':[25,2],'bean-pasta':[15,1],'chicken-wrap':[15,2],'edamame-rice':[15,2],'egg-bean-bowl':[15,1]};
for(const r of recipeExpansion.recipes)convenience[r.id]=[r.prepMinutes,r.budgetTier];
let swapMode='Similar',pantryText='',recipeLibraryMode='All recipes',recipeSearch='';
function recipeSearchText(text){return String(text??'').toLowerCase().replace(/[-‐‑‒–—]/g,' ').replace(/\s+/g,' ').trim()}
function pantryMatches(r){const words=[...new Set(pantryText.split(',').map(recipeSearchText).filter(Boolean))];return words.filter(w=>r.ingredients.some(i=>recipeSearchText(i).includes(w))).length}
function practicalChoices(j,r){let list=alternatives(j,r);if(swapMode==='Favorites')return list.filter(x=>favoriteRecipeIds().includes(x.id));if(swapMode==='15 minutes')return list.filter(x=>convenience[x.id]?.[0]<=15);if(swapMode==='Budget-friendly')return list.sort((a,b)=>(convenience[a.id]?.[1]||3)-(convenience[b.id]?.[1]||3)||mealDifference(a,r)-mealDifference(b,r));if(swapMode==='Pantry')return list.sort((a,b)=>pantryMatches(b)-pantryMatches(a)||mealDifference(a,r)-mealDifference(b,r));return list}
function practicalControls(){return chips(['Similar','Favorites','15 minutes','Budget-friendly','Pantry'],swapMode,'swapMode')+'<p class="small">Prep-time estimates assume ready-to-use cooked staples. Budget tiers are ingredient-based, not current store prices.</p>'+(swapMode==='Pantry'?'<form id="pantry">'+field('Ingredients you already have',input('pantry','text','maxlength="160" placeholder="rice, beans, chicken" value="'+esc(pantryText)+'"'))+'<button class="secondary">Rank by ingredients</button></form>':'')}
function prepLabel(r,withPantry=false){const v=convenience[r.id]||[30,2],matches=withPantry?pantryMatches(r):0;return 'About '+v[0]+' min · '+['','Budget staples','Moderate ingredients','Higher-cost ingredients'][v[1]]+(withPantry?' · '+matches+' pantry match'+(matches===1?'':'es'):'')}

const groceryCatalog={"167776":["Pears","Produce","count",178],"168409":["Cucumber","Produce","weight"],"168411":["Shelled edamame (cooked reference)","Freezer","prepared"],"168462":["Spinach / greens","Produce","pack",142],"168483":["Sweet potatoes (baked flesh)","Produce","prepared"],"168917":["Dry quinoa","Pantry","dry",2.8],"168935":["Dry rice","Pantry","dry",2.8],"169074":["No-salt-added tomato sauce","Pantry","pack",425],"169097":["Oranges","Produce","count",131],"169141":["Green beans (cooked and drained)","Produce / freezer","prepared"],"169249":["Leaf lettuce","Produce","weight"],"169640":["Honey","Pantry","pack",340],"169700":["Dry couscous","Pantry","dry",2.5],"169737":["Dry pasta","Pantry","dry",2.3],"169967":["Broccoli florets (cooked and drained)","Produce / freezer","prepared"],"170108":["Bell peppers","Produce","weight"],"170393":["Carrots","Produce","weight"],"170438":["Potatoes (boiled flesh)","Produce","prepared"],"170457":["Tomatoes","Produce","weight"],"170472":["Mixed vegetables (cooked and drained)","Freezer","prepared"],"170554":["Chia seeds","Pantry","pack",227],"170894":["Plain nonfat Greek yogurt","Refrigerated","pack",907],"171016":["Sesame oil","Pantry","oil",236],"171413":["Olive oil","Pantry","oil",500],"171477":["Chicken breast","Meat / fish","raw",0.75],"171506":["Ground turkey","Meat / fish","raw",0.75],"171646":["Granola","Pantry","pack",340],"171688":["Apples","Produce","count",182],"171705":["Avocados","Produce","count",150],"171711":["Blueberries / berries","Produce / freezer","pack",170],"171986":["Light tuna in water, no added salt","Pantry","can",113],"172182":["Low-fat 2% cottage cheese","Refrigerated","pack",454],"172421":["Cooked lentils","Pantry","can",240],"172467":["Tempeh (cooked reference)","Refrigerated","prepared"],"172470":["Peanut butter","Pantry","pack",454],"172475":["Firm tofu","Refrigerated","pack",397],"172688":["Wholegrain bread","Bakery","pack",454],"172689":["Wholegrain toast (after toasting)","Bakery","prepared"],"173424":["Eggs","Refrigerated","count",50],"173735":["Cooked black beans","Pantry","can",240],"173757":["Cooked chickpeas","Pantry","can",240],"173904":["Dry oats","Pantry","pack",510],"173944":["Bananas","Produce","count",118],"174081":["Wholegrain tortillas","Bakery","pack",340],"174289":["Hummus","Refrigerated","pack",227],"174524":["Salsa","Pantry","pack",454],"175168":["Salmon","Meat / fish","raw",0.8],"175203":["Cooked white beans","Pantry","can",240],"175215":["Unsweetened soy milk","Refrigerated","liquid",946]};
function shoppingWeight(g){let rounded=Math.ceil(g/25)*25;return rounded>=1000?Number((rounded/1000).toFixed(3))+' kg':rounded+' g'}
function groceryItems(){let groups=new Map(),fallback=new Map();for(const day of s.mealPlan)for(const id of day.recipes){let r=eligible().find(x=>x.id===id);if(!r)continue;let portion=mealPortion(r);if(r.nutritionSource?.length){for(const x of r.nutritionSource){let spec=groceryCatalog[x.fdcId]||[x.description,'Other','weight'],key=spec[0],old=groups.get(key)||{spec,grams:0};old.grams+=x.grams*portion;groups.set(key,old)}}else for(const i of r.ingredients)fallback.set(i,(fallback.get(i)||0)+portion)}
 const label=x=>{let [name,category,mode,size]=x.spec,g=x.grams,amount=shoppingWeight(g),buy='';if(mode==='count')buy='about '+Math.ceil(g/size)+' whole';else if(mode==='can')buy=Math.ceil(g/size)+' can(s), assuming '+size+' g drained each';else if(mode==='pack')buy=Math.ceil(g/size)+' package(s), about '+size+' g each';else if(mode==='oil')buy=Math.ceil(g/(size*.91))+' bottle(s), about '+size+' mL each';else if(mode==='liquid')buy=Math.ceil(g/size)+' carton(s), about '+size+' mL each';else if(mode==='prepared')buy='enough to provide '+amount+' after cooking, draining or peeling (yield varies)';else if(mode==='dry')buy=shoppingWeight(g/size)+' dry (approximate cooked yield)';else if(mode==='raw')buy=shoppingWeight(g/size)+' raw (approximate cooking yield)';else buy=amount+' or more';return category+' · '+name+' — buy '+buy+'; recipe reference '+amount};
 return [...groups.values()].sort((a,b)=>a.spec[1].localeCompare(b.spec[1])||a.spec[0].localeCompare(b.spec[0])).map(label).concat([...fallback].map(([n,q])=>n+(q!==1?' × '+fmt(q):'')))}
function twoNightPrep(day){if(day<1||day>=7)return false;let a=s.mealPlan.find(x=>x.day===day),b=s.mealPlan.find(x=>x.day===day+1),r=a&&eligible().find(x=>x.id===a.recipes[2]);if(!r||!b)return false;if(mealPinned(day+1,2)&&b.recipes[2]!==r.id){notify('Tomorrow’s dinner is pinned. Unpin it before using two-night prep.');return false}return commit(()=>b.recipes[2]=r.id,'Two-night dinner prep added')}

function grocerySignature(){return JSON.stringify([2,s.mealPlan.map(day=>[day.day,day.recipes.map(id=>{const r=eligible().find(x=>x.id===id);return r?[id,mealPortion(r),(r.nutritionSource||[]).map(x=>[String(x.fdcId),x.grams]),r.ingredients]:[id,'unavailable']})]),groceryItems()])}
function groceryListStale(){return s.shopping.length>0&&(!s.mealPlan.length||typeof s.profile.shoppingSignature!=='string'||s.profile.shoppingSignature!==grocerySignature())}
function twoNightBatchNote(day,j,r,portion){const next=s.mealPlan.find(x=>x.day===day+1);return j===2&&next?.recipes[2]===r.id?'<p class="small">Cooking both dinners together? Make '+(portion*2)+' recipe servings total: '+portion+' for each night. The ingredients below show one night; double them for the batch. Generate or refresh the shopping list to include both nights.</p>':''}
function favoriteButton(r,context=r.id){const saved=favoriteRecipeIds().includes(r.id);return '<button type="button" class="secondary meal-save'+(saved?' active':'')+'" data-action="favoriteRecipe" data-value="'+esc(r.id)+'" data-focus-key="'+esc('favorite:'+context)+'" aria-pressed="'+saved+'" aria-label="'+esc(saved?'Remove '+r.name+' from favorites':'Save '+r.name+' to favorites')+'">'+(saved?'Saved':'Favorite')+'</button>'}
function mealPinButton(day,slot){const pinned=mealPinned(day,slot);return '<button type="button" class="secondary meal-save'+(pinned?' active':'')+'" data-action="mealPin" data-value="'+day+':'+slot+'" aria-pressed="'+pinned+'" aria-label="'+(pinned?'Unpin ':'Pin ')+weekDays[day-1]+' '+['breakfast','lunch','dinner'][slot]+'">'+(pinned?'Pinned':'Pin meal')+'</button>'}
function recipeDetailsHTML(r,portion,context='library'){return '<details data-disclosure-key="'+esc('recipe:'+context+':'+r.id)+'"><summary>Recipe &amp; ingredients</summary><p class="small">Quantities below are scaled for this meal. Use the stated gram weights and raw, cooked or drained basis; household measures are approximate.</p><ul>'+r.ingredients.map(i=>'<li>'+esc(recipeIngredient(i,portion))+'</li>').join('')+'</ul><p>'+esc(r.steps)+'</p></details>'+nutritionReference(r,portion,context)}
function recipeLibraryHTML(){
 const favoriteIds=favoriteRecipeIds(),compatible=eligible(),query=recipeSearchText(recipeSearch);
 const pool=compatible.filter(r=>(recipeLibraryMode!=='Favorites'||favoriteIds.includes(r.id))&&(recipeLibraryMode!=='Breakfast'||breakfastIds.includes(r.id))&&(recipeLibraryMode!=='Main meals'||!breakfastIds.includes(r.id)));
 const list=pool.filter(r=>!query||recipeSearchText(r.name+' '+r.ingredients.join(' ')).includes(query));
 const open=document.getElementById('recipe-library')?.open;
 let noResults='No recipes match this search. Clear the search or try a different recipe or ingredient.';
 if(recipeLibraryMode==='Favorites'&&!favoriteIds.length)noResults='No favorites saved yet. Save a recipe from All recipes or your weekly menu.';
 else if(recipeLibraryMode==='Favorites'&&!pool.length)noResults='None of your saved favorites fit your current food preferences. Your favorites are still saved.';
 else if(!pool.length)noResults='No '+(recipeLibraryMode==='Breakfast'?'breakfast ':recipeLibraryMode==='Main meals'?'main-meal ':'')+'recipes fit your current food preferences. Keep necessary exclusions and choose a suitable alternative.';
 else if(recipeLibraryMode==='Favorites')noResults='No saved favorites match this search. Clear the search to see your available favorites.';
 return '<details class="settings-group" id="recipe-library"'+(open?' open':'')+'><summary>Recipe library &amp; favorites</summary><div class="settings-body"><p id="recipe-results" role="status" aria-live="polite" aria-atomic="true">'+list.length+' recipe'+(list.length===1?'':'s')+' shown · '+favoriteIds.length+' saved favorite'+(favoriteIds.length===1?'':'s')+'.</p><p class="small">All choices follow your current food preferences.</p>'+chips(['All recipes','Favorites','Breakfast','Main meals'],recipeLibraryMode,'recipeLibraryMode')+'<form id="recipe-search">'+field('Find a recipe',input('query','search','maxlength="80" placeholder="Recipe or ingredient" aria-describedby="recipe-results" value="'+esc(recipeSearch)+'"'))+'<div class="meal-actions"><button class="secondary">Search recipes</button>'+(recipeSearch?button('Clear search','recipeSearchClear'):'')+'</div></form><p class="small">Save recipes here, then choose Favorites when swapping a meal. Pins keep a meal in its day and slot when you regenerate.</p>'+list.map(r=>'<article class="recipe-library-item" data-recipe="'+esc(r.id)+'"><div class="recipe-title"><h3>'+esc(r.name)+'</h3>'+favoriteButton(r,'library:'+r.id)+'</div><p class="small">'+esc(r.type)+' · '+esc(prepLabel(r))+'</p>'+recipeDetailsHTML(r,mealPortion(r),'library')+'</article>').join('')+(list.length?'':empty(noResults))+'</div></details>';
}
function mealCalendarIndex(day,calendar){return calendar.dates.findIndex(date=>(new Date(date+'T12:00:00').getDay()+6)%7+1===day)}
function mealCalendarDate(day,calendar){return calendar.dates[mealCalendarIndex(day,calendar)]}
function trainingFuelForDay(day,calendar=calendarEntries()){
 const index=mealCalendarIndex(day,calendar);
 const sessions=calendar.items.filter(x=>x.day===index).map(x=>{
  const target=x.done?prescription(x.p,x.p.currentWeek,x.slot):sessionPrescription(x.p,x.p.currentWeek,x.slot),actual=x.done&&Number.isFinite(x.log?.minutes);
  return {sport:x.p.sport,goal:x.p.goal,name:target.name||x.p.sport+' session',role:target.role||'strength',minutes:actual?x.log.minutes:target.minutes,effort:x.done&&Number.isFinite(x.log?.rpe)?x.log.rpe:target.effort,done:x.done,durationEstimated:!actual};
 });
 const represented=new Set(calendar.items.filter(x=>x.day===index&&x.log).map(x=>x.log.id));
 for(const log of s.logs.filter(log=>log.date===mealCalendarDate(day,calendar)&&!represented.has(log.id))){
  const plan=s.plans.find(p=>p.id===log.planId),target=plan&&Number.isInteger(log.planWeek)&&Number.isInteger(log.planSlot)?prescription(plan,log.planWeek,log.planSlot):null;
  const effort=Number.isFinite(log.rpe)?log.rpe:log.sets?.length?Math.max(...log.sets.map(set=>set.rpe)):null;
  sessions.push({sport:log.sport,name:target?.name||log.sport+' workout',role:target?.role||'recorded',minutes:Number.isFinite(log.minutes)?log.minutes:null,effort,done:true,durationEstimated:false});
 }
 return window.STRIDE_FUEL?.forDay({date:mealCalendarDate(day,calendar),day:day-1,sessions,hasPlan:calendar.plans.length>0,unassignedCount:calendar.items.filter(x=>!x.done&&x.day<0).length})||null;
}
function trainingFuelHTML(day,calendar){
 const fuel=trainingFuelForDay(day,calendar);if(!fuel)return '';
 const sources=(fuel.sourceIds||[]).map(id=>window.STRIDE_FUEL.sources?.[id]).filter(Boolean);
 const section=(label,value)=>value?'<p><strong>'+label+'</strong> '+esc(value)+'</p>':'';
 const reason=({strength:'New menus favor protein-rich options for lifting.',longer:'New menus favor carbohydrate-rich meals for longer runs.',quality:'New menus favor carbohydrate-rich options for tougher runs.',multiple:'New menus favor carbohydrate-rich options for multi-session days.',rest:'Recovery days keep regular meals and portions.'})[fuel.kind];
 return '<details class="training-fuel" data-fuel-day="'+day+'" data-disclosure-key="'+esc('fuel:'+mealCalendarDate(day,calendar))+'"><summary>'+esc(fuel.title)+'</summary><p class="small">'+esc(fuel.summary)+'</p>'+(reason?'<p>'+reason+'</p>':'')+section('Before',fuel.before)+section('During',fuel.during)+section('After',fuel.after)+(fuel.notes||[]).map(note=>'<p class="small">'+esc(note)+'</p>').join('')+(sources.length?'<p class="small">Guidance: '+sources.map(source=>'<a href="'+esc(source.url)+'" target="_blank" rel="noopener noreferrer">'+esc(source.label)+'</a>').join(' · ')+'</p>':'')+'</details>';
}
function plannedMealHTML(day,id,slot){
 const r=eligible().find(x=>x.id===id),key=day+':'+slot;if(!r)return '<p class="notice">A saved meal no longer matches your preferences. Regenerate the weekly menu.</p>';
 const portion=mealPortion(r),slotLabel=weekDays[day-1]+' '+['breakfast','lunch','dinner'][slot],choices=swapKey===key?practicalChoices(slot,r):[];
 return '<div class="plan-meal" data-meal-key="'+key+'"><div class="eyebrow">'+['BREAKFAST','LUNCH','DINNER'][slot]+'</div><div class="recipe-title"><h3>'+esc(r.name)+'</h3><div class="meal-save-actions">'+favoriteButton(r,key)+mealPinButton(day,slot)+'</div></div><p class="small">'+esc(prepLabel(r))+'</p><p>Recipe amount for this meal: '+portion+' serving'+(portion===1?'':'s')+' · ~'+Math.round(r.protein*portion)+' g protein</p>'+twoNightBatchNote(day,slot,r,portion)+recipeDetailsHTML(r,portion,'menu:'+key)+'<div class="meal-actions">'+button('Swap','swapMenu',key,'secondary','Swap '+slotLabel)+(slot===2&&day<7?button('Prep for two nights','twoNightPrep',String(day),'secondary','Prep for two nights: '+r.name):'')+'</div>'+(swapKey===key?'<div class="swap-options">'+practicalControls()+choices.map(a=>'<div class="item row"><div><strong>'+esc(a.name)+'</strong><p class="small">'+esc(prepLabel(a,swapMode==='Pantry'))+'</p><p class="small">'+Math.round(a.protein*mealPortion(a))+' g protein · '+Math.round(a.carbs*mealPortion(a))+' g carbs (est.)</p></div>'+button('Choose','chooseSwap',key+':'+a.id,'secondary','Choose '+a.name+' for '+slotLabel)+'</div>').join('')+(choices.length?'':empty(swapMode==='Favorites'?'No other matching favorite for this meal. Save recipes in the library or choose a different swap filter.':swapMode==='15 minutes'?'No other options in 15 minutes or less. Try another swap filter while keeping necessary exclusions.':'No other matching meal. Keep necessary exclusions and choose a suitable alternative.'))+button('Cancel','swapMenu',key,'secondary','Cancel swap for '+slotLabel)+'</div>':'')+'</div>';
}
function weeklyMealHTML(){const dayNow=currentMealDay(),guide=proteinGuide(),calendar=calendarEntries(),pins=pinnedMeals(),openDays=new Set([...(document.querySelectorAll?.('.meal-day[open]')||[])].map(el=>Number(el.dataset.mealDay)));return `<div class="card hero meal-program"><div class="eyebrow">YOUR NUTRITION PROGRAM</div><h2>${s.mealPlan.length?'Your weekly menu':'Build my meal plan'}</h2><p class="notice"><strong>Eat enough to support training and recovery; do not restrict yourself to the listed meals.</strong> Ingredient filters are preference aids, not allergy screening; check product labels and cross-contact.</p><details class="settings-group" id="nutrition-guidance"><summary>Nutrition &amp; safety</summary><div class="settings-body"><p>Breakfast, lunch and dinner ideas. No food logging or completion required. <strong>This menu is a starting point, not a full daily diet or an energy limit.</strong> Many active adults need additional meals, snacks and larger portions. Eat enough to support training and recovery; do not restrict yourself to the listed meals. Ingredient filters are preference aids, not allergy screening; check product labels and cross-contact. With a diagnosed allergy or medically restricted diet, use qualified advice before following recipes. For two-night prep, cook both portions, refrigerate in shallow containers at 40°F / 4°C or below within 2 hours (1 hour above 90°F / 32°C), and, if reheating, heat leftovers to 165°F / 74°C. Use refrigerated leftovers within 3–4 days or freeze them sooner for later in the week. Add snacks and portions to meet your appetite and training needs.</p>${guide?'<p class="small">General daily protein guide for exercising adults: '+guide[0]+'–'+guide[1]+' g (1.4–2.0 g/kg). Not a requirement or a medical prescription. Suggested portions are only a starting point.</p>':''}<p class="small">These are illustrative meals, not a complete daily diet. Include sufficient food, fluids, and variety; do not treat the suggested portions as a limit. Plant-based diets need particular attention to reliable vitamin B12, iron, calcium and other nutrient sources; ask a registered dietitian for an individualized plan.</p></div></details>${chips(['Balanced','Higher protein','More endurance fuel'],mealGoal,'mealGoal')}${menuPreferenceNotice()}${menuVarietyNotice()}<p class="small meal-keep-note">Save favorites to find them in swaps. Pin a meal to keep its day and slot when regenerating.${pins.length?' '+pins.length+' meal'+(pins.length===1?' is':'s are')+' pinned. Swapping a pinned meal updates its pin.':''}</p>${button(s.mealPlan.length?'Regenerate weekly menu':'Generate weekly menu','generateMenu','','btn full')}${s.mealPlan.map(day=>`<details data-meal-day="${day.day}" data-disclosure-key="meal-day:${mealCalendarDate(day.day,calendar)}" class="meal-day${day.day===dayNow?' meal-day-today':''}" ${day.day===dayNow||openDays.has(day.day)||swapKey.startsWith(day.day+':')?'open':''}><summary>${weekDays[day.day-1]} ${day.day===dayNow?'· Today':''}</summary>${trainingFuelHTML(day.day,calendar)}${day.recipes.map((id,j)=>plannedMealHTML(day.day,id,j)).join('')}</details>`).join('')}${s.mealPlan.length?button(s.shopping.length?'Update shopping list':'Create shopping list','weeklyShopping'):!eligible().length?'<p class="notice">No recipes fit these preferences. Check ingredient exclusions or seek individualized dietitian advice.</p>':''}</div>`}

function fuelView(){
 const stale=groceryListStale();
 return heading('NUTRITION','Meals','Follow your meal program at your own pace. Swap meals whenever you need.')+weeklyMealHTML()+recipeLibraryHTML()+`<details class="settings-group" id="food-preferences"><summary>Food preferences</summary><div class="settings-body"><form id="servings">${nfield('Recipe servings per meal','servings',1,8,'1',servings)}<p class="small">This scales each recipe and its shopping quantities. It is not a daily intake target or the number of meals.</p><button class="secondary">Update servings</button></form>${button('Use automatic portions','autoPortions')}<form id="fuel-weight">${field('Optional body weight for a rough protein guide',input('bodyWeight','number','min="35" max="250" step=".1" placeholder="Optional kg" value="'+(Number.isFinite(s.profile.nutritionWeight)?Math.round(s.profile.nutritionWeight*10)/10:'')+'"'))}<p class="small">Enter kilograms, or leave blank to remove weight-based suggestions. Automatic recipe amounts are rough estimates, not individualized energy needs.</p><button class="secondary">Update guidance</button></form><p class="small">Diet: ${esc(s.profile.diet)}. Exclusions: ${esc(s.profile.exclude||'None')}. Ingredient matching is not an allergy guarantee.</p>${button('Edit food preferences','tab','Profile')}<p class="small">No food diary, meal completion, missed-meal penalties or calorie targets. If your needs change, adjust the plan or consult a registered dietitian.</p></div></details><details class="settings-group" id="extra-fuel"><summary>Extra fuel &amp; snacks</summary><div class="settings-body">${snackHTML()}</div></details><details class="settings-group" id="shopping-panel"${stale?' open':''}><summary>Shopping list</summary><div class="settings-body">${stale?'<p class="notice">Your shopping list may no longer match the current menu or portions. Regenerate it before buying ingredients.</p>'+button('Refresh shopping list','weeklyShopping','','btn full'):''}<p class="small">Shopping quantities are rounded estimates. Prepared-food weights describe the amount needed after cooking, draining or peeling. Package sizes and cooking yields vary; check labels and pantry before buying. Snacks are optional and are not included in this list.</p>${s.shopping.map(x=>`<div class="item row"><span style="${x.done?'text-decoration:line-through':''}">${esc(x.name)}</span>${button(x.done?'Undo':'Got it','toggleShopping',x.id,'secondary',(x.done?'Undo collected status: ':'Got it: ')+x.name)}${button('×','deleteShopping',x.id,'secondary danger','Remove shopping item: '+x.name)}</div>`).join('')||empty('Create a shopping list from your weekly menu above.')}</div></details>`;
}
function chart(vals,unit){if(!vals.length)return empty('Log comparable sessions to see a trend.');const visible=vals.slice(-8),max=Math.max(...visible.map(x=>x.value),1);return `<div class="chart" role="img" aria-label="${esc(unit+' recent values: '+visible.map(x=>x.date+': '+fmt(x.value)).join(', '))}">${visible.map(x=>`<div title="${esc(x.date)}: ${fmt(x.value)} ${unit}"><span>${fmt(x.value)}</span><i style="height:${Math.max(2,x.value/max*85)}px"></i><span>${esc(x.date.slice(5))}</span></div>`).join('')}</div><p class="small">${unit} · most recent comparable entries</p>`}
let measurementPage=0;
const MEASUREMENT_PAGE_SIZE=20;
function measurementHistoryHTML(){
 if(!s.measurements.length){measurementPage=0;return ''}
 const entries=s.measurements.map((entry,index)=>({entry,index})).sort((a,b)=>b.entry.date.localeCompare(a.entry.date)||b.index-a.index),pages=Math.ceil(entries.length/MEASUREMENT_PAGE_SIZE);
 measurementPage=cap(measurementPage,0,pages-1);
 const start=measurementPage*MEASUREMENT_PAGE_SIZE,visible=entries.slice(start,start+MEASUREMENT_PAGE_SIZE);
 return '<details class="settings-group" id="measurement-history"><summary>Measurement history ('+entries.length+')</summary><div class="settings-body"><p class="small">To correct a measurement, remove that entry and save the corrected date, weight and unit above.</p><p class="small" role="status">Showing '+(start+1)+'–'+(start+visible.length)+' of '+entries.length+'</p>'+visible.map(({entry,index})=>'<div class="item row" data-measurement-index="'+index+'"><div><strong>'+esc(fmt(entry.weight))+' '+esc(entry.unit)+'</strong><p class="small"><time datetime="'+esc(entry.date)+'">'+esc(entry.date)+'</time></p></div>'+button('Remove','deleteMeasurement',String(index),'secondary danger','Remove measurement from '+entry.date+': '+fmt(entry.weight)+' '+entry.unit)+'</div>').join('')+(pages>1?'<div class="chips">'+(measurementPage>0?button('Newer measurements','measurementPage',String(measurementPage-1)):'')+(measurementPage<pages-1?button('Older measurements','measurementPage',String(measurementPage+1)):'')+'</div>':'')+'</div></details>';
}
function removeMeasurement(value){
 if(!/^\d+$/.test(value))return false;
 const index=Number(value),entry=s.measurements[index];
 if(!Number.isSafeInteger(index)||!entry)return false;
 if(!confirm('Remove measurement from '+entry.date+' ('+fmt(entry.weight)+' '+entry.unit+')? You can add a corrected entry above.'))return false;
 return commit(()=>s.measurements.splice(index,1),'Measurement removed');
}
let exerciseFilter='';
function progressView(){const photos=s.photos.map((photo,index)=>({photo,index})).sort((a,b)=>b.photo.date.localeCompare(a.photo.date)||b.index-a.index).map(x=>x.photo);let list=s.logs.filter(x=>x.sport===prog).sort((a,b)=>a.date.localeCompare(b.date)), metrics='';if(prog==='Strength'){let names=[...new Set(list.flatMap(l=>l.sets.map(x=>x.exercise.toLowerCase())))];
const hasEstimate=n=>list.some(l=>l.sets.some(x=>x.exercise.toLowerCase()===n&&x.load>0&&x.reps<=10));
if(!names.includes(exerciseFilter))exerciseFilter=names.find(hasEstimate)||names[0]||'';
let selected=list.map(l=>({date:l.date,sets:l.sets.filter(x=>x.exercise.toLowerCase()===exerciseFilter)})).filter(x=>x.sets.length);
let vals=selected.map(l=>({date:l.date,value:Math.max(0,...l.sets.filter(x=>x.load>0&&x.reps<=10).map(x=>x.load*(x.unit==='kg'?2.20462262:1)*(1+x.reps/30)))})).filter(x=>x.value>0);
const body=selected.map(l=>({date:l.date,value:Math.max(0,...l.sets.filter(x=>x.load===0).map(x=>x.reps))})).filter(x=>x.value>0);
const allReps=selected.map(l=>({date:l.date,value:l.sets.reduce((a,x)=>a+x.reps,0)}));
let delta=vals.length>1?(vals.at(-1).value/vals[0].value-1)*100:null;
metrics=(names.length?chips(names,exerciseFilter,'exercise'):'')+(vals.length?`<div class="metric">${delta===null?'—':`${delta>=0?'+':''}${fmt(delta)}%`}</div><p>Estimated 1RM change for the selected exercise; sets of 1–10 reps, normalized to lb. Not a measured max.</p>${chart(vals,'estimated 1RM (lb)')}`:body.length?`<div class="metric">${body.at(-1).value} reps</div><p>Best bodyweight set in the latest comparable session. No external load assumed.</p>${chart(body,'bodyweight reps per set')}`:empty('Not enough comparable weighted sets for a strength estimate.'))+(allReps.length?`<h3>Session volume</h3>${chart(allReps,'total reps per session')}`:'');
}else if(prog==='Running'){let vals=list.map(l=>({date:l.date,value:l.distance*(l.unit==='km'?0.621371:1)}));metrics=`<div class="metric">${fmt(vals.reduce((a,x)=>a+x.value,0))} mi</div><p>Total distance across logged runs.</p>${chart(vals,'distance (mi)')}${chart(list.map(l=>({date:l.date,value:l.minutes/(l.distance*(l.unit==='km'?.621371:1))})),'pace (min/mi; lower is faster)')}`}else{metrics=`<div class="metric">${list.reduce((a,x)=>a+x.completed,0)} sends</div><p>Across ${list.reduce((a,x)=>a+x.attempts,0)} attempts. Grades stay in their original systems.</p>${chart(list.map(l=>({date:l.date,value:l.completed})),'completions')}`}return heading('YOUR PERFORMANCE','Progress','Your activity and progress.')+recapView()+(s.profile.journey?journeyCard():'')+chips(sports,prog,'progressSport')+`<div class="card"><h2>${prog} trends</h2>${metrics}</div><div class="card"><h2>Body measurements</h2><form id="measure">${field('Date',input('date','date',`required max="${today()}" value="${today()}"`))}${nfield('Weight','weight',20,1500,'.1')}${field('Unit',select('unit',['lb','kg']))}<button class="btn full">Save measurement</button></form>${s.measurements.length?chart(s.measurements.slice().sort((a,b)=>a.date.localeCompare(b.date)).map(x=>({date:x.date,value:x.weight*(x.unit==='kg'?2.20462262:1)})),'weight (lb)'):empty('Your measurements will appear here when you save one.')}${measurementHistoryHTML()}</div><div class="card"><h2>Private photo journal</h2><p>Stored in this browser by default. Images are resized; no body analysis. Photos are included if you explicitly export or sync a backup. Clearing local data does not delete copies you exported or uploaded.</p><form id="photo">${field('Date',input('date','date',`required max="${today()}" value="${today()}"`))}${field('Photo',input('file','file','accept="image/*" required'))}<button class="btn full">Save photo</button></form><div class="grid">${photos.slice(0,2).map(x=>`<div data-photo-id="${esc(x.id)}"><img class="photo" loading="lazy" decoding="async" alt="Progress photo from ${esc(x.date)}" src="${esc(x.data)}"><p>${esc(x.date)}</p>${button('Delete','deletePhoto',x.id,'secondary danger','Delete photo from '+x.date)}</div>`).join('')}</div>${photos.length>2?`<details id="photo-history"><summary>Earlier photos (${photos.length-2})</summary><div class="grid">${photos.slice(2).map(x=>`<div data-photo-id="${esc(x.id)}"><img class="photo" loading="lazy" decoding="async" alt="Photo from ${esc(x.date)}" src="${esc(x.data)}"><p>${esc(x.date)}</p>${button('Delete','deletePhoto',x.id,'secondary danger','Delete photo from '+x.date)}</div>`).join('')}</div></details>`:''}</div>`}
const refs=[['Resistance training progression','https://pubmed.ncbi.nlm.nih.gov/41843416/','ACSM 2026 position stand: regular resistance training across major muscle groups; many approaches improve outcomes. App thresholds are conservative heuristics, not validated prescriptions.'],['Running intensity distribution (systematic review)','https://pubmed.ncbi.nlm.nih.gov/34749417/','Supports a greater share of low-intensity training for endurance runners.'],['Climbing and resistance training (systematic review)','https://pubmed.ncbi.nlm.nih.gov/36636194/','Supports targeted strength/endurance work; this starter plan emphasizes technique first.'],['Concurrent strength and endurance training (systematic review)','https://pubmed.ncbi.nlm.nih.gov/34757594/','Supports combining endurance and resistance training; the calendar uses separate days as a conservative app design, not a universal requirement.'],['Beginner running guidance','https://www.nhs.uk/better-health/get-active/get-running-with-couch-to-5k/couch-to-5k-running-plan/','Supports gradual run/walk practice with recovery between runs. App workouts are not the NHS program.'],['IOC consensus on low energy availability','https://pubmed.ncbi.nlm.nih.gov/37752011/','Supports sufficient fueling for health and training; this menu is not a complete dietary prescription.'],['Protein and exercise (position stand)','https://pubmed.ncbi.nlm.nih.gov/28642676/','Supports adequate protein alongside exercise. Meal estimates are not taken directly from the study.'],['Nutrition and athletic performance','https://pubmed.ncbi.nlm.nih.gov/26891166/','Supports matching fueling to training demands.'],['Flexible versus rigid dieting (small randomized trial)','https://pubmed.ncbi.nlm.nih.gov/34187492/','Supports allowing food choice rather than enforcing a rigid menu.']];

/* Backups use the same local schema as export. Validate before replacing any data. */
function validateBackup(b){
 const fail=()=>{throw Error('Invalid or unsupported backup')};
 const obj=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
 const str=(x,max=500)=>typeof x==='string'&&x.length<=max;
 const n=(x,min,max)=>typeof x==='number'&&Number.isFinite(x)&&x>=min&&x<=max;
 const int=(x,min,max)=>n(x,min,max)&&Number.isInteger(x);
 const one=(x,list)=>list.includes(x);
 const day=x=>typeof x==='string'&&validRecordedDate(x);
 const id=x=>str(x,100)&&x.length>0;
 const bool=x=>typeof x==='boolean';
 const arr=(x,max,fn)=>Array.isArray(x)&&x.length<=max&&x.every(fn);
 const opt=(x,max)=>x===undefined||str(x,max);
 const base=x=>obj(x)&&id(x.id)&&day(x.date);
 const keys=Object.keys(initial());
 if(!obj(b)||Object.keys(b).length!==keys.length||!keys.every(k=>Object.hasOwn(b,k)))fail();
 const p=b.profile;
 if(!obj(p)||p.preferredRestDays!==undefined&&(!arr(p.preferredRestDays,6,i=>int(i,0,6))||new Set(p.preferredRestDays).size!==p.preferredRestDays.length)||p.trainingWeekStart!==undefined&&(!isCalendarDate(p.trainingWeekStart)||dayDifference(p.trainingWeekStart,today())>365)||!str(p.name,40)||!one(p.goal,['General fitness','Build strength','Build muscle','Run faster','Climb better','Maintain health'])||!one(p.diet,['Any','Vegetarian','Vegan','Omnivore'])||!str(p.exclude,200)||!bool(p.journey)||!bool(b.demo)||p.fuelGoal!==undefined&&!one(p.fuelGoal,['Balanced','Higher protein','More endurance fuel'])||p.nutritionWeight!==undefined&&p.nutritionWeight!==null&&!n(p.nutritionWeight,35,250)||p.portionOverride!==undefined&&!int(p.portionOverride,1,8)||p.menuRevision!==undefined&&!int(p.menuRevision,0,999999)||p.menuGoal!==undefined&&!one(p.menuGoal,['Balanced','Higher protein','More endurance fuel'])||p.shoppingSignature!==undefined&&!str(p.shoppingSignature,16000)||p.activePlanId!==undefined&&!id(p.activePlanId)||p.calendarMoves!==undefined&&!arr(p.calendarMoves,30,m=>obj(m)&&str(m.key,150)&&/^.+:[0-9]+:[0-4]$/.test(m.key)&&str(m.week,10)&&isCalendarDate(m.week)&&int(m.day,0,6)))fail();
 if(p.avoidMoves!==undefined&&(!arr(p.avoidMoves,150,n=>typeof n==='string'&&Object.hasOwn(exerciseLibrary,n))||new Set(p.avoidMoves).size!==p.avoidMoves.length))fail();
 if(p.strengthBenchmarks!==undefined&&(!obj(p.strengthBenchmarks)||Object.keys(p.strengthBenchmarks).some(k=>!Object.hasOwn(barbellMoves,k)||!validBenchmark(p.strengthBenchmarks[k])||!day(p.strengthBenchmarks[k].date))))fail();
 if(!arr(b.logs,20000,l=>base(l)&&(l.planId===undefined&&l.planWeek===undefined&&l.planSlot===undefined||id(l.planId)&&int(l.planWeek,0,11)&&int(l.planSlot,0,4))&&one(l.sport,sports)&&one(l.environment,envs[l.sport])&&opt(l.notes,500)&&(
 l.sport==='Strength'?arr(l.sets,100,x=>obj(x)&&str(x.exercise,80)&&x.exercise.trim().length>0&&int(x.reps,1,200)&&n(x.load,0,2000)&&one(x.unit,['lb','kg'])&&int(x.rpe,1,10))&&l.sets.length>0:
 l.sport==='Running'?n(l.distance,.01,500)&&one(l.unit,['mi','km'])&&n(l.minutes,.1,1440)&&n(l.incline,-30,40)&&n(l.elevation,0,15000)&&int(l.rpe,1,10):
 str(l.grade,20)&&l.grade.trim().length>0&&one(l.system,['V-scale','Font','YDS','French','Other'])&&int(l.attempts,1,300)&&int(l.completed,0,l.attempts)&&int(l.minutes,1,720)&&opt(l.project,80)
 )))fail();
 if(!arr(b.plans,2000,p=>obj(p)&&id(p.id)&&day(p.created)&&(p.startsOn===undefined||isCalendarDate(p.startsOn)&&dayDifference(p.startsOn,today())<=365)&&(p.program===undefined||p.program===3&&p.sport==='Strength'&&splits.includes(p.split)&&blocks.includes(p.block)&&['Balanced',...groups].includes(p.priority))&&(p.barbellLifts===undefined||arr(p.barbellLifts,4,k=>Object.hasOwn(barbellMoves,k))&&new Set(p.barbellLifts).size===p.barbellLifts.length)&&one(p.sport,sports)&&one(p.goal,goals[p.sport])&&one(p.environment,envs[p.sport])&&one(p.level,['Beginner','Intermediate','Advanced'])&&int(p.days,1,5)&&int(p.duration,15,120)&&Array.isArray(p.weeks)&&int(p.weeks.length,2,12)&&int(p.currentWeek,0,p.weeks.length-1)&&p.weeks.every((w,i)=>obj(w)&&w.week===i+1&&bool(w.recovery)&&str(w.progression,500)&&arr(w.sessions,5,x=>str(x,500))&&w.sessions.length===p.days)))fail();
 if(!arr(b.meals,20000,x=>base(x)&&(x.planMeal===undefined||str(x.planMeal,20)&&/^\d:[0-2]$/.test(x.planMeal))&&str(x.name,120)&&int(x.servings,1,8)&&n(x.kcal,0,10000)&&['protein','carbs','fat'].every(k=>n(x[k],0,2000))))fail();
 if(!arr(b.checks,20000,x=>obj(x)&&day(x.date)&&one(x.energy,['Low','Okay','High'])&&one(x.soreness,['None','Mild','High'])&&n(x.sleep,0,24)))fail();
 if(!arr(b.measurements,20000,x=>obj(x)&&day(x.date)&&n(x.weight,20,1500)&&one(x.unit,['lb','kg'])))fail();
 if(!arr(b.photos,1000,x=>base(x)&&str(x.data,4000000)&&/^data:image\/jpeg;base64,[A-Za-z0-9+/]+={0,2}$/.test(x.data)))fail();
 if(!arr(b.shopping,20000,x=>obj(x)&&id(x.id)&&str(x.name,300)&&bool(x.done)))fail();
 if(!arr(b.mealPlan,7,(x)=>obj(x)&&int(x.day,1,7)&&arr(x.recipes,3,r=>recipes.some(q=>q.id===r))&&x.recipes.length===3))fail();
 if(p.favoriteRecipeIds!==undefined&&(!arr(p.favoriteRecipeIds,recipes.length,id=>recipes.some(r=>r.id===id))||new Set(p.favoriteRecipeIds).size!==p.favoriteRecipeIds.length))fail();
 if(p.pinnedMeals!==undefined&&(!arr(p.pinnedMeals,21,pin=>obj(pin)&&int(pin.day,1,7)&&int(pin.slot,0,2)&&recipes.some(r=>r.id===pin.recipeId&&foodEligibleForProfile(r,p))&&b.mealPlan.some(d=>d.day===pin.day&&d.recipes[pin.slot]===pin.recipeId))||new Set(p.pinnedMeals.map(pin=>pin.day+':'+pin.slot)).size!==p.pinnedMeals.length))fail();
 for(const k of ['logs','plans','meals','photos','shopping'])if(new Set(b[k].map(x=>x.id)).size!==b[k].length)fail();
 if(new Set(b.checks.map(x=>x.date)).size!==b.checks.length||new Set(b.mealPlan.map(x=>x.day)).size!==b.mealPlan.length)fail();
 return b;
}


const CLOUD_CONFIG=Object.freeze(window.STRIDE_CLOUD_CONFIG||{url:'',publishableKey:''});
function cloudEnabled(){return /^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(CLOUD_CONFIG.url||'')&&/^sb_publishable_[A-Za-z0-9_-]+$/.test(CLOUD_CONFIG.publishableKey||'')}
let cloudSession=null,cloudCopy=null,cloudRefreshPending=null,cloudPasswordRequired=false,cloudLinkPending=false,cloudAccountMessage='',cloudAuthGeneration=0,cloudRecoverySentAt=0;
const BACKUP_FORMAT='stride-summit-encrypted-v1';
const utf8=new TextEncoder(),decoder=new TextDecoder();
function toB64(bytes){let s='';for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));return btoa(s)}
function fromB64(s){if(typeof s!=='string'||s.length>8500000||!/^[A-Za-z0-9+/]+={0,2}$/.test(s))throw Error('Invalid encrypted backup');return Uint8Array.from(atob(s),c=>c.charCodeAt(0))}
async function deriveBackupKey(pass,salt){if(typeof pass!=='string'||pass.length<12||pass.length>256)throw Error('Use a passphrase of 12–256 characters');let material=await crypto.subtle.importKey('raw',utf8.encode(pass),'PBKDF2',false,['deriveKey']);return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},material,{name:'AES-GCM',length:256},false,['encrypt','decrypt'])}
async function encryptSnapshot(data,pass){const raw=utf8.encode(JSON.stringify(data));if(raw.length>5000000)throw Error('Backup is too large');const salt=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12)),key=await deriveBackupKey(pass,salt),ct=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:utf8.encode(BACKUP_FORMAT)},key,raw);return {format:BACKUP_FORMAT,salt:toB64(salt),iv:toB64(iv),ciphertext:toB64(new Uint8Array(ct))}}
async function decryptSnapshot(o,pass){if(o?.format!==BACKUP_FORMAT)throw Error('Invalid encrypted backup');let salt=fromB64(o.salt),iv=fromB64(o.iv),ct=fromB64(o.ciphertext);if(salt.length!==16||iv.length!==12||ct.length<17||ct.length>5000016)throw Error('Invalid encrypted backup');let key=await deriveBackupKey(pass,salt),raw=await crypto.subtle.decrypt({name:'AES-GCM',iv,additionalData:utf8.encode(BACKUP_FORMAT)},key,ct);return validateBackup(JSON.parse(decoder.decode(raw)))}
function downloadJSON(o,name){let u=URL.createObjectURL(new Blob([JSON.stringify(o)],{type:'application/json'})),a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
function cloudError(message,status){const e=new Error(message);e.status=status;return e}
let cloudSnapshotPending=null;
async function withCloudSnapshot(operation){
 if(cloudSnapshotPending?.generation===cloudAuthGeneration)throw Error('A cloud backup operation is already in progress. Wait for it to finish.');
 const pending={generation:cloudAuthGeneration};cloudSnapshotPending=pending;
 try{return await operation()}finally{if(cloudSnapshotPending===pending)cloudSnapshotPending=null}
}
function clearCloudSession(message=''){cloudAuthGeneration++;cloudSession=null;cloudCopy=null;cloudRefreshPending=null;cloudSnapshotPending=null;cloudPasswordRequired=false;cloudLinkPending=false;cloudAccountMessage=message}
function sessionFromResponse(r){
 if(typeof r?.access_token!=='string'||r.access_token.length<8||r.access_token.length>16000||!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(r.user?.id||''))throw Error('Invalid sign-in response');
 const expires=Number(r.expires_at),seconds=Number(r.expires_in);
 return {token:r.access_token,user:r.user.id,email:typeof r.user.email==='string'?r.user.email:'',refreshToken:typeof r.refresh_token==='string'?r.refresh_token:null,expiresAt:Number.isFinite(expires)&&expires>0?expires*1000:Number.isFinite(seconds)&&seconds>0?Date.now()+seconds*1000:null};
}
async function cloudTransport(path,method='GET',body,token){
 if(!cloudEnabled())throw Error('Cloud sync is not configured');
 const headers={apikey:CLOUD_CONFIG.publishableKey,'Content-Type':'application/json'};
 if(token){headers.Authorization='Bearer '+token;if(path.startsWith('/rest/v1/'))headers.Prefer='return=representation'}
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),20000);
 try{
  let response;
  try{response=await fetch(CLOUD_CONFIG.url+path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',credentials:'omit',redirect:'error',signal:controller.signal})}
  catch(e){throw cloudError('Cloud connection unavailable. Your local data is unchanged; reconnect and try again.',0)}
  if(!response.ok){
   if(response.status===429)throw cloudError('Too many account requests. Wait a little before trying again.',429);
   if(response.status===409)throw cloudError('Cloud copy changed. Check cloud again before uploading.',409);
   throw cloudError('Cloud request failed ('+response.status+'). Check credentials or sign in again.',response.status);
  }
  if(response.status===204)return null;
  let raw;
  try{raw=await response.text()}
  catch(e){throw cloudError('Cloud connection unavailable. Your local data is unchanged; reconnect and try again.',0)}
  try{return raw?JSON.parse(raw):null}catch(e){throw Error('Unexpected cloud response. Your local data is unchanged.')}
 }finally{clearTimeout(timeout)}
}
async function ensureCloudSession(){
 if(!cloudSession)throw Error('Sign in first');
 if(!cloudSession.expiresAt||cloudSession.expiresAt>Date.now()+30000)return;
 if(!cloudRefreshPending){
  const before=cloudSession,generation=cloudAuthGeneration;
  cloudRefreshPending=(async()=>{
   try{
    if(!before.refreshToken)throw cloudError('Expired cloud session',401);
    const r=await cloudTransport('/auth/v1/token?grant_type=refresh_token','POST',{refresh_token:before.refreshToken});
    if(cloudAuthGeneration!==generation||cloudSession!==before)throw Error('Your cloud session changed. Sign in again.');
    const next=sessionFromResponse(r);if(next.user!==before.user)throw cloudError('Unexpected cloud account',401);cloudSession=next;
   }catch(e){
    if(cloudAuthGeneration===generation&&[400,401,403].includes(e.status)){clearCloudSession('Your cloud session expired. Sign in again. Your local data is safe.');render();throw Error(cloudAccountMessage)}
    throw e;
   }
  })();
 }
 const pending=cloudRefreshPending;
 try{await pending}finally{if(cloudRefreshPending===pending)cloudRefreshPending=null}
}
async function cloudRequest(path,method='GET',body,auth=true){
 if(!auth)return cloudTransport(path,method,body);
 const account=cloudSession?.user,generation=cloudAuthGeneration;
 await ensureCloudSession();
 if(!cloudSession||cloudSession.user!==account||cloudAuthGeneration!==generation)throw Error('Your cloud session changed. Sign in again.');
 const session=cloudSession;
 try{
  const result=await cloudTransport(path,method,body,session.token);
  if(cloudSession?.user!==account||cloudAuthGeneration!==generation)throw Error('Your cloud session changed. Sign in again.');
  return result;
 }catch(e){if(e.status===401&&cloudSession===session&&cloudAuthGeneration===generation){clearCloudSession('Your cloud session expired. Sign in again. Your local data is safe.');render();throw Error(cloudAccountMessage)}throw e}
}
async function readCloud(){
 return withCloudSnapshot(async()=>{
  if(cloudPasswordRequired)throw Error('Set your account password first.');
  if(!cloudSession)throw Error('Sign in first');
  const user=cloudSession.user,generation=cloudAuthGeneration;
  const active=await cloudRequest('/rest/v1/rpc/stride_session_active','POST',{});
  if(cloudSession?.user!==user||cloudAuthGeneration!==generation)throw Error('Sign in again');
  if(active===false){clearCloudSession('Your cloud session expired. Sign in again. Your local data is safe.');render();throw Error(cloudAccountMessage)}
  if(active!==true)throw Error('Cloud session verification is unavailable. Your local data is unchanged.');
  const rows=await cloudRequest('/rest/v1/stride_snapshots?user_id=eq.'+encodeURIComponent(user)+'&select=revision,envelope,updated_at');
  if(cloudSession?.user!==user||cloudAuthGeneration!==generation)throw Error('Sign in again');
  if(!Array.isArray(rows)||rows.length>1)throw Error('Unexpected cloud response');cloudCopy=rows[0]||{revision:0};return cloudCopy;
 });
}
function cloudPasswordForm(recovery){return '<form id="cloud-password"><h3>'+(recovery?'Set your account password':'Change account password')+'</h3>'+(recovery?'':field('Current account password',input('currentPassword','password','required maxlength="128" autocomplete="current-password"')))+field('New account password',input('password','password','required minlength="12" maxlength="128" autocomplete="new-password"'))+field('Confirm new account password',input('confirmation','password','required minlength="12" maxlength="128" autocomplete="new-password"'))+'<p class="small">Use a unique password with at least 12 characters. This is separate from your backup passphrase. Changing it does not unlock encrypted backups. After saving, sign in again.</p><button class="btn full">Save account password</button></form>'}
function cloudUI(){
 if(!cloudEnabled())return '<div class="card"><h2>Secure cloud sync</h2><p>Not configured yet. Encrypted export and restore below work without an account. No information is uploaded.</p></div>';
 const notice=cloudAccountMessage?'<p class="notice" role="status">'+esc(cloudAccountMessage)+'</p>':'';
 if(cloudLinkPending)return '<div class="card"><h2>Secure cloud sync</h2><p role="status">Checking your account link…</p></div>';
 if(!cloudSession)return '<div class="card"><h2>Secure cloud sync</h2>'+notice+'<p>Optional cloud account pilot. Backups are encrypted on your device before upload; the passphrase is never sent. Sign-in is handled by Supabase. Local training does not require an account.</p><form id="cloud-login">'+field('Email',input('email','email','required maxlength="254" autocomplete="email"'))+field('Account password',input('password','password','required maxlength="128" autocomplete="current-password"'))+field('Action',select('mode',CLOUD_CONFIG.publicSignup===true?['Sign in','Create account']:['Sign in']))+(CLOUD_CONFIG.publicSignup===true?'':'<p class="small">Account pilot: existing invited accounts only. Public signup is not open yet. You can keep training and use encrypted local backups without signing in.</p>')+'<button class="btn full">Continue</button></form><details><summary>Forgot account password?</summary><form id="cloud-recovery">'+field('Account email',input('email','email','required maxlength="254" autocomplete="email"'))+'<p class="small">Request a recovery email for your existing account. Email delivery must be available for your account. Your encrypted backup passphrase cannot be reset.</p><button class="secondary full">Send recovery email</button></form></details></div>';
 if(cloudPasswordRequired)return '<div class="card"><h2>Complete account recovery</h2>'+notice+cloudPasswordForm(true)+button('Cancel and sign out','cloudLogout')+'</div>';
 return '<div class="card"><h2>Secure cloud sync</h2>'+notice+'<p>Signed in'+(cloudSession.email?' as '+esc(cloudSession.email):'')+'. Your data stays on this device unless you choose to upload an encrypted copy.</p><p class="small">Account tokens stay in memory only. Reloading or closing this tab requires sign-in again; local workouts remain available.</p>'+button('Check cloud copy','cloudCheck')+' '+button('Sign out','cloudLogout')+(cloudCopy?'<p class="small">'+(cloudCopy.revision?'Cloud revision '+cloudCopy.revision:'No cloud backup yet')+'</p><form id="cloud-sync">'+field('Backup passphrase',input('passphrase','password','required minlength="12" maxlength="256" autocomplete="off"'))+field('Action',select('mode',cloudCopy.revision?['Upload local copy','Restore cloud copy']:['Upload local copy']))+'<p class="small">The passphrase cannot be recovered. Restore replaces local data after confirmation; upload does not merge devices. Recheck after conflicts.</p><button class="btn full">Continue</button></form>'+(cloudCopy.revision?button('Delete encrypted cloud copy','cloudDelete','','secondary danger'):''):'')+'<details><summary>Account security</summary>'+cloudPasswordForm(false)+'</details><details><summary>Delete cloud account</summary><p>This permanently deletes your sign-in account and its encrypted cloud backup. Local workouts and downloaded backup files remain on your devices. Export first if you need a copy. Deleting only the cloud copy above keeps your account.</p>'+(CLOUD_CONFIG.accountDeletion===true?'<form id="cloud-account-delete">'+field('Current account password',input('password','password','required maxlength="128" autocomplete="current-password"'))+field('Type DELETE to confirm',input('confirmation','text','required pattern="DELETE" autocomplete="off"'))+'<button class="secondary danger full">Permanently delete cloud account</button></form>':'<p class="small">Self-service account deletion is not available yet. Do not open public registration until this account control is active.</p>')+'</details></div>';
}
function cloudSnapshotPath(account,copy){
 const envelope=copy?.envelope;
 if(!Number.isInteger(copy?.revision)||copy.revision<1||copy.revision>2147483647||envelope?.format!==BACKUP_FORMAT||typeof envelope.salt!=='string'||!/^[A-Za-z0-9+/]{22}==$/.test(envelope.salt)||typeof envelope.iv!=='string'||!/^[A-Za-z0-9+/]{16}$/.test(envelope.iv))throw Error('The checked cloud copy is invalid. Check cloud again before changing it.');
 // Fresh salt and IV identify the checked encrypted copy even after a delete
 // and recreation resets the row's revision. All filters apply atomically.
 const query=new URLSearchParams({user_id:'eq.'+account,revision:'eq.'+copy.revision,'envelope->>salt':'eq.'+envelope.salt,'envelope->>iv':'eq.'+envelope.iv});
 return '/rest/v1/stride_snapshots?'+query.toString();
}
async function cloudDeleteCopy(){
 return withCloudSnapshot(async()=>{
  if(!cloudSession||!cloudCopy?.revision)return;
  const account=cloudSession.user,generation=cloudAuthGeneration,copy=cloudCopy,path=cloudSnapshotPath(account,copy);
  if(!confirm('Delete the checked encrypted cloud copy? Local data stays on this device.'))return;
  const rows=await cloudRequest(path,'DELETE');
  if(cloudSession?.user!==account||cloudAuthGeneration!==generation)throw Error('Your cloud session changed. Sign in again.');
  if(!Array.isArray(rows)||rows.length!==1){cloudCopy=null;throw Error('Cloud copy changed; check again')}
  cloudCopy={revision:0};render();notify('Cloud copy deleted');
 });
}
function cloudRedirect(){return new URL('.',location.href).href}
async function cloudLogin(d){
 const signup=d.mode==='Create account';if(signup&&CLOUD_CONFIG.publicSignup!==true)throw Error('Public signup is not available yet.');
 if(signup&&(d.password.length<12||d.password.length>128))throw Error('Use an account password of 12–128 characters');
 clearCloudSession();
 const generation=cloudAuthGeneration,r=await cloudRequest(signup?'/auth/v1/signup?redirect_to='+encodeURIComponent(cloudRedirect()):'/auth/v1/token?grant_type=password','POST',{email:d.email.trim(),password:d.password},false);
 if(generation!==cloudAuthGeneration)throw Error('Your cloud session changed. Sign in again.');
 if(!r?.access_token){cloudAccountMessage='Check your email to confirm your account, then sign in.';render();notify(cloudAccountMessage);return}
 cloudSession=sessionFromResponse(r);cloudCopy=null;cloudPasswordRequired=false;cloudAccountMessage='';render();notify('Signed in');
}
async function cloudRecover(d){
 if(Date.now()-cloudRecoverySentAt<60000)throw Error('Wait one minute before requesting another recovery email.');
 const generation=cloudAuthGeneration;
 await cloudRequest('/auth/v1/recover?redirect_to='+encodeURIComponent(cloudRedirect()),'POST',{email:d.email.trim()},false);
 cloudRecoverySentAt=Date.now();
 if(generation!==cloudAuthGeneration)return;
 cloudAccountMessage='If this address has an eligible account, a recovery email has been requested. Check your inbox and spam folder. Your backup passphrase is unchanged.';render();notify('Recovery email requested');
}
async function cloudLogout(){
 const generation=cloudAuthGeneration;
 let revoked=true;try{if(cloudSession)await cloudRequest('/auth/v1/logout?scope=local','POST')}catch(e){revoked=false}
 if(generation!==cloudAuthGeneration)return;
 clearCloudSession(revoked?'':'Signed out on this device. The server could not confirm session revocation; reconnect before using this account again.');render();notify(revoked?'Signed out':'Signed out on this device');
}
async function cloudChangePassword(d){
 if(!cloudSession)throw Error('Sign in or open a new recovery link first.');
 if(d.password!==d.confirmation)throw Error('The new passwords do not match.');
 if(d.password.length<12||d.password.length>128)throw Error('Use an account password of 12–128 characters');
 const account=cloudSession.user,generation=cloudAuthGeneration;
 if(!cloudPasswordRequired){
  if(!cloudSession.email)throw Error('Sign out and sign in again before changing your password.');
  const checked=await cloudRequest('/auth/v1/token?grant_type=password','POST',{email:cloudSession.email,password:d.currentPassword},false),next=sessionFromResponse(checked);
  if(next.user!==account||cloudAuthGeneration!==generation)throw Error('Your cloud session changed. Sign in again.');cloudSession=next;
 }
 const result=await cloudRequest('/auth/v1/user','PUT',{password:d.password});
 if(result?.id!==account||cloudAuthGeneration!==generation)throw Error('Password update could not be confirmed. Sign in again.');
 try{await cloudRequest('/auth/v1/logout?scope=global','POST')}catch(e){}
 if(cloudSession?.user!==account||cloudAuthGeneration!==generation)throw Error('Your cloud session changed. Sign in again.');
 clearCloudSession('Account password updated. Sign in with your new password. Your backup passphrase and local data are unchanged.');render();notify('Account password updated');
}
async function cloudDeleteAccount(d){
 if(CLOUD_CONFIG.accountDeletion!==true||!cloudSession||cloudPasswordRequired)throw Error('Account deletion is not available.');
 if(d.confirmation!=='DELETE')throw Error('Type DELETE to confirm account deletion.');
 if(!confirm('Permanently delete your cloud account and encrypted cloud backup? Your local data and downloaded files will remain.'))return;
 const account=cloudSession.user,generation=cloudAuthGeneration;
 const result=await cloudRequest('/functions/v1/stride-delete-account','POST',{password:d.password,confirmation:d.confirmation});
 if(cloudSession?.user!==account||cloudAuthGeneration!==generation)throw Error('Your cloud session changed. Sign in again.');
 if(result?.deleted!==true)throw Error('Account deletion was not confirmed. Sign in and check your account.');
 clearCloudSession('Cloud account and encrypted cloud backup deleted. Local data and downloaded backups remain on your devices.');render();notify('Cloud account deleted');
}
async function consumeCloudLink(){
 const url=new URL(location.href),fragment=new URLSearchParams(url.hash.slice(1)),query=url.searchParams;
 const params=fragment.has('access_token')||fragment.has('error')?fragment:query;
 if(!params.has('access_token')&&!params.has('token_hash')&&!params.has('error')&&!params.has('code'))return;
 const type=params.get('type'),token=params.get('access_token'),refresh=params.get('refresh_token'),tokenHash=params.get('token_hash'),error=params.get('error'),code=params.get('code'),expires=params.get('expires_in'),expiresAt=params.get('expires_at');
 for(const key of ['access_token','refresh_token','token_hash','token','type','expires_in','expires_at','token_type','provider_token','provider_refresh_token','error','error_code','error_description','code']){fragment.delete(key);query.delete(key)}
 url.hash=fragment.toString();history.replaceState(null,'',url.pathname+(query.toString()?'?'+query.toString():'')+(url.hash||''));
 if(!cloudEnabled())return;
 clearCloudSession();
 cloudLinkPending=true;tab='Profile';render();const generation=cloudAuthGeneration;
 try{
  if(error||code||!['recovery','invite','signup','email','magiclink','email_change'].includes(type))throw Error('Invalid account link');
  let result;
  if(tokenHash){result=await cloudRequest('/auth/v1/verify','POST',{token_hash:tokenHash,type},false)}
  else{
   if(!token||!refresh||token.length>16000||refresh.length>16000)throw Error('Invalid account link');
   const user=await cloudTransport('/auth/v1/user','GET',undefined,token);
   result={access_token:token,refresh_token:refresh,expires_in:expires,expires_at:expiresAt,user};
  }
  if(generation!==cloudAuthGeneration)return;
  cloudSession=sessionFromResponse(result);cloudCopy=null;cloudPasswordRequired=['recovery','invite'].includes(type);cloudAccountMessage=cloudPasswordRequired?'Your account link was verified. Choose a new account password.':'Your account email was verified. You can use your cloud account.';
 }catch(e){if(generation===cloudAuthGeneration)cloudAccountMessage=e.status===0?'Could not verify your account link while offline. Reconnect and open the original email link again.':'This account link is invalid or expired. Request a new recovery email or sign in.';}
 finally{if(generation===cloudAuthGeneration){cloudLinkPending=false;render()}}
}
async function cloudSync(d){
 return withCloudSnapshot(async()=>{
  if(cloudPasswordRequired)throw Error('Set your account password first.');
  if(!cloudSession||!cloudCopy)throw Error('Check cloud copy first');
  const account=cloudSession.user,generation=cloudAuthGeneration,copy=cloudCopy,rev=copy.revision;
  if(d.mode==='Restore cloud copy'){
   const localToken=localSnapshotToken();
   let candidate;try{candidate=await decryptSnapshot(copy.envelope,d.passphrase)}catch(err){throw Error('Could not decrypt cloud backup. Check your passphrase.')}
   if(cloudSession?.user!==account||cloudAuthGeneration!==generation)throw Error('Your cloud session changed. Sign in again.');
   if(!confirm('Replace all local data with the encrypted cloud copy? Export current data first.'))return;
   return await withLocalMutation(()=>{if(cloudSession?.user!==account||cloudAuthGeneration!==generation){notify('Your cloud session changed. Sign in again.');return false}return replaceData(candidate,'Cloud backup restored')},localToken);
  }
  const path=rev?cloudSnapshotPath(account,copy):'/rest/v1/stride_snapshots';
  if(!confirm(rev?'Replace the checked cloud copy with this device’s data?':'Upload an encrypted copy of local data?'))return;
  const envelope=await encryptSnapshot(s,d.passphrase);
  if(cloudSession?.user!==account||cloudAuthGeneration!==generation)throw Error('Your cloud session changed. Sign in again.');
  const row={user_id:account,revision:rev+1,envelope,updated_at:new Date().toISOString()},result=rev?await cloudRequest(path,'PATCH',{revision:row.revision,envelope:row.envelope,updated_at:row.updated_at}):await cloudRequest(path,'POST',row);
  if(cloudSession?.user!==account||cloudAuthGeneration!==generation)throw Error('Your cloud session changed. Sign in again.');
  if(!Array.isArray(result)||result.length!==1){cloudCopy=null;throw Error('Cloud copy changed. Check again before uploading.')}
  cloudCopy=result[0];render();notify('Encrypted cloud copy saved');
 });
}
function replaceData(candidate,message){if(commit(()=>s=candidate,message)){clearDraft();clearEndurance();guided=null;section='plan';mealGoal=s.profile.fuelGoal||'Balanced';servings=s.profile.portionOverride||1;render();return true}return false}

function privacyNotice(){return '<div class="card"><h2>Privacy and use</h2><details><summary>What information is stored?</summary><p>Your profile, training plans, performed workouts, recovery check-ins, food preferences, optional measurements and photos are stored in this browser. Unsaved strength sessions and endurance timers also stay on this device. Local browser storage is not separately encrypted by this app. Anyone with access to your unlocked device or browser profile may be able to access it.</p></details><details><summary>Who receives information?</summary><p>The app does not run advertising trackers or AI requests. The website hosting provider receives ordinary website requests and may process technical logs. Links to outside resources are optional and subject to those providers’ privacy terms. Exercise assets are served from the app itself. When cloud sync is enabled, account credentials go to Supabase and encrypted snapshots are uploaded only when you choose. Cloud is currently '+(cloudEnabled()?'configured; review the account section for controls':'disabled')+'.</p></details><details><summary>Export and delete my information</summary><p>Export or restore your local backup, or clear all local information below. Clearing local data cannot delete any files you previously exported or copies you separately uploaded. The cloud account section lets you delete the encrypted cloud copy separately from your account. Deleting your account removes its encrypted cloud copy but does not erase local data or downloaded files. Account recovery changes your account password only; your backup passphrase is not recoverable by the app. Do not share unencrypted exports or progress photos.</p></details><details><summary>Training and nutrition safety</summary><p>For adults 18+; this is educational fitness planning, not individualized medical care. Illustrations do not replace qualified coaching. Stop activity if you experience concerning symptoms and seek appropriate care. Food examples do not guarantee allergen safety or complete nutritional adequacy. No guarantee of fitness, weight or health outcomes. Rope-climbing safety requires qualified in-person instruction.</p></details><details><summary>Subscriptions</summary><p>The current preview is free. Payments and paid plans are not active. No card data is requested by this application.</p></details><p class="small">Exercise data by <a href="https://repdb.co" rel="noopener noreferrer" target="_blank">RepDB (repdb.co)</a>; additional photography from <a href="https://github.com/yuhonas/free-exercise-db" rel="noopener noreferrer" target="_blank">Free Exercise DB</a>.</p></div>'}
function profileView(){
 const accountOpen=!!(cloudLinkPending||cloudPasswordRequired||cloudAccountMessage||cloudSession);
 return heading('YOUR BASECAMP','Profile','Make the app yours.')+`<div class="card"><form id="profile">${field('Display name',input('name','text',`maxlength="40" value="${esc(s.profile.name)}"`))}${field('Primary goal',select('goal',['General fitness','Build strength','Build muscle','Run faster','Climb better','Maintain health'],s.profile.goal))}${field('Diet preference',select('diet',['Any','Vegetarian','Vegan','Omnivore'],s.profile.diet))}${field('Ingredient exclusions (comma separated)',input('exclude','text',`maxlength="200" value="${esc(s.profile.exclude)}"`))}${field('Journey rewards',select('journey',['Enabled','Disabled'],s.profile.journey?'Enabled':'Disabled'))}<button class="btn full">Save preferences</button></form></div><form id="benchmarks-settings" class="card">${benchmarkFields()}<button class="btn full">Save strength benchmarks</button></form><form id="schedule-settings" class="card">${preferredRestFields()}<button class="btn full">Save rest days</button></form><details class="settings-group" id="backup-panel"><summary>Backup &amp; restore</summary><div class="settings-body"><p>Standalone prototype. Local-first. No analytics or AI calls. Encrypted backup is the recommended way to transfer your data, especially private photos.</p><form id="encrypted-export"><h3>Encrypted backup</h3>${field('Backup passphrase',input('passphrase','password','required minlength="12" maxlength="256" autocomplete="off"'))}<p class="small">Choose a unique passphrase. It is not saved; losing it means losing access to this encrypted backup. Backups include completed sessions, plans, settings and photos, but not an unfinished workout or running timer. Finish or save a partial session first.</p><button class="btn full">Export encrypted backup</button></form><details><summary>Other data controls</summary><p>Plain JSON is unencrypted and includes photos. Keep it private.</p><div class="chips">${button('Export JSON (includes photos)','export')}${button(s.demo?'Demo is active':'Load sample demo','demo')}${button('Clear all local data','reset','','secondary danger')}</div></details><form id="restore">${field('Restore from a JSON backup',input('backup','file','accept=".json,application/json" required'))}${field('Passphrase (encrypted backups only)',input('passphrase','password','maxlength="256" autocomplete="off"'))}<p class="small">Restoring replaces all data on this browser. Export your current data first.</p><button class="secondary full">Restore backup</button></form><span class="badge">AI coaching paused</span></div></details><details class="settings-group" id="account-panel"${accountOpen?' open':''}><summary>Account &amp; cloud</summary><div class="settings-body">${cloudUI()}</div></details><details class="settings-group" id="app-settings"><summary>App &amp; offline access</summary><div class="settings-body">${window.StridePWA?.render()||''}</div></details><details class="settings-group" id="research-panel"><summary>Research &amp; guidance</summary><div class="settings-body"><h2>Research library</h2>${refs.map(r=>`<div class="item"><a href="${r[1]}" target="_blank" rel="noopener noreferrer">${r[0]}</a><p>${r[2]}</p></div>`).join('')}<p class="small">General education, not medical advice. Seek qualified guidance for injury, medical conditions, outdoor safety and advanced plans.</p></div></details><details class="settings-group" id="privacy-panel"><summary>Privacy &amp; use</summary><div class="settings-body">${privacyNotice()}</div></details>`;
}
function workoutFormKey(){
 if(tab!=='Train'||section!=='guided'||!guided)return '';
 const p=s.plans.find(x=>x.id===guided.id),d=p?.sport==='Strength'?workoutDraft:null;
 return JSON.stringify([guided.id,guided.week,guided.slot,d?.index,d?.set,d?.exercises?.[d.index]]);
}
function focusWorkoutStep(){if(localTransaction){localTransaction.focusStep=true;return}(document.querySelector('#rest-heading')||document.querySelector('#session-summary-title')||document.querySelector('#current-exercise'))?.focus()}
function render(){
 if(localTransaction){localTransaction.render=true;return}
 const app=$('app');if(!app)return;
 if(storageConflict){app.innerHTML='<div class="card notice"><h1 tabindex="-1">Data updated in another window</h1><p>Reload to open the latest saved version. This window will not overwrite your other workout or preferences.</p>'+button('Reload latest data','reloadLatest','','btn full')+'</div>';return}
 const priorForm=section==='onboard'&&tab==='Train'?app.querySelector('#onboard'):null;
 const shared=priorForm?[...priorForm.elements].filter(x=>x.name&&!['goal','environment','fuelGoal'].includes(x.name)&&!x.disabled).map(x=>[x.name,x.value,x.checked]):[];
 const screen=tab+':'+(tab==='Train'?section:''),openPanels=app.dataset.screen===screen?[...document.querySelectorAll('#app details[id][open]')].map(x=>x.id):[];
 const disclosureStates=new Map(app.dataset.screen===screen?[...app.querySelectorAll('details[data-disclosure-key]')].map(panel=>[panel.dataset.disclosureKey,panel.open]):[]);
 const workoutKey=workoutFormKey(),form=workoutKey&&app.dataset.workout===workoutKey?app.querySelector('#guided-set, #log'):null;
 const values=form?[...form.elements].filter(el=>el.name&&el.type!=='file').map(el=>[el.name,el.value]):[];
 const active=document.activeElement,action=active?.dataset?.action,value=active?.dataset?.value,focusKey=active?.dataset?.focusKey;
 const focusForm=['recipe-search','pantry','servings','fuel-weight'].includes(active?.form?.id)?{id:active.form.id,name:active.name,start:active.selectionStart,end:active.selectionEnd}:null;
 app.innerHTML=(s.demo?'<div class="card notice small">Sample demo data is active. Do not treat it as your own history.</div>':'')+({Today:todayView,Train:trainView,Fuel:fuelView,Progress:progressView,Profile:profileView}[tab]());
 $('nav').innerHTML=tabs.map(([t,i])=>`<button class="${tab===t?'active':''}" aria-current="${tab===t?'page':'false'}" data-action="tab" data-value="${t}"><span class="ico" aria-hidden="true">${i}</span><span class="nav-label">${tabLabels[t]||t}</span></button>`).join('');
 app.dataset.screen=screen;app.dataset.workout=workoutFormKey();
 for(const id of openPanels){const panel=$(id);if(panel?.tagName==='DETAILS')panel.open=true}
 for(const panel of app.querySelectorAll('details[data-disclosure-key]')){const key=panel.dataset.disclosureKey;if(disclosureStates.has(key))panel.open=disclosureStates.get(key)}
 if(app.dataset.workout===workoutKey){const nextForm=app.querySelector('#guided-set, #log');for(const [name,val] of values){const field=nextForm?.elements.namedItem(name);if(field&&'value' in field)field.value=val}}
 for(const [name,value,checked] of shared){const el=$('onboard')?.elements.namedItem(name);if(el){el.value=value;if(el.type==='checkbox')el.checked=checked}}
 setupVisibility();
 syncOnboardingWeightBounds();
 window.StridePWA?.refresh();
 if(action){
  const controls=[...document.querySelectorAll('button[data-action]')];
  let replacement=controls.find(x=>focusKey?x.dataset.focusKey===focusKey:x.dataset.action===action&&x.dataset.value===value);
  if(!replacement&&action==='chooseSwap')replacement=controls.find(x=>x.dataset.action==='swapMenu'&&x.dataset.value===value.split(':').slice(0,2).join(':'));
  if(!replacement&&action==='recipeSearchClear')replacement=document.querySelector('#recipe-search [name="query"]');
  if(!replacement&&action==='deleteMeasurement')replacement=document.querySelector('#measurement-history>summary')||document.querySelector('#measure [name="weight"]');
  if(!replacement&&focusKey?.startsWith('favorite:library:'))replacement=document.querySelector('#recipe-library [data-action="recipeLibraryMode"][aria-pressed="true"]')||document.querySelector('#recipe-library>summary');
  replacement?.focus({preventScroll:!['chooseSwap','deleteMeasurement'].includes(action)});
 }else if(focusForm){
  const next=$(focusForm.id),replacement=focusForm.name?next?.elements.namedItem(focusForm.name):next?.querySelector('button:not([type="button"])');
  replacement?.focus({preventScroll:true});
  if(replacement?.setSelectionRange&&Number.isInteger(focusForm.start))replacement.setSelectionRange(focusForm.start,focusForm.end);
 }
}
function move(t){tab=t;render();window.scrollTo(0,0);if(localTransaction)localTransaction.focusHeading=true;else document.querySelector("#app h1")?.focus({preventScroll:true})}
function protectActivePlan(id,action){
 const p=s.plans.find(x=>x.id===id);if(!p)return false;
 const draft=workoutDraft?.id===id&&workoutDraft.records.length?workoutDraft:null;
 const timer=enduranceTimer?.id===id?enduranceTimer:null;
 const session=draft||timer;if(!session)return false;
 guided={id,week:session.week,slot:session.slot};sport=p.sport;section='guided';move('Train');
 notify(draft?'Save your completed sets or finish this workout before '+action+'.':'Finish and save this session, or reset its timer, before '+action+'.');
 return true;
}
function remove(key,id){
 if(key==='plans'&&protectActivePlan(id,'removing its plan'))return;
 if(confirm('Remove this item?')&&commit(()=>s[key]=s[key].filter(x=>x.id!==id),'Removed')){
  if(key==='plans'&&workoutDraft?.id===id)clearDraft();
  if(key==='plans'&&enduranceTimer?.id===id)clearEndurance();
 }
}
let swapped=false;const originalMealList=mealList;mealList=function(){let a=originalMealList();return swapped?a.reverse():a};
async function handleAppClick(e){let b=e.target.closest('[data-action]');if(!b)return;let a=b.dataset.action,v=b.dataset.value;if(a==='reloadLatest'){location.reload();return}if(!storageFresh()){conflictNotice();return}switch(a){case'tab':if(v==='Train'){guided=null;section='overview'}move(v);break;case'planOverview':guided=null;section='overview';move('Train');break;case'restartSkippedStrength':restartSkippedStrength();break;case'nextQuote':motivationQuote();motivationOffset++;render();break;case'onboard':guided=null;sport='Strength';section='onboard';move('Train');break;case'onboardSport':if(v===sport)break;sport=v;section='onboard';render();break;case'rescheduleMissed':{const c=calendarEntries(),r=missedWorkoutProposal(c);if(!r.proposals.length)break;if(confirm('Move only the proposed missed workouts? Other scheduled and completed workouts will remain unchanged.')){commit(()=>{s.profile.calendarMoves=r.items.filter(x=>!x.done&&x.day>=0).map(x=>({key:x.key,week:c.dates[0],day:x.day}))},'Missed workouts rescheduled')}break}case'reanchorWeek':if(!canReanchorWeek()){notify('Finish or save your active session first.');break}if(confirm('Start your training week today? Upcoming calendar moves will be recalculated, but your completed workouts and meal choices will stay saved.')){commit(()=>{s.profile.trainingWeekStart=today();delete s.profile.calendarMoves},'Training week starts today')}break;case'calendarMove':movingSession=movingSession===v?'':v;render();break;case'calendarPlace':{let [key,dayText]=v.split('|'),day=Number(dayText),c=calendarEntries(),x=c.items.find(y=>y.key===key&&!y.done);if(!x)break;const reason=calendarPlacementReason(x,day,c.items,c.dates);if(reason){notify(reason);break}movingSession='';commit(()=>{s.profile.calendarMoves=c.items.filter(y=>!y.done&&y.day>=0).map(y=>({key:y.key,week:c.dates[0],day:y.key===key?day:y.day}))},'Workout moved');break}case'calendarStart':{let x=calendarEntries().items.find(y=>y.key===v&&!y.done&&y.day>=0);if(!x)break;let p=x.p;if(p.startsOn&&p.startsOn>today()){notify('This program starts '+p.startsOn);break}if(workoutDraft?.id===p.id&&workoutDraft.week===p.currentWeek&&workoutDraft.slot===x.slot){guided={id:p.id,week:p.currentWeek,slot:x.slot};sport=p.sport;section='guided';move('Train');break}if(p.sport==='Strength'&&workoutDraft&&!abandonDraft())break;if(s.logs.some(l=>l.date===today())&&!confirm('You have already trained today. Rest if needed. Start another session?'))break;guided={id:p.id,week:p.currentWeek,slot:x.slot};sport=p.sport;section='guided';move('Train');break}case'activePlan':if(s.plans.some(p=>p.id===v))commit(()=>s.profile.activePlanId=v);break;case'start':guided=null;sport=v;section='plan';move('Train');break;case'enduranceResume':{let t=enduranceTimer,p=s.plans.find(x=>x.id===t?.id);if(!p||p.currentWeek!==t.week||doneSlots(p).has(t.slot))break;guided={id:t.id,week:t.week,slot:t.slot};sport=p.sport;section='guided';move('Train');tickEndurance();break}case'enduranceToggle':{let p=s.plans.find(x=>x.id===guided?.id);if(!p||p.sport==='Strength'||v!==p.id)break;if(!enduranceTimer||enduranceTimer.id!==p.id||enduranceTimer.week!==guided.week||enduranceTimer.slot!==guided.slot){if(enduranceTimer&&!confirm('Replace your previous session timer?'))break;clearEndurance();enduranceTimer={id:p.id,week:guided.week,slot:guided.slot,targetMinutes:adaptiveSession(p,guided.week,guided.slot).minutes,target:adaptiveSession(p,guided.week,guided.slot),elapsed:0,started:Date.now()}}else if(enduranceTimer.started){enduranceTimer.elapsed=timerElapsed();enduranceTimer.started=null;if(enduranceInterval!==null)clearInterval(enduranceInterval);enduranceInterval=null}else enduranceTimer.started=Date.now();if(enduranceTimer.started&&enduranceInterval===null)enduranceInterval=setInterval(tickEndurance,500);storeEndurance();render();tickEndurance();break}case'enduranceUse':{if(!enduranceTimer||enduranceTimer.id!==guided?.id||enduranceTimer.week!==guided.week||enduranceTimer.slot!==guided.slot)break;let el=document.querySelector('#log [name=minutes]'),ms=timerElapsed();if(!el||ms<60000){notify('Track at least one minute or enter your actual time.');break}let mins=sport==='Climbing'?Math.round(ms/60000):Math.round(ms/6000)/10;el.value=String(Math.min(Number(el.max),mins));notify('Elapsed time entered. Confirm the actual duration.');break}case'enduranceReset':if(confirm('Reset this timer?')){clearEndurance();render()}break;case'resumeDraft':{let d=workoutDraft,p=s.plans.find(x=>x.id===d?.id);if(!p||p.currentWeek!==d.week||doneSlots(p).has(d.slot))break;guided={id:d.id,week:d.week,slot:d.slot};sport=p.sport;section='guided';move('Train');restTick();break}case'guided':{if(workoutDraft&&workoutDraft.id===v){let p=s.plans.find(x=>x.id===v);if(p&&p.currentWeek===workoutDraft.week&&!doneSlots(p).has(workoutDraft.slot)){guided={id:v,week:workoutDraft.week,slot:workoutDraft.slot};sport=p.sport;section='guided';move('Train');restTick();break}}let p=s.plans.find(x=>x.id===v),j=p&&nextSlot(p);if(p?.sport==='Strength'&&workoutDraft&&!abandonDraft())break;if(!p||j===undefined)break;if(s.logs.some(l=>l.planId===p.id&&l.date===today())&&!confirm('You already completed a session in this program today. Consider resting. Continue anyway?'))break;guided={id:p.id,week:p.currentWeek,slot:j};sport=p.sport;section='guided';move('Train');break}case'sport':guided=null;sport=v;if(section==='guided'||section==='overview')section='plan';render();break;case'section':guided=null;section=v;render();break;case'guideMotion':guideMotion=!guideMotion;render();break;case'exerciseSwap':exerciseSwap=!exerciseSwap;render();break;case'restoreMove':commit(()=>{s.profile.avoidMoves=(s.profile.avoidMoves||[]).filter(n=>n!==v)},'Exercise restored');break;
case'avoidMove':{
 const d=workoutDraft,p=s.plans.find(x=>x.id===d?.id);
 if(!p||d.set!==0||d.exercises[d.index]!==v)break;
 const alt=exerciseLibrary[v][4].find(n=>muscleMap[n]?.[0]===muscleMap[v][0]&&!d.exercises.includes(n)&&!originalBarbellGuides.has(n)&&!s.profile.avoidMoves?.includes(n)&&exerciseAvailable(n,p));
 if(alt)commit(()=>{s.profile.avoidMoves=[...new Set([...(s.profile.avoidMoves||[]),v])];d.exercises[d.index]=alt;exerciseSwap=false;guideMotion=false;saveDraft()},'Swapped. Restore anytime in My Plan.');
 break}
case'chooseExercise':{let d=workoutDraft,p=s.plans.find(x=>x.id===guided?.id);if(!d||!p||d.set!==0||!exerciseLibrary[d.exercises[d.index]]?.[4].includes(v))break;if(!exerciseAvailable(v,p)||d.exercises.includes(v))break;d.exercises[d.index]=v;exerciseSwap=false;guideMotion=false;saveDraft();render();break}case'skipRest':stopRest();saveDraft();render();if(localTransaction)localTransaction.focusInput=true;else document.querySelector('#guided-set input')?.focus();break;case'skipExercise':{let d=workoutDraft,p=s.plans.find(x=>x.id===guided?.id);if(!d||!p||!confirm('Skip the remaining sets of this exercise?'))break;d.skipped+=d.target.sets-d.set;d.index++;d.set=0;exerciseSwap=false;guideMotion=false;stopRest();saveDraft();render();break}case'finishGuided':finishStrength();break;case'progressSport':prog=v;render();break;case'exercise':exerciseFilter=v;render();break;case'autoPortions':servings=1;commit(()=>delete s.profile.portionOverride,'Automatic portions enabled');break;case'mealGoal':if(!['Balanced','Higher protein','More endurance fuel'].includes(v))break;mealGoal=v;commit(()=>s.profile.fuelGoal=v);break;case'swap':swapped=!swapped;render();break;case'generateMenu':swapKey='';if(!mealList().length){notify('No matching meals. Adjust your diet or exclusions.');break}if(pinnedMeals().length===21){notify('All meals are pinned. Unpin a meal before regenerating.');break}if(s.mealPlan.length&&!confirm(pinnedMeals().length?'Regenerate the unpinned meals? Pinned meals stay in place. Your meal history stays saved.':'Replace this weekly menu? Your meal history stays saved.'))break;commit(replaceWeeklyMenu,'Weekly menu generated');break;case'favoriteRecipe':toggleFavorite(v);break;case'mealPin':{const [day,slot]=v.split(':').map(Number);toggleMealPin(day,slot);break}case'recipeSearchClear':recipeSearch='';render();break;case'recipeLibraryMode':if(['All recipes','Favorites','Breakfast','Main meals'].includes(v)){recipeLibraryMode=v;render()}break;case'swapMode':if(['Similar','Favorites','15 minutes','Budget-friendly','Pantry'].includes(v)){swapMode=v;render()}break;case'twoNightPrep':{let day=s.mealPlan.find(x=>x.day===Number(v)),r=day&&eligible().find(x=>x.id===day.recipes[2]);if(!r)break;let portion=mealPortion(r);if(confirm('Use this dinner tomorrow too? Cook '+(portion*2)+' recipe servings in total, '+portion+' for each night. Refrigerate within 2 hours (1 hour above 90°F / 32°C); if reheating, heat leftovers to 165°F / 74°C.'))twoNightPrep(Number(v));break;}case'swapMenu':{let [day,j]=v.split(':').map(Number),entry=s.mealPlan.find(x=>x.day===day);if(!entry||!Number.isInteger(j)||j<0||j>2)break;swapKey=swapKey===v?'':v;render();break}case'chooseSwap':{let [day,j,id]=v.split(':'),key=day+':'+j,entry=s.mealPlan.find(x=>x.day===Number(day)),r=entry&&recipes.find(x=>x.id===entry.recipes[Number(j)]);if(!r||!alternatives(Number(j),r).some(x=>x.id===id))break;swapKey='';changePlannedMeal(Number(day),Number(j),id);break}case'weeklyShopping':{let list=groceryItems();if(!list.length){notify('Generate a menu first.');break}if(s.shopping.length&&!confirm('Replace your shopping list with the current weekly menu? This updates all quantities and clears collected-item checkmarks.'))break;commit(()=>{s.shopping=list.map(name=>({id:uid(),name,done:false}));s.profile.shoppingSignature=grocerySignature()},'Shopping list updated');break}case'addSet':{let x=$('sets');if(x.children.length>=50){notify('Maximum 50 sets per session.');break}x.insertAdjacentHTML('beforeend',setFields(x.children.length));break}case'removeSet':{let x=$('sets');if(x.children.length>1){b.closest('.set').remove();[...x.children].forEach((el,i)=>el.querySelector('strong').textContent='Set '+(i+1))}else notify('Keep at least one set');break}case'advance':{if(protectActivePlan(v,'advancing its week'))break;if(workoutDraft?.id===v)clearDraft();let active=s.plans.find(x=>x.id===v);if(active&&doneSlots(active).size<active.days&&!confirm('Some prescribed sessions are incomplete. Skip remaining sessions and advance?'))break;guided=null;commit(()=>{let p=s.plans.find(x=>x.id===v);if(p)p.currentWeek=Math.min(p.currentWeek+1,p.weeks.length-1)},'Week advanced');break}case'deleteLog':remove('logs',v);break;case'deletePlan':remove('plans',v);break;case'deleteMeal':remove('meals',v);break;case'measurementPage':{let page=Number(v);if(Number.isInteger(page)&&page>=0){measurementPage=page;render()}break}case'deleteMeasurement':removeMeasurement(v);break;case'deletePhoto':remove('photos',v);break;case'deleteShopping':remove('shopping',v);break;case'toggleShopping':commit(()=>{let x=s.shopping.find(x=>x.id===v);if(x)x.done=!x.done});break;case'cloudCheck':try{await readCloud();render();notify('Cloud copy checked')}catch(err){render();notify(err.message)}break;case'cloudLogout':await cloudLogout();break;case'cloudDelete':try{await cloudDeleteCopy()}catch(err){render();notify(err.message)}break;case'export':{let u=URL.createObjectURL(new Blob([JSON.stringify(s,null,2)],{type:'application/json'})),l=document.createElement('a');l.href=u;l.download='stride-summit-data.json';l.click();setTimeout(()=>URL.revokeObjectURL(u),1000);break}case'reset':if(confirm('Delete all local sessions, plans, preferences and photos? Export first if needed.')){cloudCopy=null;clearDraft();clearEndurance();guided=null;section='plan';mealGoal='Balanced';servings=1;commit(()=>s=initial(),'Local data cleared')}break;case'demo':if(s.demo)return;if(s.logs.length||s.plans.length||s.photos.length||s.meals.length||s.checks.length||s.measurements.length||s.shopping.length||s.mealPlan.length){notify('Clear or export existing data before loading demo.');return}commit(()=>{s.demo=true;s.logs.push({id:uid(),date:today(),sport:'Strength',environment:'Gym',sets:[{exercise:'Bench press',reps:8,load:95,unit:'lb',rpe:7}]},{id:uid(),date:today(),sport:'Running',environment:'Road',distance:2,unit:'mi',minutes:24,incline:0,elevation:10,rpe:5},{id:uid(),date:today(),sport:'Climbing',environment:'Indoor bouldering',grade:'V2',system:'V-scale',attempts:8,completed:4,minutes:45});},'Sample data loaded');break}}
async function handleAppSubmit(e){let f=e.target;if(!f.id)return;e.preventDefault();if(!storageFresh()){conflictNotice();return}let d=Object.fromEntries(new FormData(f));if(['log','measure','photo'].includes(f.id)&&!validDate(d.date)){notify('Enter a valid date no later than today.');return}switch(f.id){case'encrypted-export':case'cloud-login':case'cloud-sync':case'cloud-recovery':case'cloud-password':case'cloud-account-delete':{let btn=f.querySelector('button');btn.disabled=true;try{if(f.id==='encrypted-export'){const payload=await encryptSnapshot(s,d.passphrase);downloadJSON(payload,'stride-summit-encrypted.json');notify('Encrypted backup exported')}else if(f.id==='cloud-login')await cloudLogin(d);else if(f.id==='cloud-recovery')await cloudRecover(d);else if(f.id==='cloud-password')await cloudChangePassword(d);else if(f.id==='cloud-account-delete')await cloudDeleteAccount(d);else await cloudSync(d)}catch(err){notify(f.id==='encrypted-export'?'Could not encrypt backup. Check passphrase and available storage.':err.message||'Cloud operation failed')}finally{f.reset();btn.disabled=false}break}case'guided-set':{let p=s.plans.find(x=>x.id===guided?.id),w=workoutDraft;if(!p||!w||w.index>=w.exercises.length||p.currentWeek!==w.week||doneSlots(p).has(w.slot))return;let t=w.target,load=num(d.load),reps=num(d.reps),rpe=num(d.rpe);if(!d.load.trim()||!Number.isFinite(load)||load<0||load>2000||!Number.isInteger(reps)||reps<1||reps>200||![5,7,9,10].includes(rpe)||!['lb','kg'].includes(d.unit))return;w.records.push({exercise:w.exercises[w.index],reps,load,unit:d.unit,rpe});w.set++;if(w.set===t.sets){w.index++;w.set=0;guideMotion=false;exerciseSwap=false}if(w.index<w.exercises.length)beginRest(t.rest);else stopRest();saveDraft();render();restTick();window.scrollTo(0,0);focusWorkoutStep();break}case'recovery':commit(()=>{s.checks=s.checks.filter(x=>x.date!==today());s.checks.push({date:today(),energy:d.energy,soreness:d.soreness,sleep:num(d.sleep)})},'Recovery saved');break;case'log':{let l={id:uid(),sport,date:d.date,environment:d.environment,notes:d.notes};if(sport==='Strength'){l.sets=[...f.querySelectorAll('.set')].map(x=>Object.fromEntries([...x.querySelectorAll('input,select')].map(y=>[y.name,y.value]))).map(x=>({...x,exercise:x.exercise.trim(),reps:num(x.reps),load:num(x.load),rpe:num(x.rpe)}));if(l.sets.some(x=>!x.exercise)){notify('Enter an exercise name');return}}else if(sport==='Running'){Object.assign(l,{distance:num(d.distance),unit:d.unit,minutes:num(d.minutes),incline:num(d.incline),elevation:num(d.elevation),rpe:num(d.rpe)})}else{if(!d.grade.trim()){notify('Enter a climbing grade');return}if(num(d.completed)>num(d.attempts)){notify('Completions cannot exceed attempts');return}Object.assign(l,{grade:d.grade.trim(),system:d.system,attempts:num(d.attempts),completed:num(d.completed),minutes:num(d.minutes),project:d.project})}if(guided){let p=s.plans.find(x=>x.id===guided.id);if(!p||p.currentWeek!==guided.week||doneSlots(p).has(guided.slot)){notify('This workout is no longer available. Return to your plan.');return}Object.assign(l,{planId:p.id,planWeek:guided.week,planSlot:guided.slot});const timerMatches=enduranceTimer?.id===l.planId&&enduranceTimer.week===l.planWeek&&enduranceTimer.slot===l.planSlot;if(commit(()=>s.logs.push(l),'Prescribed workout saved')){if(timerMatches)clearEndurance();guided=null;section='plan';move('Today');notify('Workout completed. Your plan is updated.')}}else commit(()=>s.logs.push(l),'Session saved');break}case'onboard':{if(!validStartDate(d.startDate)){notify('Choose today or a future start date within one year.');break}const restDays=readRestPreferences(d);if(restDays.length>6){notify('Leave at least one weekday available for training.');break}if(d.adult!=='yes'||!goals[sport].includes(d.goal)||!envs[sport].includes(d.environment))return;const benchmarks=readStrengthBenchmarks(d);if(!benchmarks){notify('Check the optional strength benchmark weights, reps and units.');break}let kg=d.bodyWeight.trim()?num(d.bodyWeight)/(d.weightUnit==='lb'?2.20462262:1):null;if(kg!==null&&(kg<35||kg>250||!Number.isFinite(kg))){notify('Use a body weight between 35 and 250 kg or leave it blank.');return}if(!['Balanced','Higher protein','More endurance fuel'].includes(d.fuelGoal))return;const includeMeals=d.includeMeals!=='Training only';if(includeMeals){mealGoal=d.fuelGoal;servings=1}guided=null;section='plan';if(commit(()=>{setTrainingAnchor(d.startDate,[sport,...sports.filter(sp=>sp!==sport&&Number.isInteger(num(d['extra'+sp]))&&num(d['extra'+sp])>=1&&num(d['extra'+sp])<=5&&goals[sp].includes(d['goal'+sp])&&envs[sp].includes(d['env'+sp]))]);s.profile.strengthBenchmarks=benchmarks;s.profile.preferredRestDays=restDays;if(includeMeals){if(s.profile.diet!==d.diet||s.profile.exclude!==d.exclude.trim()){s.shopping=[];delete s.profile.pinnedMeals;}s.profile={...s.profile,diet:d.diet,exclude:d.exclude.trim(),fuelGoal:d.fuelGoal,nutritionWeight:kg??s.profile.nutritionWeight??null};delete s.profile.portionOverride;}s.plans.push(buildPlan({...{goal:d.goal,level:d.level,environment:d.environment},sport,startsOn:d.startDate,...programOptions(d,sport),barbellLifts:planBarbellLifts(benchmarks,sport,d.environment),days:num(d.days),duration:num(d.duration),weeks:num(d.weeks)}));for(const sp of sports.filter(x=>x!==sport)){let days=num(d['extra'+sp]);if(Number.isInteger(days)&&days>=1&&days<=5&&goals[sp].includes(d['goal'+sp])&&envs[sp].includes(d['env'+sp]))s.plans.push(buildPlan({sport:sp,startsOn:d.startDate,...programOptions(d,sp),barbellLifts:planBarbellLifts(benchmarks,sp,d['env'+sp]),goal:d['goal'+sp],environment:d['env'+sp],level:d.level,days,duration:num(d.duration),weeks:num(d.weeks)}))}if(includeMeals)replaceWeeklyMenu()},'Program created'))move('Today');break}case'plan':{if(!validStartDate(d.startDate)){notify('Choose today or a future start date within one year.');break}const restDays=readRestPreferences(d);if(restDays.length>6){notify('Leave at least one weekday available for training.');break}const benchmarks=readStrengthBenchmarks(d);if(!benchmarks){notify('Check the optional strength benchmark weights, reps and units.');break}guided=null;commit(()=>{setTrainingAnchor(d.startDate,[sport]);s.profile.strengthBenchmarks=benchmarks;s.profile.preferredRestDays=restDays;s.plans.push(buildPlan({goal:d.goal,level:d.level,environment:d.environment,sport,startsOn:d.startDate,...programOptions(d,sport),barbellLifts:planBarbellLifts(benchmarks,sport,d.environment),days:num(d.days),duration:num(d.duration),weeks:num(d.weeks)}))},'Program generated');break}case'schedule-settings':{const restDays=readRestPreferences(d);if(restDays.length>6){notify('Leave at least one weekday available for training.');break}if(workoutDraft||enduranceTimer){notify('Finish or save your active workout before changing the calendar.');break}if(!confirm('Update preferred rest days? Upcoming sessions may be rearranged. Completed workouts will stay saved.'))break;commit(()=>{s.profile.preferredRestDays=restDays},'Preferred rest days saved');break}case'benchmarks-settings':{const benchmarks=readStrengthBenchmarks(d);if(!benchmarks){notify('Check the optional strength benchmark weights, reps and units.');break}commit(()=>s.profile.strengthBenchmarks=benchmarks,'Strength benchmarks saved');break};case'recipe-search':recipeSearch=String(d.query||'').trim().slice(0,80);render();break;case'pantry':pantryText=String(d.pantry||'').slice(0,160);render();break;case'fuel-weight':{let kg=d.bodyWeight.trim()?num(d.bodyWeight):null;if(kg!==null&&(!Number.isFinite(kg)||kg<35||kg>250))break;commit(()=>s.profile.nutritionWeight=kg,'Nutrition guidance updated');break}case'servings':{let amount=num(d.servings);if(!Number.isInteger(amount)||amount<1||amount>8){notify('Choose a whole number of recipe servings from 1 to 8.');break}servings=amount;commit(()=>s.profile.portionOverride=servings,'Portions updated');break;}case'measure':measurementPage=0;commit(()=>s.measurements.push({date:d.date,weight:num(d.weight),unit:d.unit}),'Measurement saved');break;case'profile':swapKey='';commit(()=>{if(s.profile.diet!==d.diet||s.profile.exclude!==d.exclude){s.mealPlan=[];s.shopping=[];delete s.profile.pinnedMeals;}s.profile={...s.profile,name:d.name.trim(),goal:d.goal,diet:d.diet,exclude:d.exclude,journey:d.journey==='Enabled'}},'Preferences saved');break;case'restore':{const localToken=localSnapshotToken();let file=d.backup;if(!file||!file.size||file.size>8*1024*1024){notify('Choose a JSON backup under 8 MB.');return}let candidate;try{let raw=JSON.parse(await file.text());candidate=raw?.format===BACKUP_FORMAT?await decryptSnapshot(raw,d.passphrase):validateBackup(raw)}catch(err){notify('Invalid or unsupported backup. Existing data is unchanged.');return}if(!confirm('Replace all local data with this backup? Export current data first if needed.'))return;await withLocalMutation(()=>replaceData(candidate,'Backup restored'),localToken);break}case'photo':{const localToken=localSnapshotToken();let file=d.file;if(!file||!file.type.startsWith('image/')||file.size>20*1024*1024){notify('Choose an image under 20 MB');return}let b=f.querySelector('button');b.disabled=true;try{let url=URL.createObjectURL(file),im=new Image();await new Promise((resolve,reject)=>{im.onload=resolve;im.onerror=reject;im.src=url}).finally(()=>URL.revokeObjectURL(url));let c=document.createElement('canvas'),ratio=Math.min(1,1000/Math.max(im.width,im.height));c.width=Math.max(1,Math.round(im.width*ratio));c.height=Math.max(1,Math.round(im.height*ratio));c.getContext('2d').drawImage(im,0,0,c.width,c.height);await withLocalMutation(()=>commit(()=>s.photos.push({id:uid(),date:d.date,data:c.toDataURL('image/jpeg',.72)}),'Photo saved'),localToken)}catch(err){notify('Could not read image. Try JPEG or PNG.')}finally{b.disabled=false}break}}}
const independentActions=new Set(['reloadLatest','export','cloudCheck','cloudLogout','cloudDelete','tab','planOverview','nextQuote','start','sport','section','onboard','onboardSport']);
const independentForms=new Set(['encrypted-export','cloud-login','cloud-sync','cloud-recovery','cloud-password','cloud-account-delete','restore','photo']);
const pendingAsyncForms=new WeakSet();
document.addEventListener('click',e=>{const control=e.target.closest('[data-action]');if(!control)return;if(independentActions.has(control.dataset.action)){return handleAppClick(e).catch(error=>notify(error.message||'Could not complete this action.'))}return localEvent(control,()=>handleAppClick(e))});
document.addEventListener('input',e=>{if(e.target.name==='extraStrength')setupVisibility()});
document.addEventListener('invalid',e=>{for(let el=e.target.parentElement;el;el=el.parentElement)if(el.tagName==='DETAILS')el.open=true},true);
document.addEventListener('change',e=>{if(e.target.matches('#onboard [name="weightUnit"]'))syncOnboardingWeightBounds()});
document.addEventListener('submit',e=>{const form=e.target;if(!form.id)return;e.preventDefault();if(independentForms.has(form.id)){if(pendingAsyncForms.has(form))return;pendingAsyncForms.add(form);return handleAppSubmit(e).catch(error=>notify(error.message||'Could not complete this action.')).finally(()=>pendingAsyncForms.delete(form))}return localEvent(form,()=>handleAppSubmit(e))});
restoreDraft();
loadEndurance();
render();
consumeCloudLink();
window.addEventListener('hashchange',consumeCloudLink);
window.addEventListener('storage',e=>{if(e.key===null||storageKeys.includes(e.key)){if(!storageFresh())conflictNotice()}});
