/** Bounded concurrency/failure checks against the actual app; synthetic data only. */
import assert from 'node:assert/strict';
import {readFileSync,mkdirSync,writeFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {dirname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import vm from 'node:vm';
import {webcrypto,createHash} from 'node:crypto';
import {createIndexedDBFixture} from './indexeddb_fixture.mjs';

const app=readFileSync(new URL('../app.js',import.meta.url),'utf8');
const nutrition=readFileSync(new URL('../nutrition-data.js',import.meta.url),'utf8');
const root=fileURLToPath(new URL('..',import.meta.url));
const KEY='stride-summit-v1',A='11111111-1111-4111-8111-111111111111',B='22222222-2222-4222-8222-222222222222';
const PASS='synthetic-backup-passphrase',EMAIL_A='fixture-a@example.invalid',EMAIL_B='fixture-b@example.invalid';
const busy=/cloud backup operation is already in progress/i;
let passed=0,failed=0,overlapChecks=0,refreshRequestCount=0,callbackCount=0;const results=[];
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
const observe=promise=>Promise.resolve(promise).then(value=>({value}),error=>({error}));
const json=(value,status=200)=>new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}});
const auth=(id=A,token='fixture-token-'+id)=>({access_token:token,refresh_token:'fixture-refresh-'+id,expires_in:3600,user:{id,email:id===A?EMAIL_A:EMAIL_B}});
function fixtureData(name='Local fixture'){
 return {logs:[{id:'local-run',date:'2020-01-01',sport:'Running',environment:'Road',distance:2,unit:'mi',minutes:24,incline:0,elevation:0,rpe:5}],plans:[],meals:[{id:'local-meal',date:'2020-01-01',name:'Synthetic meal',servings:1,kcal:400,protein:20,carbs:50,fat:12}],checks:[],photos:[{id:'local-photo',date:'2020-01-01',data:'data:image/jpeg;base64,/9j/2Q=='}],measurements:[],profile:{name,goal:'General fitness',journey:true,diet:'Any',exclude:''},shopping:[],mealPlan:[],demo:false};
}
async function bounded(promise,label,ms=6000){
 let timer;
 try{return await Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error(label+' exceeded '+ms+' ms')),ms);})]);}
 finally{clearTimeout(timer);}
}
async function test(label,work){
 const start=Date.now();
 try{await bounded(work(),label);passed++;results.push({name:label,status:'passed',duration_ms:Date.now()-start});console.log('PASS '+label);}
 catch(error){failed++;results.push({name:label,status:'failed',duration_ms:Date.now()-start,error:error.message});console.error('FAIL '+label+': '+error.message);}
}
function harness(fetcher=()=>{throw Error('Unexpected synthetic request');},options={}){
 const storage=new Map([[KEY,JSON.stringify(fixtureData(options.name))]]),calls=[],timers=new Map(),toast={textContent:'',style:{}};
 let timerId=0,lockTail=Promise.resolve();
 const schedule=(callback,delay)=>{const id=++timerId;timers.set(id,{callback,delay});return id;};
 const location={href:'https://app.example.invalid/Stride-Summit/'};
 const context={
  console,URL,URLSearchParams,TextEncoder,TextDecoder,AbortController,Response,Request,Blob,btoa,atob,crypto:options.crypto||webcrypto,indexedDB:createIndexedDBFixture(),
  fetch:async(raw,request)=>{const call={url:new URL(raw),...request};calls.push(call);return fetcher(call);},
  setTimeout:schedule,clearTimeout:id=>timers.delete(id),setInterval:schedule,clearInterval:id=>timers.delete(id),
  document:{getElementById:id=>id==='toast'?toast:null,addEventListener:()=>{},querySelector:()=>null},
  localStorage:{getItem:key=>storage.get(key)??null,setItem:(key,value)=>storage.set(key,String(value)),removeItem:key=>storage.delete(key)},
  navigator:{locks:{request:(name,settings,callback)=>{
   const task=lockTail.then(()=>{if(settings.signal?.aborted)throw Error('synthetic lock request aborted');return callback({name,mode:'exclusive'});});
   lockTail=task.catch(()=>{});return task;
  }}},isSecureContext:true,
  location,history:{replaceState:(_a,_b,url)=>{location.href=new URL(url,location.href).href;}},confirm:options.confirm||(()=>true),
  STRIDE_CLOUD_CONFIG:{url:'https://stride-test.supabase.co',publishableKey:'sb_publishable_fixture',publicSignup:false,accountDeletion:true},
  addEventListener:()=>{},scrollTo:()=>{},
 };
 context.window=context;vm.createContext(context);
 vm.runInContext(nutrition,context,{filename:'nutrition-data.js'});vm.runInContext(app,context,{filename:'app.js'});
 const run=code=>vm.runInContext(code,context);
 return {
  context,storage,calls,run,toast,
  account:(id=A)=>{context.fixtureAuth=auth(id);run('cloudSession=sessionFromResponse(fixtureAuth)');},
  copy:row=>{context.fixtureRow=row;run('cloudCopy=structuredCloneForFixture(fixtureRow)');},
  local:()=>JSON.stringify({memory:JSON.parse(run('JSON.stringify(s)')),storage:[...storage]}),
  expireDeadlines:()=>{for(const [id,t] of timers)if(t.delay===20000){timers.delete(id);t.callback();}},
 };
}
// The fixture cloning primitive never replaces any product function.
const make=(fetcher,options)=>{
 const h=harness(fetcher,options);h.context.structuredCloneForFixture=value=>JSON.parse(JSON.stringify(value));return h;
};
function delayDecrypt(){
 const entered=deferred(),release=deferred();
 const subtle=new Proxy(webcrypto.subtle,{get(target,key){const value=Reflect.get(target,key,target);if(key==='decrypt')return async(...args)=>{entered.resolve();await release.promise;return target.decrypt(...args);};return typeof value==='function'?value.bind(target):value;}});
 return {entered,release,crypto:{subtle,getRandomValues:webcrypto.getRandomValues.bind(webcrypto),randomUUID:webcrypto.randomUUID.bind(webcrypto)}};
}
const seed=make(undefined,{name:'Remote fixture'});
const envelope=await bounded(seed.run(`encryptSnapshot(s,${JSON.stringify(PASS)})`),'Seed encryption');
const row=(revision=1,body=envelope)=>({revision,envelope:body,updated_at:'2026-01-01T00:00:00Z'});
const action={check:'readCloud()',upload:`cloudSync({mode:'Upload local copy',passphrase:${JSON.stringify(PASS)}})`,remove:'cloudDeleteCopy()',restore:`cloudSync({mode:'Restore cloud copy',passphrase:${JSON.stringify(PASS)}})`};

