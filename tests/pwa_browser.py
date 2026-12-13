"""Real browser checks for install help and truthful offline/update status.

Uses actual HTTP responses and service workers, with no request interception.
The negative cache test deletes exactly one static exercise image in its isolated
test context; it never changes workout storage or the upgrade-regression cache.
"""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from ui_helpers import reveal
import json, mimetypes, os, re, threading

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'audit-results'
release=json.loads((ROOT/'release.json').read_text())
files={name:(ROOT/name).read_bytes() for name in release['files']}
asset=next(name for name in sorted(files) if name.startswith('assets/') and name.endswith('.jpg'))
report={'status':'failed','physical_devices':False,'source_commit':os.environ.get('GITHUB_SHA'),
        'network_fixture':'real HTTP server; no request interception','checks':[],'browsers':[]}


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        resource=urlsplit(self.path).path.lstrip('/') or 'index.html'
        if resource not in files:self.send_error(404);return
        if resource==self.server.blocked_asset:
            self.server.blocked_started.set()
            self.server.release_block.wait(timeout=20)
            self.send_error(503,'Synthetic offline-install failure');return
        self.server.requests.append(resource)
        data=self.server.overrides.get(resource,files[resource])
        self.send_response(200)
        self.send_header('Content-Type',mimetypes.guess_type(resource)[0] or 'application/octet-stream')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.end_headers();self.wfile.write(data)


