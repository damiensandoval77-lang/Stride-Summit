'use strict';
const CACHE='stride-shell-__CACHE_VERSION__',FILES=__SHELL_ASSETS__;
const urls=FILES.map(p=>new URL(p,self.registration.scope).href);
// A new offline shell must fetch current bytes, even while the browser's HTTP
// cache still considers an older app.js or index.html fresh. Keep activation
// waiting until all old app clients close; never replace a running workout.
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(urls.map(url=>new Request(url,{cache:'reload'}))))));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('stride-shell-')&&k!==CACHE)await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin)return;const home=new URL('index.html',self.registration.scope).href;if(r.mode==='navigate'&&(u.pathname===new URL(self.registration.scope).pathname||u.pathname===new URL(home).pathname)){e.respondWith(caches.open(CACHE).then(c=>c.match(home)).then(x=>x||fetch(r)));return}if(urls.includes(u.href))e.respondWith(caches.open(CACHE).then(c=>c.match(r)).then(x=>x||fetch(r)))});
// Report only cache integrity; never inspect training data, repair caches, or
// activate a waiting worker in response to a status request.
self.addEventListener('message',e=>{if(e.data?.type!=='STRIDE_SHELL_STATUS'||!e.ports?.[0])return;const port=e.ports[0];e.waitUntil((async()=>{let exists=false,ready=false,error;try{exists=(await caches.keys()).includes(CACHE);if(exists)ready=urls.length>0&&(await Promise.all(urls.map(url=>caches.match(url,{cacheName:CACHE})))).every(Boolean)}catch{error='cache-status-unavailable'}try{port.postMessage({type:'STRIDE_SHELL_STATUS',cache_version:CACHE.slice('stride-shell-'.length),cache_exists:exists,ready,...(error?{error}:{})})}finally{port.close()}})())});