// Every pair includes real async work. The first operation retains ownership;
// overlapping work must not issue a second request or mutate local data.
for(const first of Object.keys(action)){
 await test(first+' excludes all four overlapping snapshot operations',async()=>{
  const entered=deferred(),release=deferred(),cryptoGate=delayDecrypt();
  const c=make(async call=>{
   if(call.url.pathname.endsWith('/stride_session_active'))return json(true);
   assert.equal(call.url.pathname,'/rest/v1/stride_snapshots');entered.resolve();await release.promise;
   if(call.method==='PATCH')return json([row(2,JSON.parse(call.body).envelope)]);
   return json([row()]);
  },{crypto:first==='restore'?cryptoGate.crypto:webcrypto,confirm:()=>first!=='restore'});
  c.account();c.copy(row());const before=c.local(),owner=observe(c.run(action[first]));
  try{
   await bounded(first==='restore'?cryptoGate.entered.promise:entered.promise,'First '+first+' operation');
   const requestCount=c.calls.length;
   for(const next of Object.keys(action)){
    const result=await bounded(observe(c.run(action[next])),'Overlapping '+next);
    assert.match(result.error?.message||'',busy,next+' must reject while '+first+' is pending');
    assert.equal(c.calls.length,requestCount,'overlap must not dispatch a request');
    assert.equal(c.local(),before,'overlap must preserve all local records');
    overlapChecks++;
   }
  }finally{release.resolve();cryptoGate.release.resolve();}
  const result=await bounded(owner,'First operation completion');assert.equal(result.error,undefined);
  assert.equal(c.local(),before);
 });
}

