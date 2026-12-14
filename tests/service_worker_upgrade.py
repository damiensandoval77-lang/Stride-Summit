"""Real browser HTTP-cache and service-worker upgrade regression.

No request routing, cache clearing, storage injection, skipWaiting or forced
activation is used. The fixture serves actual built app assets with a week-long
HTTP cache and changes their bytes at the same URLs. A persistent mobile profile
must update after ordinary app-tab closure, then work after an offline process
restart without losing its saved workout or unfinished set.
"""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from ui_helpers import reveal, wait_local_writes
import hashlib, json, mimetypes, os, sys, threading

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_assets import build_offline_worker

APP_PATH='/Stride-Summit/'
# Historical behavior, before the HTTP-cache correction. This models users who
# already installed the old offline shell; it is not used for the new version.
LEGACY_TEMPLATE="""'use strict';
const CACHE='stride-shell-__CACHE_VERSION__',FILES=__SHELL_ASSETS__;
const urls=FILES.map(p=>new URL(p,self.registration.scope).href);
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(urls))));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('stride-shell-')&&k!==CACHE)await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin)return;const home=new URL('index.html',self.registration.scope).href;if(r.mode==='navigate'&&(u.pathname===new URL(self.registration.scope).pathname||u.pathname===new URL(home).pathname)){e.respondWith(caches.open(CACHE).then(c=>c.match(home)).then(x=>x||fetch(r)));return}if(urls.includes(u.href))e.respondWith(caches.open(CACHE).then(c=>c.match(r)).then(x=>x||fetch(r)))});
"""
TEMPLATE=(ROOT/'scripts/service-worker.template.js').read_text()
release=json.loads((ROOT/'release.json').read_text())
base={name:(ROOT/name).read_bytes() for name in release['files'] if name not in ['sw.js','stride-and-summit.html']}

def fixture(label,template):
    files=dict(base)
    files['app.js']+=('\nwindow.STRIDE_UPGRADE_FIXTURE='+json.dumps(label)+';\n').encode()
    files['app-version.js']=('window.STRIDE_APP_VERSION = '+json.dumps(('1' if label=='old' else '2')*40)+';\n').encode()
    files['index.html']=files['index.html'].replace(b'<html lang="en">',('<html lang="en" data-upgrade-shell="'+label+'">').encode())
    version,worker=build_offline_worker(files,template)
    return {'files':{**files,'sw.js':worker.encode()},'version':version}

fixtures={'old':fixture('old',LEGACY_TEMPLATE),'new':fixture('new',TEMPLATE)}
# Template-only releases must not overwrite the active worker's cache.
template_variant=fixture('new',TEMPLATE+'\n// Template-only maintenance fixture.\n')
assert template_variant['version']!=fixtures['new']['version'],'Worker-only changes must create a different cache'

class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/observer.html':
            data=b'<!doctype html><title>Upgrade observer outside app scope</title>'
            cache='no-store';mime='text/html';resource='observer.html';label=self.server.release
        elif path.startswith(APP_PATH):
            resource=path[len(APP_PATH):] or 'index.html';label=self.server.release
            data=fixtures[label]['files'].get(resource)
            if data is None:self.send_error(404);return
            cache='no-store' if resource=='sw.js' else 'public, max-age=604800, immutable'
            mime=mimetypes.guess_type(resource)[0] or 'application/octet-stream'
        else:self.send_error(404);return
        self.server.requests.append({'release':label,'resource':resource,'cache_control':self.headers.get('Cache-Control','')})
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control',cache)
        self.end_headers();self.wfile.write(data)

server=ThreadingHTTPServer(('127.0.0.1',0),FixtureHandler)
server.release='old';server.requests=[]
threading.Thread(target=server.serve_forever,daemon=True).start()
ORIGIN=f'http://127.0.0.1:{server.server_port}'
URL=ORIGIN+APP_PATH
report={'status':'failed','physical_devices':False,'network_fixture':'real HTTP server; no request interception',
        'asset_cache_control':'public, max-age=604800, immutable','source_commit':os.environ.get('GITHUB_SHA'),
        'checks':['Worker-template-only changes have a separate shell cache'],'browsers':[]}

def passed(label):
    report['checks'].append(label);print(label+' PASS',flush=True)

def act(page,action,value=None):
    selector=f'[data-action="{action}"]'+(f'[data-value="{value}"]' if value is not None else '')
    reveal(page.locator(selector).first).click()
    wait_local_writes(page)

def submit(page,form):reveal(page.locator(f'#{form} button[type=submit],#{form} button:not([type]):not([data-action])').last).click();wait_local_writes(page)

def stored(page):return page.evaluate("Object.fromEntries(['stride-summit-v1','stride-summit-draft-v2','stride-endurance-timer-v1'].map(k=>[k,localStorage.getItem(k)]))")

