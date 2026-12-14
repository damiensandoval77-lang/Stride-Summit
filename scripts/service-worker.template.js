'use strict';
const CACHE='stride-shell-__CACHE_VERSION__',FILES=__SHELL_ASSETS__;
const DIGESTS=__SHELL_DIGESTS__,LENGTHS=__SHELL_LENGTHS__;
const urls=FILES.map(p=>new URL(p,self.registration.scope).href);
// A new offline shell must fetch current bytes, even while the browser's HTTP
// cache still considers an older app.js or index.html fresh. Keep activation
// waiting until all old app clients close; never replace a running workout.
self.addEventListener('install',e=>e.waitUntil((async()=>{
 let result;
 try{result=await repairShell(60000)}catch(error){result={ready:false,error:'installer-exception',exception:errorDetails(error)}}
 if(!result.ready||result.error){
  const diagnostic={...result,type:'STRIDE_INSTALL_FAILURE'};
  console.warn('Stride offline installation failed: '+JSON.stringify(diagnostic));
  for(const client of await self.clients.matchAll({type:'window',includeUncontrolled:true}).catch(()=>[]))if(client.url.startsWith(self.registration.scope))client.postMessage(diagnostic);
  throw Error('Pinned offline files could not be installed');
 }
})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('stride-shell-')&&k!==CACHE)await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin)return;const home=new URL('index.html',self.registration.scope).href;if(r.mode==='navigate'&&(u.pathname===new URL(self.registration.scope).pathname||u.pathname===new URL(home).pathname)){e.respondWith(navigationResponse());return}const index=urls.indexOf(u.href);if(index>=0)e.respondWith(shellResponse(index))});
// Bound each read by the release's exact size, then verify its bytes. Presence
// alone cannot establish readiness: a stored response may be incomplete or wrong.
async function pinnedBytes(response,path){
 if(!response?.ok)throw Error('download-failed');
 const reader=response.body?.getReader(),chunks=[];let length=0;
 if(reader){
  try{for(;;){const {done,value}=await reader.read();if(done)break;length+=value.byteLength;if(length>LENGTHS[path])throw Error('release-mismatch');chunks.push(value)}}
  catch(error){await reader.cancel().catch(()=>{});throw error}
  finally{reader.releaseLock()}
 }
 if(length!==LENGTHS[path])throw Error('release-mismatch');
 const bytes=new Uint8Array(length);let offset=0;for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.byteLength}
 const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
 if(digest!==DIGESTS[path])throw Error('release-mismatch');
 return bytes;
}
function verifiedResponse(bytes,response){
 // Fetch exposes decoded bytes, so transport encoding/length must not be
 // attached to the reconstructed verified body.
 const headers=new Headers(response.headers);headers.delete('content-encoding');headers.delete('content-length');
 return new Response(bytes,{status:200,headers});
}
function unavailableResponse(path){
 const recovery=`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Stride &amp; Summit recovery</title><body><main><h1>Offline files need attention</h1><p>This app version cannot load its verified files. Your saved workouts have not been cleared.</p><p>Connect to the internet and check for an update. When it is ready, close every Stride &amp; Summit tab or app window, then reopen the app.</p><button id="recovery-update">Check for updates</button><p id="recovery-status" role="status" aria-live="polite"></p></main><script>
const button=document.getElementById('recovery-update'),status=document.getElementById('recovery-status');
button.onclick=async()=>{button.disabled=true;status.textContent='Checking for updates…';try{const registration=await navigator.serviceWorker.getRegistration();if(!registration)throw Error();const show=()=>{status.textContent=registration.waiting?'An update is ready. Close every Stride & Summit tab or app window, then reopen the app.':registration.installing?'Downloading the update. Keep this page open.':'No update is ready yet. Reconnect and try again.';};registration.addEventListener('updatefound',()=>{registration.installing?.addEventListener('statechange',show);show();});if(!registration.waiting)await registration.update();show();}catch{status.textContent='The update check failed. Reconnect to the internet and try again.';}finally{button.disabled=false;}};
</script></body></html>`;
 return new Response(path==='index.html'?recovery:'This file is unavailable for this app version. Reconnect and reopen Stride & Summit.',{status:503,headers:{'Content-Type':path==='index.html'?'text/html; charset=utf-8':'text/plain; charset=utf-8','Cache-Control':'no-store'}});
}
const shellReads=new Map();
function errorDetails(error){return {name:String(error?.name||'Error').slice(0,40),message:String(error?.message||'').replace(/https?:\/\/\S+/g,'[URL]').slice(0,180)}}
async function loadShell(index){
 const path=FILES[index],url=urls[index];
 try{const cached=await caches.match(url,{cacheName:CACHE});if(cached)return verifiedResponse(await pinnedBytes(cached,path),cached)}catch{ /* Try the pinned network bytes below. */ }
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),20000);
 try{const response=await fetch(url,{cache:'no-store',redirect:'error',signal:controller.signal});return verifiedResponse(await pinnedBytes(response,path),response)}
 catch{return unavailableResponse(path)}
 finally{clearTimeout(timer)}
}
function shellResponse(index){
 // Concurrent reads of one shell URL share verification and network work.
 // Do not write fallback responses: only the explicit installer/repair may
 // change the offline cache. Each consumer receives its own response body.
 if(!shellReads.has(index)){
  const task=loadShell(index);shellReads.set(index,task);
  task.finally(()=>{if(shellReads.get(index)===task)shellReads.delete(index)});
 }
 return shellReads.get(index).then(response=>response.clone());
}
let navigationRead=null;
async function loadNavigation(){
 const index=FILES.indexOf('index.html');if(index<0)return unavailableResponse('index.html');
 const response=await shellResponse(index);if(!response.ok)return response;
 // Inspect the actual, verified page's external scripts, including its config
 // and data prerequisites. A valid HTML file alone would otherwise produce a
 // blank app when one essential executable cannot be recovered. Images and
 // other noncritical assets do not block the working recovery/app interface.
 const html=await response.clone().text(),dependencies=new Set();
 for(const match of html.matchAll(/<script\b[^>]*\bsrc\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s>]+))[^>]*>/gi)){
  const dependency=urls.indexOf(new URL(match[1]||match[2]||match[3],urls[index]).href);
  if(dependency<0||dependency===index)return unavailableResponse('index.html');
  dependencies.add(dependency);
 }
 const scripts=[...dependencies];let next=0,valid=true;
 async function verify(){while(valid&&next<scripts.length){const dependency=scripts[next++];if(!(await shellResponse(dependency)).ok)valid=false}}
 await Promise.all(Array.from({length:Math.min(4,scripts.length)},verify));
 return valid?response:unavailableResponse('index.html');
}
function navigationResponse(){
 if(!navigationRead){const task=loadNavigation();navigationRead=task;task.finally(()=>{if(navigationRead===task)navigationRead=null})}
 return navigationRead.then(response=>response.clone());
}
async function inspectShell(){
 let exists=false,error;const invalid=[],cacheIssues=[];
 try{
  exists=(await caches.keys()).includes(CACHE);
  if(!exists)return {cache_exists:false,ready:false,invalid:FILES.map((_,i)=>i)};
  let next=0;
  async function inspect(){while(next<urls.length){const i=next++;try{const response=await caches.match(urls[i],{cacheName:CACHE});if(!response)throw Error('missing-cache-entry');await pinnedBytes(response,FILES[i])}catch(failure){invalid.push(i);if(cacheIssues.length<8)cacheIssues.push({path:FILES[i],...errorDetails(failure)})}}}
  await Promise.all(Array.from({length:Math.min(4,urls.length)},inspect));
 }catch{error='cache-status-unavailable'}
 return {cache_exists:exists,ready:!error&&urls.length>0&&invalid.length===0,invalid,...(cacheIssues.length?{cache_issues:cacheIssues}:{}),...(error?{error}:{})};
}
let inspectionPromise=null;
async function shellStatus(fresh=false){
 // Coalesce simultaneous health probes. Repairs request a new inspection after
 // all writes, so an earlier incomplete snapshot cannot decide their result.
 if(fresh&&inspectionPromise)await inspectionPromise;
 if(!inspectionPromise)inspectionPromise=inspectShell().finally(()=>{inspectionPromise=null});
 const {invalid,...status}=await inspectionPromise;
 return {type:'STRIDE_SHELL_STATUS',cache_version:CACHE.slice('stride-shell-'.length),...status};
}
// Repair is an explicit, bounded operation. Only bytes belonging to THIS
// worker's release can enter its cache, even if hosting now serves a new app.
let repairPromise=null;
async function repairShell(timeout=20000){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
 let repaired=0,failed=0,mismatch=false;const failures=[];
 try{
  const inspection=await inspectShell();if(inspection.error)throw Error(inspection.error);
  const cache=await caches.open(CACHE),missing=inspection.invalid;
  let next=0;
  async function download(){
   while(next<missing.length&&!controller.signal.aborted){
    const i=missing[next++],path=FILES[i],url=urls[i];
    let phase='fetch';try{
     const response=await fetch(url,{cache:'no-store',redirect:'error',signal:controller.signal});
     phase='verify';
     const bytes=await pinnedBytes(response,path);
     phase='cache-put';
     await cache.put(url,verifiedResponse(bytes,response));repaired++;
    }catch(error){failed++;if(error.message==='release-mismatch')mismatch=true;if(failures.length<8)failures.push({path,phase,...errorDetails(error)})}
   }
  }
  await Promise.all(Array.from({length:Math.min(4,missing.length)},download));
  failed+=missing.length-next;
 }catch(error){failed++;failures.push({phase:'cache-inspection-or-open',...errorDetails(error)})}
 finally{clearTimeout(timer)}
 return {...await shellStatus(true),type:'STRIDE_SHELL_REPAIR',repaired,failed,...(failures.length?{failures}:{}),...(mismatch?{error:'release-mismatch'}:failed?{error:'repair-incomplete'}:{})};
}
self.addEventListener('message',e=>{
 const type=e.data?.type,port=e.ports?.[0];
 if(!port||!['STRIDE_SHELL_STATUS','STRIDE_REPAIR_SHELL'].includes(type))return;
 // The ordinary status probe stays read-only. Repair is restricted to a
 // window in this app's scope and cannot accept caller-supplied URLs.
 const allowed=type==='STRIDE_SHELL_STATUS'||e.source?.type==='window'&&e.source.url.startsWith(self.registration.scope);
 if(!allowed){port.close();return}
 e.waitUntil((async()=>{
  try{
   if(type==='STRIDE_REPAIR_SHELL'&&!repairPromise)repairPromise=repairShell().finally(()=>{repairPromise=null});
   port.postMessage(await (type==='STRIDE_SHELL_STATUS'?shellStatus():repairPromise));
  }finally{port.close()}
 })());
});