await test('20 simultaneous authenticated requests share one token refresh',async()=>{
 const entered=deferred(),release=deferred();let refreshes=0;
 const c=make(async call=>{
  if(call.url.pathname==='/auth/v1/token'){refreshes++;entered.resolve();await release.promise;return json(auth(A,'fixture-refreshed-A'));}
  assert.equal(call.headers.Authorization,'Bearer fixture-refreshed-A');return json(true);
 });
 c.account();c.run('cloudSession.expiresAt=1');const before=c.local();
 const work=Array.from({length:20},()=>{refreshRequestCount++;return observe(c.run("cloudRequest('/rest/v1/rpc/stride_session_active','POST',{})"));});
 await bounded(entered.promise,'Refresh dispatch');assert.equal(refreshes,1);release.resolve();
 const results=await Promise.all(work);assert.ok(results.every(r=>r.value===true&&!r.error));assert.equal(refreshes,1);assert.equal(c.local(),before);
});

for(const oldStatus of [200,400])await test('late refresh '+oldStatus+' cannot replace a newer login',async()=>{
 const entered=deferred(),release=deferred();
 const c=make(async call=>{
  if(call.url.searchParams.get('grant_type')==='refresh_token'){entered.resolve();await release.promise;return json(oldStatus===200?auth(A):{},oldStatus);}
  assert.equal(call.url.searchParams.get('grant_type'),'password');return json(auth(B));
 });
 c.account();c.run('cloudSession.expiresAt=1');const before=c.local();
 const old=observe(c.run("cloudRequest('/rest/v1/rpc/stride_session_active','POST',{})"));await bounded(entered.promise,'Old refresh');
 await c.run(`cloudLogin({email:${JSON.stringify(EMAIL_B)},password:'synthetic-password',mode:'Sign in'})`);
 release.resolve();assert.ok((await old).error);assert.equal(c.run('cloudSession.user'),B);assert.equal(c.local(),before);
 assert.equal(c.calls.length,2,'old request must stop before querying snapshots');
});

await test('wrong-account refresh is rejected without changing local data',async()=>{
 const c=make(async()=>json(auth(B)));c.account();c.run('cloudSession.expiresAt=1');const before=c.local();
 const result=await observe(c.run("cloudRequest('/rest/v1/rpc/stride_session_active','POST',{})"));
 assert.ok(result.error);assert.equal(c.run('cloudSession'),null);assert.equal(c.calls.length,1);assert.equal(c.local(),before);
});

await test('eight out-of-order recovery callbacks preserve the newest owner',async()=>{
 const pending=[];const c=make(call=>new Promise(resolve=>pending.push({resolve,call})));const before=c.local(),work=[];
 for(let i=0;i<8;i++){
  c.context.location.href='https://app.example.invalid/Stride-Summit/#access_token=fixture-token-'+i+'&refresh_token=fixture-refresh-'+i+'&type=recovery&expires_in=3600';
  work.push(observe(c.run('consumeCloudLink()')));
  callbackCount++;
  assert.equal(new URL(c.context.location.href).hash,'','callback credentials are removed from URL immediately');
 }
 for(const i of [2,0,6,1,4,3,5]){pending[i].resolve(json({id:A,email:EMAIL_A}));await work[i];assert.equal(c.run('cloudLinkPending'),true);assert.equal(c.run('cloudSession'),null);}
 pending[7].resolve(json({id:B,email:EMAIL_B}));await work[7];assert.equal(c.run('cloudSession.user'),B);assert.equal(c.run('cloudPasswordRequired'),true);assert.equal(c.run('cloudLinkPending'),false);assert.equal(c.local(),before);
});

await test('late logout cannot clear a newer login or local records',async()=>{
 const entered=deferred(),release=deferred();
 const c=make(async call=>{
  if(call.url.pathname==='/auth/v1/logout'){entered.resolve();await release.promise;return new Response(null,{status:204});}
  return json(auth(B));
 });
 c.account();const before=c.local(),old=observe(c.run('cloudLogout()'));await entered.promise;
 await c.run(`cloudLogin({email:${JSON.stringify(EMAIL_B)},password:'synthetic-password',mode:'Sign in'})`);
 release.resolve();await old;assert.equal(c.run('cloudSession.user'),B);assert.equal(c.local(),before);
});