server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
server.blocked_asset=None
server.blocked_started=threading.Event()
server.release_block=threading.Event()
server.overrides={}
server.requests=[]
threading.Thread(target=server.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{server.server_port}/'


def passed(label):
    report['checks'].append(label);print(label+' PASS',flush=True)


def profile(page):
    page.locator('[data-action="tab"][data-value="Profile"]').click()
    reveal(page.locator('#pwa-panel'))


def ready(page,value):
    page.locator(f'[data-pwa-offline][data-pwa-ready="{value}"]').wait_for(timeout=60000)


def update_state(page,value):
    page.locator(f'[data-pwa-status][data-pwa-update-state="{value}"]').wait_for(timeout=60000)


def shell_status(page):
    return page.evaluate("""() => new Promise((resolve,reject)=>{
        const worker=navigator.serviceWorker.controller;
        if(!worker){reject(Error('Expected a controlling service worker'));return;}
        const channel=new MessageChannel();
        const timer=setTimeout(()=>{channel.port1.close();reject(Error('Worker status timed out'));},6000);
        channel.port1.onmessage=event=>{clearTimeout(timer);channel.port1.close();resolve(event.data);};
        worker.postMessage({type:'STRIDE_SHELL_STATUS'},[channel.port2]);
    })""")


try:
    with sync_playwright() as p:
        for engine,device in [('chromium','Pixel 7'),('webkit','iPhone 13')]:
            browser=getattr(p,engine).launch()
            context=None;page=None;errors=[]
            label=device+' '+engine
            result={'browser':label,'status':'failed'};report['browsers'].append(result)
            def opened():
                current=context.new_page()
                current.set_default_timeout(15000)
                current.on('pageerror',lambda error:errors.append(str(error)))
                return current
            try:
                # A held HTTP response makes the cold-install state observable
                # before a real failed precache response makes install redundant.
                server.blocked_asset=asset
                server.overrides.clear()
                server.blocked_started.clear();server.release_block.clear()
                context=browser.new_context(**p.devices[device]);page=opened()
                page.goto(URL,wait_until='domcontentloaded');profile(page)
                assert server.blocked_started.wait(timeout=10),'Installer did not request the required exercise image'
                assert page.locator('[data-pwa-offline]').get_attribute('data-pwa-ready')!='true'
                assert not page.evaluate('!!navigator.serviceWorker.controller')
                passed(label+': cold incomplete installation does not claim offline readiness')
                page.evaluate('async()=>{window.coldRegistration=await navigator.serviceWorker.getRegistration()}')
                server.release_block.set()
                page.wait_for_function('!window.coldRegistration?.installing||window.coldRegistration.installing.state==="redundant"')
                page.locator('[data-pwa-status][data-pwa-update-state="failed"], [data-pwa-status][data-pwa-update-state="error"]').wait_for()
                assert page.locator('[data-pwa-offline]').get_attribute('data-pwa-ready')!='true'
                assert not page.evaluate('!!navigator.serviceWorker.controller')
                passed(label+': failed required-asset download remains visibly unready')
                context.close();context=None

                # A separate clean context performs a complete real install.
                server.blocked_asset=None
                context=browser.new_context(**p.devices[device]);page=opened()
                page.goto(URL,wait_until='domcontentloaded');profile(page);ready(page,'true')
                status=shell_status(page)
                assert status['type']=='STRIDE_SHELL_STATUS' and status['cache_exists'] is True and status['ready'] is True
                assert re.fullmatch(r'[0-9a-f]{16}',status['cache_version'])
                assert 'saved and verified' in page.locator('[data-pwa-offline]').inner_text()
                passed(label+': offline-ready UI is backed by the controlling worker and complete cache')

                version=page.evaluate('window.STRIDE_APP_VERSION')
                version_node=page.locator('[data-pwa-version]')
                assert version==release['commit'] and version_node.get_attribute('data-pwa-version-full')==version
                assert version_node.inner_text()==version[:8]
                help=page.locator('details[data-pwa-install-help]')
                help.locator('summary').click()
                apple_help=help.locator('p').filter(has_text=re.compile(r'^On iPhone or iPad,'))
                assert apple_help.is_visible()
                assert 'Add to Home Screen' in apple_help.inner_text() and 'Open as Web App' in apple_help.inner_text()
                if engine=='webkit':assert 'iPhone or iPad' in help.locator('p').first.inner_text()
                assert 'browser tab' in page.locator('[data-pwa-install-state]').inner_text()
                passed(label+': running version and visible device installation instructions are accurate')

                name=page.locator('#profile [name="name"]')
                name.fill('Unsaved synthetic device name')
                original=page.evaluate('Object.fromEntries(Object.entries(localStorage))')
                page.locator('[data-pwa-action="check-update"]').click();update_state(page,'checked');ready(page,'true')
                assert name.input_value()=='Unsaved synthetic device name'
                assert page.evaluate('Object.fromEntries(Object.entries(localStorage))')==original
                assert page.locator('[data-pwa-version]').get_attribute('data-pwa-version-full')==version
                assert page.locator('[data-pwa-version]').inner_text()==version[:8]
                passed(label+': visible update check preserves the unsaved profile form and stored data')

                context.set_offline(True)
                assert page.evaluate("async()=>{try{await fetch('./offline-probe',{cache:'no-store'});return false}catch{return true}}")
                page.locator('[data-pwa-action="check-update"]').click();update_state(page,'offline');ready(page,'true')
                assert 'Reconnect to check for updates' in page.locator('[data-pwa-status]').inner_text()
                assert 'offline' in page.locator('[data-pwa-network]').inner_text()
                passed(label+': offline update request reports disconnection while the verified cache remains available')

                # Remove one static image only. Workout storage is untouched.
                # The explicit repair must reject different bytes, then recover
                # this unchanged release when its pinned original is available.
                cache_name='stride-shell-'+status['cache_version']
                page.evaluate('window.repairWorker=navigator.serviceWorker.controller')
                removed=page.evaluate("""async ({name,asset})=>{
                    if(!await caches.has(name))throw Error('Expected existing offline cache');
                    const cache=await caches.open(name),before=(await cache.keys()).length;
                    const deleted=await cache.delete(new URL(asset,location.href).href);
                    return {deleted,before,after:(await cache.keys()).length};
                }""",{'name':cache_name,'asset':asset})
                assert removed['deleted'] and removed['after']==removed['before']-1
                page.locator('[data-pwa-action="check-update"]').click();update_state(page,'offline');ready(page,'false')
                missing=shell_status(page)
                assert missing['cache_exists'] is True and missing['ready'] is False
                assert 'incomplete' in page.locator('[data-pwa-offline]').inner_text()
                assert name.input_value()=='Unsaved synthetic device name'
                assert page.evaluate('Object.fromEntries(Object.entries(localStorage))')==original
                passed(label+': a missing static cache entry cannot produce offline-ready or successful-update claims')

                context.set_offline(False)
                changed=bytearray(files[asset]);changed[-1]^=1
                server.overrides[asset]=bytes(changed) # Same length; digest must catch the mismatch.
                before_requests=server.requests.count(asset)
                page.locator('[data-pwa-action="check-update"]').click();update_state(page,'repair-error');ready(page,'false')
                assert server.requests.count(asset)>before_requests
                assert not page.evaluate('async ({name,asset})=>Boolean(await caches.match(new URL(asset,location.href).href,{cacheName:name}))',{'name':cache_name,'asset':asset})
                assert 'incomplete' in page.locator('[data-pwa-offline]').inner_text()
                assert name.input_value()=='Unsaved synthetic device name'
                assert page.evaluate('Object.fromEntries(Object.entries(localStorage))')==original
                passed(label+': online repair rejects mismatched release bytes and never conceals the incomplete cache')

                server.overrides.clear()
                page.locator('[data-pwa-action="check-update"]').click();update_state(page,'checked');ready(page,'true')
                cached_digest=page.evaluate("""async ({name,asset})=>{
                    const response=await caches.match(new URL(asset,location.href).href,{cacheName:name});
                    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await response.arrayBuffer())),x=>x.toString(16).padStart(2,'0')).join('');
                }""",{'name':cache_name,'asset':asset})
                assert cached_digest==release['files'][asset]
                assert page.evaluate('navigator.serviceWorker.controller===window.repairWorker')
                assert page.locator('[data-pwa-version]').get_attribute('data-pwa-version-full')==version
                assert name.input_value()=='Unsaved synthetic device name'
                assert page.evaluate('Object.fromEntries(Object.entries(localStorage))')==original
                passed(label+': explicit check repairs pinned missing bytes without changing the worker, form or stored data')

                context.set_offline(True);ready(page,'true')
                assert page.evaluate("""asset=>new Promise((resolve,reject)=>{
                    const picture=new Image();picture.onload=()=>resolve(picture.naturalWidth>0);
                    picture.onerror=()=>reject(Error('Repaired image did not load offline'));picture.src=new URL(asset,location.href).href;
                })""",asset)
                assert not errors,errors
                passed(label+': repaired static image decodes with the network offline')
                result.update(status='passed',checks=10,cache_version=status['cache_version'],running_version=version)
            except BaseException as error:
                result['error']=str(error)
                OUT.mkdir(exist_ok=True)
                if page and not page.is_closed():
                    try:page.screenshot(path=str(OUT/f'pwa-{engine}-failure.png'),full_page=True)
                    except Exception:pass
                raise
            finally:
                server.release_block.set()
                if context:context.close()
                browser.close()
        report['status']='passed'
finally:
    server.release_block.set();server.shutdown();server.server_close()
    report['checked_at']=datetime.now(timezone.utc).isoformat()
    OUT.mkdir(exist_ok=True)
    (OUT/'pwa-browser.json').write_text(json.dumps(report,indent=2)+'\n')
