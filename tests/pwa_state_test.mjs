/** Actual PWA controller with deterministic worker event ordering; no network. */
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const source=readFileSync(new URL('../pwa.js',import.meta.url),'utf8');
let checks=0;
const tick=()=>new Promise(resolve=>setImmediate(resolve));

async function harness(){
 const workerEvents=new Map(),registrationEvents={},containerEvents={};
 function worker(state='installing'){
  const instance={state,addEventListener:(_name,callback)=>workerEvents.set(instance,callback),
   postMessage:(_message,ports)=>ports[0].postMessage({type:'STRIDE_SHELL_STATUS',cache_version:'1234567890abcdef',cache_exists:true,ready:true})};
  return instance;
 }
 const first=worker();
 const registration={scope:'https://fixture.invalid/app/',active:null,waiting:null,installing:first,
  addEventListener:(name,callback)=>registrationEvents[name]=callback};
 const serviceWorker={controller:null,getRegistration:async()=>registration,register:async()=>registration,
  addEventListener:(name,callback)=>containerEvents[name]=callback};
 const context={URL,MessageChannel,WeakSet,Date,setTimeout,clearTimeout,
  location:new URL(registration.scope),navigator:{onLine:true,serviceWorker},
  document:{currentScript:{src:registration.scope+'pwa.js'},getElementById:()=>null,addEventListener:()=>{}},
  window:{STRIDE_APP_VERSION:'1'.repeat(40),isSecureContext:true,
   matchMedia:()=>({matches:false,addEventListener:()=>{}}),addEventListener:()=>{}}};
 vm.createContext(context);vm.runInContext(source,context,{filename:'pwa.js'});
 await tick();await tick();
 return {
  first,registration,serviceWorker,worker,
  changed:current=>workerEvents.get(current)(),
  updateFound:()=>registrationEvents.updatefound(),
  controllerChanged:()=>containerEvents.controllerchange(),
  state:()=>context.window.StridePWA.render().match(/data-pwa-update-state="([^"]+)"/)[1],
  ready:()=>context.window.StridePWA.render().match(/data-pwa-ready="([^"]+)"/)[1],
 };
}
function passed(label){checks++;console.log('PASS '+label);}

{
 const c=await harness(),replacement=c.worker();
 c.registration.installing=replacement;c.updateFound();
 assert.equal(c.state(),'installing');
 c.first.state='redundant';c.changed(c.first);
 assert.equal(c.state(),'installing','A terminal event from an older worker must not fail its replacement');
 assert.notEqual(c.ready(),'true');
 passed('older redundant worker cannot overwrite a newer installing worker');
}
{
 const c=await harness();
 c.registration.installing=null;c.first.state='redundant';c.changed(c.first);
 assert.equal(c.state(),'failed','The identity guard must preserve genuine initial-install failure reporting');
 assert.equal(c.ready(),'false');
 passed('genuine current-worker failure remains failed and unready');
}
{
 const c=await harness();
 c.registration.active=c.first;c.registration.installing=null;c.serviceWorker.controller=c.first;
 c.first.state='activated';c.changed(c.first);c.controllerChanged();
 for(let turn=0;turn<100&&c.ready()!=='true';turn++)await tick();
 assert.equal(c.ready(),'true');
 const update=c.worker();c.registration.installing=update;c.updateFound();
 assert.equal(c.state(),'installing');
 c.registration.installing=null;update.state='redundant';c.changed(update);
 assert.equal(c.state(),'error','A current update failure must be reported even while an older worker stays active');
 assert.equal(c.ready(),'true','The valid older offline shell must remain available');
 assert.equal(c.serviceWorker.controller,c.first);
 passed('current update failure reports error while preserving the older verified offline shell');
}
{
 const c=await harness();
 c.registration.installing=null;c.first.state='redundant';c.changed(c.first);
 const replacement=c.worker();c.registration.installing=replacement;c.updateFound();
 c.registration.active=replacement;c.registration.installing=null;c.serviceWorker.controller=replacement;
 replacement.state='activated';c.changed(replacement);c.controllerChanged();
 for(let turn=0;turn<100&&c.ready()!=='true';turn++)await tick();
 assert.equal(c.state(),'idle');assert.equal(c.ready(),'true');
 c.changed(c.first);
 assert.equal(c.state(),'idle');assert.equal(c.ready(),'true');
 passed('successful replacement activation reports verified readiness despite obsolete failure events');
}
console.log(`${checks}/${checks} PWA state-order checks passed (actual controller; synthetic worker events).`);