await test('old-account check cannot publish or release a new-account operation',async()=>{
 const enteredA=deferred(),enteredB=deferred(),releaseA=deferred(),releaseB=deferred();
 const c=make(async call=>{
  if(call.url.pathname==='/auth/v1/token')return json(auth(B));
  if(call.url.pathname.endsWith('/stride_session_active'))return json(true);
  const isA=call.headers.Authorization==='Bearer '+auth(A).access_token;
  (isA?enteredA:enteredB).resolve();await (isA?releaseA:releaseB).promise;return json([row(isA?1:2)]);
 });
 c.account();c.copy(row());const before=c.local(),old=observe(c.run('readCloud()'));await enteredA.promise;
 await c.run(`cloudLogin({email:${JSON.stringify(EMAIL_B)},password:'synthetic-password',mode:'Sign in'})`);
 const fresh=observe(c.run('readCloud()'));await enteredB.promise;releaseA.resolve();assert.ok((await old).error);
 const duplicate=await observe(c.run('readCloud()'));assert.match(duplicate.error?.message||'',busy);
 releaseB.resolve();assert.equal((await fresh).error,undefined);assert.equal(c.run('cloudCopy.revision'),2);assert.equal(c.run('cloudSession.user'),B);assert.equal(c.local(),before);
});

await test('partial response timeout preserves records and releases snapshot ownership',async()=>{
 const reading=deferred();let attempts=0,bodyController;
 const c=make(async call=>{
  if(call.url.pathname.endsWith('/stride_session_active'))return json(true);
  if(++attempts>1)return json([row(2)]);
  let sent=false;
  return new Response(new ReadableStream({
   start(controller){bodyController=controller;call.signal.addEventListener('abort',()=>controller.error(Error('synthetic timeout')),{once:true});},
   pull(controller){if(!sent){sent=true;controller.enqueue(new TextEncoder().encode('[{"revision":'));}else reading.resolve();},
  },{highWaterMark:0}));
 });
 c.account();c.copy(row());const before=c.local(),pending=observe(c.run('readCloud()'));
 try{await reading.promise;c.expireDeadlines();const result=await pending;assert.equal(result.error?.status,0);assert.equal(c.run('cloudCopy.revision'),1);assert.equal(c.local(),before);await c.run('readCloud()');assert.equal(c.run('cloudCopy.revision'),2);}
 finally{bodyController?.error(Error('fixture cleanup'));}
});

await test('truncated JSON cannot promote a copy and a later check recovers',async()=>{
 let attempts=0;
 const c=make(async call=>call.url.pathname.endsWith('/stride_session_active')?json(true):++attempts===1?new Response('[{"revision":'):json([row(2)]));
 c.account();c.copy(row());const before=c.local();const result=await observe(c.run('readCloud()'));
 assert.match(result.error?.message||'',/Unexpected cloud response/);assert.equal(c.run('cloudCopy.revision'),1);assert.equal(c.local(),before);
 await c.run('readCloud()');assert.equal(c.run('cloudCopy.revision'),2);
});

const invalidEnvelopes=[
 ['missing envelope',null],['wrong format',{...envelope,format:'unknown'}],['invalid salt',{...envelope,salt:'AA=='}],['invalid IV',{...envelope,iv:'AA=='}],
 ['invalid base64',{...envelope,ciphertext:'not base64!'}],['base64 text limit',{...envelope,ciphertext:'A'.repeat(8500001)}],
 ['decoded ciphertext limit',{...envelope,ciphertext:Buffer.alloc(5000017).toString('base64')}],
];
const corrupted=Buffer.from(envelope.ciphertext,'base64');corrupted[corrupted.length-1]^=1;
invalidEnvelopes.push(['authenticated ciphertext tamper',{...envelope,ciphertext:corrupted.toString('base64')}]);
for(const [label,invalid] of invalidEnvelopes)await test('restore rejects '+label+' without changing local records',async()=>{
 const c=make();c.account();c.copy(row(1,invalid));const before=c.local();
 const result=await observe(c.run(action.restore));assert.match(result.error?.message||'',/Could not decrypt cloud backup/);assert.equal(c.local(),before);assert.equal(c.calls.length,0);
});
await test('wrong backup passphrase preserves local records',async()=>{
 const c=make();c.account();c.copy(row());const before=c.local();
 const result=await observe(c.run("cloudSync({mode:'Restore cloud copy',passphrase:'wrong-synthetic-passphrase'})"));assert.ok(result.error);assert.equal(c.local(),before);
});
await test('authenticated but invalid backup structure preserves local records',async()=>{
 const invalid=await seed.run(`encryptSnapshot({unexpected:true},${JSON.stringify(PASS)})`),c=make();c.account();c.copy(row(1,invalid));const before=c.local();
 const result=await observe(c.run(action.restore));assert.ok(result.error);assert.equal(c.local(),before);
});

