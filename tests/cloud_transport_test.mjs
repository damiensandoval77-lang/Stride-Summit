/** Real app transport with synthetic responses; no accounts or network access. */
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {webcrypto} from 'node:crypto';

const app=readFileSync(new URL('../app.js',import.meta.url),'utf8');
const nutrition=readFileSync(new URL('../nutrition-data.js',import.meta.url),'utf8');
const connectionMessage='Cloud connection unavailable. Your local data is unchanged; reconnect and try again.';
let checks=0;

function harness(fetcher){
 const storage=new Map(),timers=new Map();let nextTimer=0;
 const schedule=(callback,delay)=>{const id=++nextTimer;timers.set(id,{callback,delay});return id;};
 const cancel=id=>timers.delete(id);
 const location={href:'https://app.example.invalid/Stride-Summit/'};
 const context={
  console,URL,URLSearchParams,TextEncoder,TextDecoder,AbortController,Response,Request,Blob,btoa,atob,crypto:webcrypto,fetch:fetcher,
  setTimeout:schedule,clearTimeout:cancel,setInterval:schedule,clearInterval:cancel,
  document:{getElementById:()=>null,addEventListener:()=>{},querySelector:()=>null},
  localStorage:{getItem:key=>storage.get(key)??null,setItem:(key,value)=>storage.set(key,String(value)),removeItem:key=>storage.delete(key)},
  location,history:{replaceState:(_a,_b,url)=>{location.href=new URL(url,location.href).href;}},
  STRIDE_CLOUD_CONFIG:{url:'https://stride-test.supabase.co',publishableKey:'sb_publishable_fixture',publicSignup:false},
  addEventListener:()=>{},scrollTo:()=>{},confirm:()=>true,
 };
 context.window=context;
 vm.createContext(context);
 vm.runInContext(nutrition,context,{filename:'nutrition-data.js'});
 vm.runInContext(app,context,{filename:'app.js'});
 return {
  request:()=>vm.runInContext("cloudTransport('/transport-fixture')",context),
  deadlineCount:()=>[...timers.values()].filter(t=>t.delay===20000).length,
  expireDeadline:()=>{for(const [id,timer] of timers)if(timer.delay===20000){timers.delete(id);timer.callback();}},
 };
}

async function bounded(promise,label){
 let timer;
 try{return await Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error(label+' did not settle within 2 seconds')),2000);})]);}
 finally{clearTimeout(timer);}
}
function passed(label){checks++;console.log('PASS '+label);}

// Explicitly advance the app's own deadline only after native Response.text()
// starts consuming the stream. No wall-clock race determines this assertion.
{
 let signal,streamController,startedReading;
 const reading=new Promise(resolve=>{startedReading=resolve;});
 const c=harness(async(_url,options)=>{
  signal=options.signal;
  const stream=new ReadableStream({
   start(controller){streamController=controller;signal.addEventListener('abort',()=>controller.error(Error('synthetic body aborted')),{once:true});},
   pull(){startedReading();},
  },{highWaterMark:0});
  return new Response(stream,{status:200});
 });
 const outcome=c.request().then(value=>({value}),error=>({error}));
 try{
  await bounded(reading,'Response body consumption');
  c.expireDeadline();
  assert.equal(signal.aborted,true,'The request deadline must remain active while the response body is stalled');
  const result=await bounded(outcome,'Aborted request');
  assert.equal(result.error?.status,0);
  assert.equal(result.error?.message,connectionMessage);
  assert.equal(c.deadlineCount(),0);
  passed('stalled response body is aborted and returns a safe connection error');
 }finally{
  // A failed regression must not leave its synthetic response unresolved.
  if(!signal?.aborted)streamController?.error(Error('fixture cleanup'));
 }
}

{
 const c=harness(async()=>new Response(JSON.stringify({safe:true}),{status:200}));
 assert.equal((await bounded(c.request(),'JSON response')).safe,true);
 assert.equal(c.deadlineCount(),0,'successful requests release their deadline');
 passed('normal JSON response succeeds and releases its deadline');
}
{
 const c=harness(async()=>new Response(null,{status:204}));
 assert.equal(await bounded(c.request(),'Empty response'),null);
 assert.equal(c.deadlineCount(),0);
 passed('204 response succeeds without a body');
}
for(const status of [401,409,429]){
 const c=harness(async()=>new Response('ignored',{status}));
 await assert.rejects(bounded(c.request(),'HTTP '+status),error=>error.status===status);
 assert.equal(c.deadlineCount(),0);
 passed('HTTP '+status+' retains its status for account/conflict handling');
}
{
 const c=harness(async()=>new Response('{',{status:200}));
 await assert.rejects(bounded(c.request(),'Malformed JSON'),error=>error.message==='Unexpected cloud response. Your local data is unchanged.');
 assert.equal(c.deadlineCount(),0);
 passed('malformed JSON remains distinct from a connection failure');
}
console.log(`${checks}/${checks} cloud transport checks passed (synthetic responses; no real network).`);
