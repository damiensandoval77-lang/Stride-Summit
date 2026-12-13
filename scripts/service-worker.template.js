'use strict';
const CACHE='stride-shell-__CACHE_VERSION__',FILES=__SHELL_ASSETS__;
const DIGESTS=__SHELL_DIGESTS__,LENGTHS=__SHELL_LENGTHS__;
const urls=FILES.map(p=>new URL(p,self.registration.scope).href);
// A new offline shell must fetch current bytes, even while the browser's HTTP
// cache still considers an older app.js or index.html fresh. Keep activation
// waiting until all old app clients close; never replace a running workout.
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(urls.map(url=>new Request(url,{cache:'reload'}))))));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('stride-shell-')&&k!==CACHE)await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin)return;const home=new URL('index.html',self.registration.scope).href;if(r.mode==='navigate'&&(u.pathname===new URL(self.registration.scope).pathname||u.pathname===new URL(home).pathname)){e.respondWith(caches.open(CACHE).then(c=>c.match(home)).then(x=>x||fetch(r)));return}if(urls.includes(u.href))e.respondWith(caches.open(CACHE).then(c=>c.match(r)).then(x=>x||fetch(r)))});
async function shellStatus(){
 let exists=false,ready=false,error;
 try{exists=(await caches.keys()).includes(CACHE);if(exists)ready=urls.length>0&&(await Promise.all(urls.map(url=>caches.match(url,{cacheName:CACHE})))).every(Boolean)}catch{error='cache-status-unavailable'}
 return {type:'STRIDE_SHELL_STATUS',cache_version:CACHE.slice('stride-shell-'.length),cache_exists:exists,ready,...(error?{error}:{})};
}
// Repair is an explicit, bounded operation. Only bytes belonging to THIS
// worker's release can enter its cache, even if hosting now serves a new app.
let repairPromise=null;
async function repairShell(){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),20000);
 let repaired=0,failed=0,mismatch=false;
 try{
  const cache=await caches.open(CACHE),missing=[];
  for(let i=0;i<urls.length;i++)if(!await cache.match(urls[i]))missing.push(i);
  let next=0;
  async function download(){
   while(next<missing.length&&!controller.signal.aborted){
    const i=missing[next++],path=FILES[i],url=urls[i];
    try{
     const response=await fetch(url,{cache:'no-store',redirect:'error',signal:controller.signal});
     if(!response.ok||!response.body)throw Error('download-failed');
     const reader=response.body.getReader(),chunks=[];let length=0;
     try{for(;;){const {done,value}=await reader.read();if(done)break;length+=value.byteLength;if(length>LENGTHS[path]){mismatch=true;throw Error('release-mismatch')}chunks.push(value)}}
     catch(error){await reader.cancel().catch(()=>{});throw error}
     finally{reader.releaseLock()}
     if(length!==LENGTHS[path]){mismatch=true;throw Error('release-mismatch')}
     const bytes=new Uint8Array(length);let offset=0;for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.byteLength}
     const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
     if(digest!==DIGESTS[path]){mismatch=true;throw Error('release-mismatch')}
     // Fetch exposes decoded bytes. Remove transport encoding/length headers
     // when constructing their verified cache response.
     const headers=new Headers(response.headers);headers.delete('content-encoding');headers.delete('content-length');
     await cache.put(url,new Response(bytes,{status:200,headers}));repaired++;
    }catch{failed++}
   }
  }
  await Promise.all(Array.from({length:Math.min(4,missing.length)},download));
  failed+=missing.length-next;
 }catch{failed++}
 finally{clearTimeout(timer)}
 return {...await shellStatus(),type:'STRIDE_SHELL_REPAIR',repaired,failed,...(mismatch?{error:'release-mismatch'}:failed?{error:'repair-incomplete'}:{})};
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