await test('local edits saved during cloud decrypt survive the rejected restore',async()=>{
 const gate=delayDecrypt(),c=make(undefined,{crypto:gate.crypto});c.account();c.copy(row());
 const pending=observe(c.run(action.restore));await gate.entered.promise;
 await c.run("withLocalMutation(()=>commit(()=>{s.profile.name='Saved while decrypting';s.logs.push({...s.logs[0],id:'new-local-run'})}))");
 const edited=c.local();gate.release.resolve();const result=await pending;
 assert.ok(result.error||result.value===false,'a changed local baseline must reject restore');assert.equal(c.local(),edited);assert.equal(c.run('s.logs.length'),2);
});
await test('a newer login cancels a restore waiting for the local write lock',async()=>{
 const entered=deferred(),release=deferred(),c=make(async()=>json(auth(B)));c.account();c.copy(row());const before=c.local();
 c.context.navigator.locks.request=async(name,settings,callback)=>{entered.resolve();await release.promise;return callback({name,mode:'exclusive'});};
 const pending=observe(c.run(action.restore));await entered.promise;
 await c.run(`cloudLogin({email:${JSON.stringify(EMAIL_B)},password:'synthetic-password',mode:'Sign in'})`);
 release.resolve();const result=await pending;
 assert.ok(result.error||result.value===false,'an old-account restore must cancel after a new login');assert.equal(c.run('cloudSession.user'),B);assert.equal(c.local(),before);
});
await test('another window write during cloud decrypt survives the rejected restore',async()=>{
 const gate=delayDecrypt(),c=make(undefined,{crypto:gate.crypto});c.account();c.copy(row());
 const pending=observe(c.run(action.restore));await gate.entered.promise;
 const newer=fixtureData('Saved in another window');newer.logs.push({...newer.logs[0],id:'other-window-run'});const serialized=JSON.stringify(newer);c.storage.set(KEY,serialized);
 gate.release.resolve();const result=await pending;assert.ok(result.error||result.value===false);assert.equal(c.storage.get(KEY),serialized);
});
await test('failed final restore write preserves local state and unfinished draft storage',async()=>{
 const c=make();c.account();c.copy(row());c.storage.set('stride-summit-draft-v2','synthetic unfinished workout');
 c.run("storageBaseline.set('stride-summit-draft-v2',localStorage.getItem('stride-summit-draft-v2'))");const before=c.local();
 c.context.localStorage.setItem=()=>{throw Error('synthetic quota exhaustion');};
 const result=await observe(c.run(action.restore));assert.ok(result.error||result.value===false);assert.equal(c.local(),before);
});

let sourceCommit=process.env.STRIDE_SOURCE_COMMIT||process.env.GITHUB_SHA||null,sourceAppModified=null;
if(!sourceCommit){try{sourceCommit=execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8',stdio:['ignore','pipe','ignore']}).trim();}catch{}}
try{execFileSync('git',['diff','--quiet','HEAD','--','app.js'],{cwd:root,stdio:'ignore'});sourceAppModified=false;}catch(error){if(error.status===1)sourceAppModified=true;}
const report={source_commit:sourceCommit,source_app_sha256:createHash('sha256').update(app).digest('hex'),source_app_modified:sourceAppModified,completed_at:new Date().toISOString(),passed,failed,total:passed+failed,snapshot_overlap_combinations:overlapChecks,concurrent_refresh_requests:refreshRequestCount,reordered_recovery_callbacks:callbackCount,synthetic_services:true,indexeddb_fixture:'Asynchronous API fixture; native storage concurrency is tested separately',hosted_account_acceptance:false,results};
const reportPath=resolve(process.env.CLOUD_STRESS_REPORT_PATH||resolve(root,'audit-results/cloud-stress.json'));
mkdirSync(dirname(reportPath),{recursive:true});writeFileSync(reportPath,JSON.stringify(report,null,2)+'\n');
console.log(`${passed}/${passed+failed} cloud stress scenarios passed (synthetic services; no hosted account acceptance).`);
if(failed)process.exitCode=1;
