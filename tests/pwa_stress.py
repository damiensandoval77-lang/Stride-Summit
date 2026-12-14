"""Bounded offline/update stress with real HTTP, real workers and two tabs.

Only isolated static-cache entries are damaged. Workout storage is populated
through the UI and observed, never replaced. The ordering case delays one real
MessageChannel reply without changing its contents. No production traffic,
request routing, forced activation, or browser-storage reset is used.
"""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version as package_version
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from ui_helpers import reveal, wait_local_writes
import hashlib, json, mimetypes, os, socket, sys, threading

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'audit-results'
sys.path.insert(0,str(ROOT/'scripts'))
from build_assets import build_offline_worker

release=json.loads((ROOT/'release.json').read_text())
template=(ROOT/'scripts/service-worker.template.js').read_text()
original={name:(ROOT/name).read_bytes() for name in release['files'] if name not in ['sw.js','stride-and-summit.html']}
assets=sorted(name for name in original if name.startswith('assets/') and name.endswith('.jpg'))[:4]
assert len(assets)==4
promoted=dict(original)
promoted['app-version.js']=b'window.STRIDE_APP_VERSION="2222222222222222222222222222222222222222";\n'
promoted['index.html']+=b'\n<!-- Isolated second-release stress fixture. -->\n'
# JPEG allows trailing bytes: this remains a decodable image in the new release,
# while its length/digest deliberately differs from the active old release.
promoted[assets[0]]+=b'\n'
fixtures={}
for label,files in [('old',original),('new',promoted)]:
    version,worker=build_offline_worker(files,template)
    fixtures[label]={'files':{**files,'sw.js':worker.encode()},'cache':'stride-shell-'+version}


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/observer.html':
            resource='observer.html';data=b'<!doctype html><title>Outside-scope observer</title>'
        elif path.startswith('/stress/'):
            resource=path[len('/stress/'):] or 'index.html'
            data=fixtures[self.server.release]['files'].get(resource)
            if data is None:self.send_error(404);return
        else:self.send_error(404);return
        self.server.requests.append((self.server.release,resource))
        mode=self.server.modes.get(resource,{})
        if mode.get('kind')=='hold':
            mode['started'].set()
            if not mode['release'].wait(timeout=15):self.send_error(503);return
        if mode.get('kind')=='wrong' or mode.get('wrong'):data=data[:-1]+bytes([data[-1]^255])
        self.server.responses.append({'resource':resource,'release':self.server.release,'mode':mode.get('kind','normal'),
                                      'cut':bool(mode.get('cut')),'wrong':bool(mode.get('wrong') or mode.get('kind')=='wrong'),
                                      'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
        try:
            self.send_response(200)
            self.send_header('Content-Type',mimetypes.guess_type(resource)[0] or 'application/octet-stream')
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            if mode.get('kind')=='cut' or mode.get('cut'):
                self.wfile.write(data[:max(1,len(data)//3)]);self.wfile.flush()
                self.connection.shutdown(socket.SHUT_RDWR);self.close_connection=True
            else:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError,OSError):pass


server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
server.release='old';server.modes={};server.requests=[];server.responses=[]
threading.Thread(target=server.serve_forever,daemon=True).start()
ORIGIN=f'http://127.0.0.1:{server.server_port}'
URL=ORIGIN+'/stress/'
report={'status':'failed','source_commit':os.environ.get('GITHUB_SHA') or release['commit'],
        'physical_devices':False,'synthetic_data_only':True,
        'context_kind':'persistent isolated profile','playwright_version':package_version('playwright'),
        'network_fixture':'real HTTP server; no request interception',
        'health_order_fixture':'one authentic MessageChannel response is delayed, never fabricated',
        'checks':[],'browsers':[]}


def passed(label):report['checks'].append(label);print(label+' PASS',flush=True)
def profile(page):
    page.locator('[data-action="tab"][data-value="Profile"]').click()
    reveal(page.locator('#pwa-panel'))
def ready(page,value):page.locator(f'[data-pwa-offline][data-pwa-ready="{value}"]').wait_for(timeout=60000)
def updated(page,value):page.locator(f'[data-pwa-status][data-pwa-update-state="{value}"]').wait_for(timeout=60000)
def check_updates(page):page.locator('[data-pwa-action="check-update"]').click()
def stored(page):return page.evaluate('Object.fromEntries(Object.entries(localStorage))')
def hold(resource,cut=False,wrong=False):
    gate={'kind':'hold','started':threading.Event(),'release':threading.Event(),'cut':cut,'wrong':wrong}
    server.modes[resource]=gate;return gate
def release_gates():
    for mode in server.modes.values():
        if mode.get('kind')=='hold':mode['release'].set()
def count(resource):return sum(name==resource for _,name in server.requests)
def capture_install(page):
    page.evaluate("""async()=>{
        const registration=await navigator.serviceWorker.getRegistration();
        window.coldStressWorker=registration?.installing;
        if(!window.coldStressWorker||window.coldStressWorker.state!=='installing')
            throw Error('Expected the held HTTP response to belong to an installing worker');
    }""")
def failed_install(page):
    # The failed UI alone can still describe an earlier registration. Observe
    # THIS worker reaching its terminal state before starting the next attempt.
    page.wait_for_function('window.coldStressWorker?.state==="redundant"',timeout=60000)
    page.locator('[data-pwa-status][data-pwa-update-state="failed"], [data-pwa-status][data-pwa-update-state="error"]').wait_for()
    assert not page.evaluate('!!navigator.serviceWorker.controller')
def damage(page,corrupt=None,missing=()):
    page.evaluate("""async ({name,corrupt,missing})=>{
        const cache=await caches.open(name);
        if(corrupt){const url=new URL(corrupt,location.href).href,response=await cache.match(url);
            const bytes=new Uint8Array(await response.arrayBuffer());bytes[bytes.length-1]^=255;
            await cache.put(url,new Response(bytes,{status:200,headers:response.headers}));}
        for(const path of missing)await cache.delete(new URL(path,location.href).href);
    }""",{'name':fixtures['old']['cache'],'corrupt':corrupt,'missing':list(missing)})
def shell(page,type='STRIDE_SHELL_STATUS'):
    return page.evaluate("""type=>new Promise((resolve,reject)=>{
        const channel=new MessageChannel(),timer=setTimeout(()=>reject(Error('Worker reply timed out')),30000);
        channel.port1.onmessage=event=>{clearTimeout(timer);channel.port1.close();resolve(event.data)};
        navigator.serviceWorker.controller.postMessage({type},[channel.port2]);
    })""",type)
def digest(page,name,path):
    return page.evaluate("""async ({name,path})=>{
        const response=await caches.match(new URL(path,location.href).href,{cacheName:name});
        if(!response)return null;
        return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await response.arrayBuffer())),x=>x.toString(16).padStart(2,'0')).join('');
    }""",{'name':name,'path':path})


try:
    with sync_playwright() as p,TemporaryDirectory(prefix='stride-pwa-stress-') as temporary:
        for engine,device in [('chromium','Pixel 7'),('webkit','iPhone 13')]:
            context=None;page=None;errors=[]
            label=device+' '+engine;start_count=len(report['checks'])
            result={'browser':label,'status':'failed'};report['browsers'].append(result)
            def opened():
                current=context.new_page();current.set_default_timeout(20000)
                current.on('pageerror',lambda error:errors.append(str(error)))
                return current
            try:
                server.release='old';server.modes={};server.requests=[];server.responses=[]
                result['stage']='interrupted-cold-install'
                gate=hold(assets[0],cut=True)
                # Exercise ordinary retained browser storage. WebKit's ephemeral
                # context intentionally does not persist CacheStorage on reload:
                # https://github.com/microsoft/playwright/issues/41618
                # Each engine still starts with its own empty, disposable profile.
                settings={key:value for key,value in p.devices[device].items() if key!='default_browser_type'}
                context=getattr(p,engine).launch_persistent_context(str(Path(temporary)/engine),**settings)
                context.add_init_script("window.pwaInstallFailures=[];navigator.serviceWorker.addEventListener('message',event=>{if(event.data?.type==='STRIDE_INSTALL_FAILURE')window.pwaInstallFailures.push(event.data)});")
                page=opened()
                page.goto(URL,wait_until='domcontentloaded');profile(page)
                assert gate['started'].wait(timeout=10),'Cold installer did not request its pinned asset'
                capture_install(page)
                context.set_offline(True);gate['release'].set()
                failed_install(page)
                assert page.locator('[data-pwa-offline]').get_attribute('data-pwa-ready')!='true'
                passed(label+': interrupted cold install never activates or claims readiness')

                result['stage']='wrong-byte-cold-install'
                context.set_offline(False);server.modes={};gate=hold(assets[0],wrong=True)
                page.reload(wait_until='domcontentloaded');profile(page)
                assert gate['started'].wait(timeout=10),'A distinct wrong-byte installation was not requested'
                capture_install(page);gate['release'].set();failed_install(page)
                assert any(row['resource']==assets[0] and row['wrong'] for row in server.responses),'Wrong-byte response was not actually served'
                assert page.locator('[data-pwa-offline]').get_attribute('data-pwa-ready')!='true'
                passed(label+': same-length wrong bytes cannot complete an initial install')

                result['stage']='healthy-cold-install-retry'
                server.modes={};page.reload(wait_until='domcontentloaded');profile(page);ready(page,'true')
                assert shell(page)['ready'] is True
                passed(label+': ordinary reopen recovers interrupted installation with pinned bytes')
                result['stage']='repair-connectivity-and-update-stress'
                # Preserve a genuinely saved preference and separate unsaved fields
                # while the following cases manipulate only static worker files.
                page.locator('#profile [name=name]').fill('Synthetic offline stress')
                page.locator('#profile button[type=submit],#profile button:not([type]):not([data-action])').last.click()
                wait_local_writes(page)
                reveal(page.locator('#pwa-panel'));ready(page,'true')
                expected=stored(page)
                assert json.loads(expected.get('stride-summit-v1','{}')).get('profile',{}).get('name')=='Synthetic offline stress','The initial profile fixture was not durably saved'
                page.locator('#profile [name=name]').fill('Unsaved first tab')
                second=opened();second.goto(URL,wait_until='domcontentloaded');profile(second);ready(second,'true')
                second.locator('#profile [name=name]').fill('Unsaved second tab')

                damage(page,corrupt=assets[0],missing=assets[1:])
                assert shell(page)['ready'] is False
                passed(label+': an existing corrupted entry is detected alongside missing files')
                context.set_offline(True)
                rejected=page.evaluate("async path=>{const response=await fetch(path,{cache:'no-store'});return {status:response.status,body:await response.text()}}",assets[0])
                assert rejected['status']==503 and 'unavailable for this app version' in rejected['body']
                usable=opened();response=usable.goto(URL,wait_until='domcontentloaded')
                assert response.status==200
                usable.locator('#daily-motivation').wait_for();usable.close()
                context.set_offline(False)
                passed(label+': corrupted noncritical images are refused while offline app navigation remains usable')
                gate=hold(assets[0]);before={name:count(name) for name in assets}
                check_updates(page);assert gate['started'].wait(timeout=10)
                updated(page,'repairing');check_updates(second);updated(second,'repairing')
                gate['release'].set();updated(page,'checked');updated(second,'checked');ready(page,'true');ready(second,'true')
                assert all(count(name)-before[name]==1 for name in assets),'Concurrent tabs duplicated a repair download'
                assert all(digest(page,fixtures['old']['cache'],name)==hashlib.sha256(original[name]).hexdigest() for name in assets)
                actual=stored(page)
                assert actual==expected,{'changed_storage_keys':sorted(key for key in set(actual)|set(expected) if actual.get(key)!=expected.get(key))}
                assert page.locator('#profile [name=name]').input_value()=='Unsaved first tab'
                assert second.locator('#profile [name=name]').input_value()=='Unsaved second tab'
                passed(label+': two concurrent tabs share one exact repair and preserve saved and unsaved data')

                server.modes={}
                for _ in range(6):
                    context.set_offline(True)
                    page.locator('[data-pwa-network]').filter(has_text='Browser connection: offline.').wait_for()
                    check_updates(page);updated(page,'offline');ready(page,'true')
                    context.set_offline(False)
                    page.locator('[data-pwa-network]').filter(has_text='Browser connection: online.').wait_for();ready(page,'true')
                assert stored(page)==expected
                passed(label+': six offline/online cycles retain verified readiness without false update success')

                damage(page,missing=[assets[0]]);server.modes={assets[0]:{'kind':'cut'}}
                check_updates(page);updated(page,'repair-error');ready(page,'false')
                assert digest(page,fixtures['old']['cache'],assets[0]) is None
                assert stored(page)==expected
                passed(label+': an interrupted repair never stores partial bytes or reports success')
                server.modes={};check_updates(page);updated(page,'checked');ready(page,'true')
                assert digest(page,fixtures['old']['cache'],assets[0])==hashlib.sha256(original[assets[0]]).hexdigest()
                passed(label+': retry after an interrupted repair restores the exact pinned file')

                # Delay one authentic health reply at the MessageChannel delivery
                # boundary. Its contents are produced by the real worker. Releasing
                # the callback synchronously makes the adverse order deterministic.
                page.evaluate("""()=>{
                    const Real=window.MessageChannel,set=Object.getOwnPropertyDescriptor(MessagePort.prototype,'onmessage').set;
                    window.holdNextHealth=true;window.delayedHealth=null;
                    window.MessageChannel=function(){const channel=new Real();
                        Object.defineProperty(channel.port1,'onmessage',{set(handler){set.call(channel.port1,event=>{
                            if(window.holdNextHealth&&event.data?.type==='STRIDE_SHELL_STATUS'){
                                window.holdNextHealth=false;window.delayedHealth={data:event.data,deliver:()=>handler(event)};
                            }else handler(event);
                        });}});return channel;};
                    window.restoreMessageChannel=()=>{window.MessageChannel=Real};
                    window.dispatchEvent(new Event('online'));
                }""")
                page.wait_for_function('!!window.delayedHealth')
                assert page.evaluate('window.delayedHealth.data.ready') is True
                damage(page,missing=[assets[0]]);gate=hold(assets[0]);check_updates(page)
                assert gate['started'].wait(timeout=10);updated(page,'repairing')
                page.evaluate('async()=>{window.delayedHealth.deliver();await Promise.resolve();await Promise.resolve()}')
                assert page.locator('[data-pwa-offline]').get_attribute('data-pwa-ready')!='true'
                assert page.locator('[data-pwa-action="check-update"]').is_disabled()
                updated(page,'repairing');gate['release'].set();updated(page,'checked');ready(page,'true')
                page.evaluate('window.restoreMessageChannel()')
                assert stored(page)==expected
                passed(label+': delayed older readiness cannot overwrite an active repair or enable duplicate checks')

                # The HTML remains intact: losing an executable must still
                # produce usable recovery, rather than a blank application.
                for state in ['corrupt','missing']:
                    damage(page,corrupt='app.js' if state=='corrupt' else None,missing=['app.js'] if state=='missing' else [])
                    assert digest(page,fixtures['old']['cache'],'index.html')==hashlib.sha256(original['index.html']).hexdigest()
                    server.modes={'app.js':{'kind':'wrong'}}
                    recovery=opened();response=recovery.goto(URL,wait_until='domcontentloaded')
                    assert response.status==503
                    recovery.get_by_role('heading',name='Offline files need attention').wait_for()
                    assert recovery.get_by_role('button',name='Check for updates').is_visible()
                    assert stored(recovery)==expected
                    recovery.close();server.modes={}
                    check_updates(page);updated(page,'checked');ready(page,'true')
                    assert digest(page,fixtures['old']['cache'],'app.js')==hashlib.sha256(original['app.js']).hexdigest()
                passed(label+': valid HTML with corrupt or missing app code produces recovery and repairs without data loss')

                # Keep two old-version tabs open while a different pinned release
                # installs. A direct repair message exercises the old worker even
                # though the product correctly prioritizes its waiting-update UI.
                server.modes={};damage(page,missing=[assets[0],'index.html'])
                server.release='new';check_updates(page)
                page.evaluate('async()=>{window.stressRegistration=await navigator.serviceWorker.getRegistration()}')
                page.wait_for_function('window.stressRegistration.waiting?.state==="installed"',timeout=60000)
                updated(page,'waiting')
                response=shell(second,'STRIDE_REPAIR_SHELL')
                assert response['ready'] is False and response.get('error')=='release-mismatch'
                assert digest(page,fixtures['old']['cache'],assets[0]) is None
                assert digest(page,fixtures['new']['cache'],assets[0])==hashlib.sha256(promoted[assets[0]]).hexdigest()
                assert page.evaluate('window.STRIDE_APP_VERSION')==release['commit']
                assert second.evaluate('window.STRIDE_APP_VERSION')==release['commit']
                assert stored(page)==expected
                passed(label+': waiting new release cannot feed mismatched bytes into the active old cache')
                rejected=page.evaluate("async path=>{const response=await fetch(path,{cache:'no-store'});return {status:response.status,body:await response.text()}}",assets[0])
                assert rejected['status']==503 and 'unavailable for this app version' in rejected['body']
                recovery=opened();response=recovery.goto(URL,wait_until='domcontentloaded')
                assert response.status==503
                recovery.get_by_role('heading',name='Offline files need attention').wait_for()
                recovery.get_by_role('button',name='Check for updates').click()
                recovery.locator('#recovery-status').filter(has_text='An update is ready.').wait_for()
                assert stored(recovery)==expected
                recovery.close()
                passed(label+': old-version network fallback rejects changed bytes and navigation offers a working recovery action')

                observer=opened();observer.goto(ORIGIN+'/observer.html')
                observer.evaluate('async url=>{window.stressRegistration=await navigator.serviceWorker.getRegistration(url);window.promotedWorker=window.stressRegistration.waiting}',URL)
                page.close();page=second
                assert observer.evaluate('window.stressRegistration.waiting?.state')=='installed'
                assert page.evaluate('window.STRIDE_APP_VERSION')==release['commit']
                passed(label+': closing only one old tab keeps the update waiting for the other')
                page.close();page=None
                observer.wait_for_function('window.promotedWorker?.state==="activated"',timeout=60000)
                page=opened();page.goto(URL,wait_until='domcontentloaded');profile(page);ready(page,'true')
                assert page.evaluate('window.STRIDE_APP_VERSION')=='2'*40
                assert stored(page)==expected
                assert fixtures['old']['cache'] not in page.evaluate('caches.keys()')
                passed(label+': normal closure of both tabs activates the verified new release without data loss')
                context.set_offline(True);page.reload(wait_until='domcontentloaded');profile(page);ready(page,'true')
                assert stored(page)==expected and page.evaluate('window.STRIDE_APP_VERSION')=='2'*40
                assert not errors,errors
                passed(label+': promoted release reloads offline with saved data and no JavaScript errors')
                result.update(status='passed',stage='complete',checks=len(report['checks'])-start_count,connectivity_cycles=6)
            except BaseException as error:
                result['error']=str(error);result['error_type']=type(error).__name__
                result['fixture_responses']=server.responses[-80:];OUT.mkdir(exist_ok=True)
                if page and not page.is_closed():
                    try:
                        result['browser_state']=page.evaluate("""async()=>{
                            const state=worker=>worker?{state:worker.state,script:worker.scriptURL}:null;
                            const registrations=await navigator.serviceWorker.getRegistrations();
                            return {online:navigator.onLine,controller:state(navigator.serviceWorker.controller),
                                captured_failed_worker:state(window.coldStressWorker),cache_names:await caches.keys(),
                                status:document.querySelector('[data-pwa-status]')?.textContent,
                                update_state:document.querySelector('[data-pwa-status]')?.dataset.pwaUpdateState,
                                readiness:document.querySelector('[data-pwa-offline]')?.dataset.pwaReady,
                                install_failures:window.pwaInstallFailures||[],
                                registrations:registrations.map(r=>({scope:r.scope,active:state(r.active),waiting:state(r.waiting),installing:state(r.installing)}))};
                        }""")
                        result['cached_files']=page.evaluate("""async paths=>{
                            const reports=[];
                            for(const name of (await caches.keys()).filter(name=>name.startsWith('stride-shell-'))){
                                const cache=await caches.open(name),keys=await cache.keys(),entries=[];let next=0;
                                async function read(){while(next<paths.length){const path=paths[next++],url=new URL(path,location.href).href;
                                    const named=await caches.match(url,{cacheName:name}),direct=await cache.match(url),response=named||direct;
                                    const lookup={path,named_match:!!named,direct_match:!!direct};
                                    if(!response){entries.push({...lookup,missing:true});continue;}
                                    const bytes=await response.arrayBuffer(),hash=await crypto.subtle.digest('SHA-256',bytes);
                                    entries.push({...lookup,status:response.status,bytes:bytes.byteLength,sha256:Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')});
                                }}
                                await Promise.all(Array.from({length:4},read));reports.push({cache:name,key_count:keys.length,key_paths:keys.map(request=>new URL(request.url).pathname),entries});
                            }
                            return reports;
                        }""",list(original))
                    except Exception as diagnostic_error:result['diagnostic_error']=str(diagnostic_error)
                    try:page.screenshot(path=str(OUT/f'pwa-stress-{engine}-failure.png'),full_page=True)
                    except Exception:pass
                raise
            finally:
                release_gates()
                if context:context.close()
        report['status']='passed'
finally:
    release_gates();server.shutdown();server.server_close()
    report['checked_at']=datetime.now(timezone.utc).isoformat()
    OUT.mkdir(exist_ok=True);(OUT/'pwa-stress.json').write_text(json.dumps(report,indent=2)+'\n')
