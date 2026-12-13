'use strict';
const CACHE='stride-shell-__CACHE_VERSION__',FILES=__SHELL_ASSETS__;
const urls=FILES.map(p=>new URL(p,self.registration.scope).href);
// A new offline shell must fetch current bytes, even while the browser's HTTP
// cache still considers an older app.js or index.html fresh. Keep activation
// waiting until all old app clients close; never replace a running workout.
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(urls.map(url=>new Request(url,{cache:'reload'}))))));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('stride-shell-')&&k!==CACHE)await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin)return;const home=new URL('index.html',self.registration.scope).href;if(r.mode==='navigate'&&(u.pathname===new URL(self.registration.scope).pathname||u.pathname===new URL(home).pathname)){e.respondWith(caches.open(CACHE).then(c=>c.match(home)).then(x=>x||fetch(r)));return}if(urls.includes(u.href))e.respondWith(caches.open(CACHE).then(c=>c.match(r)).then(x=>x||fetch(r)))});