def attach(page,errors):
    page.set_default_timeout(20000)
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.on('dialog',lambda dialog:dialog.accept())
    return page

def open_profile(playwright,engine,device,path,offline=False):
    settings={key:value for key,value in playwright.devices[device].items() if key!='default_browser_type'}
    return getattr(playwright,engine).launch_persistent_context(str(path),**settings,offline=offline)

try:
    with sync_playwright() as p,TemporaryDirectory(prefix='stride-upgrade-') as temporary:
        for engine,device in [('chromium','Pixel 7'),('webkit','iPhone 13')]:
            label=device+' '+engine
            server.release='old';server.requests=[]
            context=None;errors=[];profile=Path(temporary)/engine
            result={'browser':label,'status':'failed','old_shell':fixtures['old']['version'],'new_shell':fixtures['new']['version']}
            report['browsers'].append(result)
            try:
                context=open_profile(p,engine,device,profile)
                page=attach(context.pages[0] if context.pages else context.new_page(),errors)
                # Prime HTTP cache before entering the app, whose production
                # installer now also runs on secure localhost. No worker can
                # intercept either request made from this outside-scope page.
                page.goto(ORIGIN+'/observer.html',wait_until='load')
                assert page.evaluate('async app=>!(await navigator.serviceWorker.getRegistration(app))',URL)
                text=page.evaluate("async url=>await (await fetch(url,{cache:'force-cache'})).text()",URL+'app.js')
                before=sum(r['resource']=='app.js' for r in server.requests)
                text=page.evaluate("async url=>await (await fetch(url,{cache:'force-cache'})).text()",URL+'app.js')
                after=sum(r['resource']=='app.js' for r in server.requests)
                assert before>=1 and before==after and 'STRIDE_UPGRADE_FIXTURE="old"' in text,'Browser HTTP cache was not successfully primed'
                passed(label+': old app bytes are in the real browser HTTP cache with fresh max-age')
                page.goto(URL,wait_until='load')
                page.wait_for_function("window.STRIDE_UPGRADE_FIXTURE==='old'")
                page.wait_for_function('!!navigator.serviceWorker.controller',timeout=60000)
                act(page,'tab','Profile');reveal(page.locator('#pwa-panel'))
                page.locator('[data-pwa-offline]').filter(has_text='Offline readiness could not be verified.').wait_for()
                assert page.locator('[data-pwa-offline]').get_attribute('data-pwa-ready')=='unknown'
                assert '1111111' in page.locator('[data-pwa-version]').inner_text()
                assert page.locator('[data-pwa-version]').get_attribute('data-pwa-version-full')=='1'*40
                passed(label+': legacy worker without status support does not claim offline readiness or a newer running version')
                act(page,'tab','Today')
                # Use actual forms for a saved workout and a separate unfinished
                # strength session; the test never seeds or restores app storage.
                act(page,'tab','Train');act(page,'start','Strength');act(page,'section','log')
                page.locator('#log [name=exercise]').first.fill('Bench press')
                page.locator('#log [name=load]').first.fill('10');submit(page,'log')
                act(page,'section','plan');submit(page,'plan');act(page,'guided')
                page.locator('#guided-set [name=load]').fill('10')
                page.locator('#guided-set [name=rpe]').select_option('7');submit(page,'guided-set')
                act(page,'skipRest')
                expected=stored(page)
                assert len(json.loads(expected['stride-summit-v1'])['logs'])==1
                assert len(json.loads(expected['stride-summit-draft-v2'])['draft']['records'])==1
                passed(label+': real workout and unfinished guided set saved before upgrade')
                old_cache='stride-shell-'+fixtures['old']['version'];new_cache='stride-shell-'+fixtures['new']['version']
                before=sum(r['resource']=='app.js' for r in server.requests)
                server.release='new'
                # Exercise the visible product control. The test only retains a
                # registration reference for observation; it never updates or
                # activates a worker through evaluate().
                act(page,'tab','Profile');reveal(page.locator('#pwa-panel'))
                page.evaluate("async()=>{window.upgradeRegistration=await navigator.serviceWorker.getRegistration()}")
                page.locator('[data-pwa-action="check-update"]').click()
                # wait_for_function polls a synchronous value. An async
                # predicate returns a truthy Promise before installation ends.
                page.wait_for_function("window.upgradeRegistration.waiting&&window.upgradeRegistration.waiting.state==='installed'",timeout=60000)
                page.locator('[data-pwa-status][data-pwa-update-state="waiting"]').wait_for()
                assert 'Finish and save your workout' in page.locator('[data-pwa-status]').inner_text()
                assert '1111111' in page.locator('[data-pwa-version]').inner_text()
                assert page.locator('[data-pwa-version]').get_attribute('data-pwa-version-full')=='1'*40
                assert page.evaluate('window.STRIDE_APP_VERSION')=='1'*40
                after=sum(r['resource']=='app.js' for r in server.requests)
                assert after>before and any(r['resource']=='app.js' and r['release']=='new' for r in server.requests),'New worker reused cached app bytes instead of requesting the new release'
                cached=page.evaluate("""async name=>{
                    const url=new URL('app.js',location.href).href;
                    const exists=await caches.has(name),cache=exists?await caches.open(name):null;
                    const response=cache?await cache.match(url):null;
                    if(!response)throw Error('Installed worker cache is incomplete: '+JSON.stringify({
                        expectedCache:name,requestURL:url,cacheExists:exists,cacheNames:await caches.keys(),
                        entries:cache?(await cache.keys()).map(request=>request.url):[],
                        waitingState:window.upgradeRegistration.waiting?.state
                    }));
                    return await response.text();
                }""",new_cache)
                assert cached==fixtures['new']['files']['app.js'].decode(),'New shell cache contains stale application bytes'
                assert page.evaluate('window.STRIDE_UPGRADE_FIXTURE')=='old'
                assert old_cache in page.evaluate('caches.keys()') and new_cache in page.evaluate('caches.keys()')
                assert stored(page)==expected
                passed(label+': visible update check announces waiting release while current version, workout and cache remain untouched')
                page.reload(wait_until='load')
                page.wait_for_function("window.STRIDE_UPGRADE_FIXTURE==='old'")
                act(page,'tab','Profile');reveal(page.locator('#pwa-panel'))
                page.locator('[data-pwa-status][data-pwa-update-state="waiting"]').wait_for()
                assert '1111111' in page.locator('[data-pwa-version]').inner_text()
                assert stored(page)==expected
                assert page.evaluate("async()=>!!(await navigator.serviceWorker.getRegistration()).waiting")
                passed(label+': ordinary reload keeps the existing worker until app tabs close')
                # An observer outside /Stride-Summit/ keeps the browser alive but
                # cannot count as an app client or activate a worker itself.
                observer=attach(context.new_page(),errors);observer.goto(ORIGIN+'/observer.html')
                observer.evaluate("async app=>{const r=await navigator.serviceWorker.getRegistration(app);window.waitingWorker=r.waiting}",URL)
                page.close()
                observer.wait_for_function("window.waitingWorker&&window.waitingWorker.state==='activated'",timeout=60000)
                page=attach(context.new_page(),errors);page.goto(URL,wait_until='load')
                page.wait_for_function("window.STRIDE_UPGRADE_FIXTURE==='new'")
                assert page.locator('html').get_attribute('data-upgrade-shell')=='new'
                act(page,'tab','Profile');reveal(page.locator('#pwa-panel'))
                page.locator('[data-pwa-offline][data-pwa-ready="true"]').wait_for()
                assert 'Offline files are saved and verified' in page.locator('[data-pwa-offline]').inner_text()
                assert '2222222' in page.locator('[data-pwa-version]').inner_text()
                assert page.locator('[data-pwa-version]').get_attribute('data-pwa-version-full')=='2'*40
                assert page.evaluate('window.STRIDE_APP_VERSION')=='2'*40
                assert stored(page)==expected
                caches=page.evaluate('caches.keys()')
                assert new_cache in caches and old_cache not in caches
                passed(label+': closing and reopening activates the verified new shell and running version without losing saved data')
                context.close();context=None
                # A genuine new browser process reuses its on-disk profile. No
                # storage_state import or cache reconstruction is performed.
                context=open_profile(p,engine,device,profile,offline=True)
                page=attach(context.pages[0] if context.pages else context.new_page(),errors)
                page.goto(URL,wait_until='domcontentloaded',timeout=45000)
                page.wait_for_function("window.STRIDE_UPGRADE_FIXTURE==='new'")
                assert page.evaluate("async()=>{try{await fetch('./offline-probe',{cache:'no-store'});return false}catch(e){return true}}"),'Network must be offline'
                assert stored(page)==expected
                act(page,'resumeDraft')
                assert page.get_by_text('1 sets completed',exact=True).count()==1
                assert len(json.loads(stored(page)['stride-summit-v1'])['logs'])==1
                assert not errors,errors
                passed(label+': new version works after offline browser-process restart and resumes the preserved set')
                result.update(status='passed',new_app_network_requests=sum(r['resource']=='app.js' and r['release']=='new' for r in server.requests),
                              old_app_sha256=hashlib.sha256(fixtures['old']['files']['app.js']).hexdigest(),
                              new_app_sha256=hashlib.sha256(fixtures['new']['files']['app.js']).hexdigest())
            finally:
                if context:context.close()
        report['status']='passed'
finally:
    server.shutdown()
    report['checked_at']=datetime.now(timezone.utc).isoformat()
    out=ROOT/'audit-results';out.mkdir(exist_ok=True)
    (out/'service-worker-upgrade.json').write_text(json.dumps(report,indent=2)+'\n')
