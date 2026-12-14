"""Persistent Chromium/WebKit processes, synthetic data only.

Both transfer directions and actual browser-process restarts are exercised.
Device emulation is explicitly NOT physical-phone or installed-PWA acceptance.
"""
from playwright.sync_api import sync_playwright
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from tempfile import TemporaryDirectory
from datetime import datetime, timezone
from release_identity import verify_public_release
from ui_helpers import reveal, wait_local_writes
import base64, functools, json, os, sys, threading

ROOT=Path(__file__).resolve().parents[1]
LOCAL='--local' in sys.argv
URL=os.environ.get('SITE_URL','https://damiensandoval77-lang.github.io/Stride-Summit/').rstrip('/')+'/'
SOURCE_URL=os.environ.get('TRANSFER_SOURCE_URL',URL).rstrip('/')+'/'
MIGRATION=SOURCE_URL!=URL
if LOCAL:
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    URL=f'http://127.0.0.1:{server.server_port}/'
    SOURCE_URL=URL
    MIGRATION=False
PASS='synthetic-beta-backup-passphrase'
report={'site':URL,'physical_devices':False,'persistent_browser_restart':True,'status':'failed','checks':[],
        'mode':'predeployment' if LOCAL else 'production',
        'expected_commit':os.environ.get('EXPECTED_RELEASE_SHA'),
        'verified_commit':os.environ.get('VERIFIED_RELEASE_SHA') or None}
if MIGRATION:
    from urllib.parse import urlsplit
    origins={urlsplit(value).netloc for value in (SOURCE_URL,URL)}
    assert origins=={'damiensandoval77-lang.github.io','stride-summit-verified.modernferret3.chatgpt.site'}
    assert all(urlsplit(value).scheme=='https' for value in (SOURCE_URL,URL))
    report.update(mode='cross-origin-migration',source_site=SOURCE_URL,destination_site=URL,
                  original_source_retained=False)

def passed(label):
    report['checks'].append(label)
    print(label+' PASS',flush=True)

def act(page,a,v=None):
    reveal(page.locator(f'[data-action="{a}"]'+(f'[data-value="{v}"]' if v is not None else '')).first).click()
    wait_local_writes(page)

def submit(page,id):
    reveal(page.locator(f'#{id} button[type=submit],#{id} button:not([type]):not([data-action])').last).click()
    wait_local_writes(page)

def state(page):return page.evaluate('JSON.parse(localStorage.getItem("stride-summit-v1"))')

class MobileProfile:
    def __init__(self,p,engine,device,path,url=URL):
        self.engine=getattr(p,engine)
        self.device={key:value for key,value in p.devices[device].items() if key!='default_browser_type'}
        self.path=str(path)
        self.url=url
        self.label=device+' '+engine
        self.context=None
        self.errors=[]
        self.restarts=0
        self.observed_versions=[]
        report.setdefault('browser_profiles',[]).append({'browser':self.label,'site':self.url,
                                                       'observed_app_commits':self.observed_versions})

    def open(self,offline=False):
        # This starts a separate browser process with a real on-disk profile.
        # It never imports storage_state or reseeds service-worker caches.
        self.context=self.engine.launch_persistent_context(
            self.path,**self.device,accept_downloads=True,offline=offline)
        page=self.context.pages[0] if self.context.pages else self.context.new_page()
        page.set_default_timeout(20000)
        page.on('dialog',lambda d:d.accept())
        page.on('pageerror',lambda e:self.errors.append(str(e)))
        page.goto(self.url,wait_until='domcontentloaded',timeout=45000)
        observed=page.evaluate('window.STRIDE_APP_VERSION')
        import re
        assert isinstance(observed,str) and re.fullmatch(r'[0-9a-f]{40}',observed)
        self.observed_versions.append(observed)
        expected=(report.get('source_verified_commit') if MIGRATION and self.url==SOURCE_URL
                  else report.get('verified_commit'))
        if expected:assert observed==expected,'Opened browser version differs from verified release'
        if not offline:
            if LOCAL:
                page.evaluate("async()=>{await navigator.serviceWorker.register('./sw.js');await navigator.serviceWorker.ready}")
            page.wait_for_function('!!navigator.serviceWorker.controller',timeout=90000)
        return page

    def close(self):
        if self.context:
            self.context.close()
            self.context=None

    def restart_offline(self):
        self.close() # Closing a persistent context shuts down its browser process.
        self.restarts+=1
        page=self.open(offline=True)
        assert_offline(self.context,page)
        return page

def do_set(page):
    reveal(page.locator('#guided-set [name=load]')).fill('10')
    reveal(page.locator('#guided-set [name=rpe]')).select_option('7')
    submit(page,'guided-set')

def finish(page):
    for _ in range(30):
        if page.get_by_text('Session summary',exact=True).count():break
        do_set(page)
    assert page.get_by_text('Session summary',exact=True).count()==1
    act(page,'finishGuided')

def add_plan(page,sport):
    act(page,'tab','Train');act(page,'sport',sport);act(page,'section','plan')
    previous={plan['id'] for plan in state(page)['plans']}
    # Restored profiles already contain programs. Their new-program form is
    # inside a collapsed disclosure, so follow the same visible path as a user.
    reveal(page.locator('#plan'))
    # Keep the three-sport acceptance week compatible with actual recovery
    # spacing. Overloaded/deferred programs have separate matrix coverage.
    reveal(page.locator('#plan [name=days]')).fill(str({'Strength':3,'Running':2,'Climbing':1}[sport]))
    submit(page,'plan')
    created=[plan for plan in state(page)['plans'] if plan['id'] not in previous]
    assert len(created)==1 and created[0]['sport']==sport
    act(page,'guided',created[0]['id'])
    return created[0]['id']

def assert_offline(ctx,page):
    ctx.set_offline(True)
    assert page.evaluate("async()=>{try{await fetch('offline-test-'+Date.now(),{cache:'no-store'});return false}catch(e){return true}}")

def restore(page,data,passphrase,success):
    page.locator('#toast').wait_for(state='hidden',timeout=6000)
    reveal(page.locator('#restore input[type=file]')).set_input_files({'name':'synthetic-encrypted.json','mimeType':'application/json','buffer':data})
    reveal(page.locator('#restore [name=passphrase]')).fill(passphrase);submit(page,'restore')
    page.locator('#toast').wait_for(state='visible')
    expected='Backup restored' if success else 'Invalid or unsupported backup. Existing data is unchanged.'
    assert page.locator('#toast').inner_text()==expected,page.locator('#toast').inner_text()

def encrypted_export(page):
    act(page,'tab','Profile')
    reveal(page.locator('#encrypted-export [name=passphrase]')).fill(PASS)
    with page.expect_download() as download:submit(page,'encrypted-export')
    data=Path(download.value.path()).read_bytes()
    envelope=json.loads(data)
    assert envelope['format']=='stride-summit-encrypted-v1'
    assert 'logs' not in envelope and 'Synthetic athlete' not in data.decode()
    return data

def validate_restore(profile,page,data,expected):
    act(page,'tab','Profile');reveal(page.locator('#profile [name=name]')).fill('Restore target');submit(page,'profile')
    assert_offline(profile.context,page)
    before=state(page)
    restore(page,data,'incorrect-beta-passphrase',False);assert state(page)==before
    tampered=json.loads(data);ct=tampered['ciphertext'];tampered['ciphertext']=('A' if ct[0]!='A' else 'B')+ct[1:]
    restore(page,json.dumps(tampered).encode(),PASS,False);assert state(page)==before
    passed(profile.label+': offline wrong passphrase and tampered ciphertext rejected without data loss')
    restore(page,data,PASS,True);assert state(page)==expected
    passed(profile.label+': offline exact independent-profile restoration')
    page=profile.restart_offline();assert state(page)==expected
    act(page,'tab','Progress')
    # Follow the visible journal path: photos below the charts may be loaded
    # lazily. Scrolling and waiting for real decoding still happens offline.
    photo=reveal(page.locator('img.photo').first)
    photo.scroll_into_view_if_needed()
    page.wait_for_function('(image)=>image.complete&&image.naturalWidth>0',arg=photo.element_handle())
    assert photo.evaluate('(image)=>image.complete&&image.naturalWidth>0')
    passed(profile.label+': restored state and photo survive offline browser-process restart')
    # The network remains unavailable. The restored metadata must drive the
    # ordinary visible regeneration path, not merely exist in decoded JSON.
    act(page,'tab','Fuel')
    for pin in expected['profile']['pinnedMeals']:
        control=reveal(page.locator(f'[data-action="mealPin"][data-value="{pin["day"]}:{pin["slot"]}"]'))
        assert control.get_attribute('aria-pressed')=='true'
    before_menu=state(page)['mealPlan']
    act(page,'generateMenu')
    regenerated=state(page)
    assert regenerated['profile']['favoriteRecipeIds']==expected['profile']['favoriteRecipeIds']
    assert regenerated['profile']['pinnedMeals']==expected['profile']['pinnedMeals']
    assert all(regenerated['mealPlan'][pin['day']-1]['recipes'][pin['slot']]==pin['recipeId']
               for pin in expected['profile']['pinnedMeals'])
    assert regenerated['mealPlan']!=before_menu and regenerated['logs']==expected['logs']
    assert_offline(profile.context,page)
    passed(profile.label+': restored favorites and pinned slots govern offline menu regeneration')
    return page

def endurance(profile,page,sport):
    previous=len(state(page)['logs'])
    plan_id=add_plan(page,sport);act(page,'enduranceToggle')
    page=profile.restart_offline();act(page,'enduranceResume')
    assert page.locator('[data-action=enduranceToggle]').inner_text()=='Pause timer'
    act(page,'enduranceToggle')
    assert page.locator('[data-action=enduranceToggle]').inner_text()=='Resume timer'
    if sport=='Running':reveal(page.locator('#log [name=distance]')).fill('2')
    else:
        reveal(page.locator('#log [name=grade]')).fill('V2');reveal(page.locator('#log [name=attempts]')).fill('4');reveal(page.locator('#log [name=completed]')).fill('2')
    submit(page,'log')
    assert len(state(page)['logs'])==previous+1 and state(page)['logs'][-1]['sport']==sport
    assert state(page)['logs'][-1]['planId']==plan_id and state(page)['logs'][-1]['planSlot']==0
    passed(profile.label+': offline '+sport+' timer survives browser-process restart and workout saves')
    return page

profiles=[]
try:
    if MIGRATION:
        from release_identity import fetch
        source_manifest=json.loads(fetch(SOURCE_URL+'release.json'))
        original_expected=os.environ.get('EXPECTED_RELEASE_SHA')
        try:
            os.environ['EXPECTED_RELEASE_SHA']=source_manifest['commit']
            identity=verify_public_release(SOURCE_URL,attempts=1)
            report['source_verified_commit']=identity['expected_commit']
            (ROOT/'audit-results'/'origin-transfer-source-identity.json').write_text(json.dumps(identity,indent=2)+'\n')
        finally:
            if original_expected is None:os.environ.pop('EXPECTED_RELEASE_SHA',None)
            else:os.environ['EXPECTED_RELEASE_SHA']=original_expected
    # Workflows verify release identity in its own step, then run behavior
    # checks even if publication is stale. Standalone callers can opt in.
    if '--verify-release' in sys.argv:
        release=verify_public_release(URL,attempts=1 if LOCAL else 8)
        report['verified_commit']=release['expected_commit']
    with TemporaryDirectory(prefix='stride-acceptance-') as temp, sync_playwright() as p:
        source=MobileProfile(p,'chromium','Pixel 7',Path(temp)/'android-source',SOURCE_URL);profiles.append(source)
        ios=MobileProfile(p,'webkit','iPhone 13',Path(temp)/'iphone');profiles.append(ios)
        returned=MobileProfile(p,'chromium','Pixel 7',Path(temp)/'android-return',SOURCE_URL);profiles.append(returned)
        try:
            page=source.open();act(page,'tab','Train');act(page,'start','Strength');submit(page,'plan');act(page,'guided');do_set(page)
            assert_offline(source.context,page);page=source.restart_offline();act(page,'resumeDraft')
            assert page.get_by_text('1 sets completed',exact=True).count()==1
            finish(page);assert len(state(page)['logs'])==1 and len(state(page)['logs'][0]['sets'])==8
            passed(source.label+': offline strength draft survives browser-process restart and workout saves')
            for sport in ['Running','Climbing']:page=endurance(source,page,sport)
            act(page,'tab','Fuel');act(page,'generateMenu');assert len(state(page)['mealPlan'])==7
            menu=state(page)['mealPlan']
            favorites=list(dict.fromkeys([menu[0]['recipes'][0],menu[6]['recipes'][2]]))
            for recipe in favorites:act(page,'favoriteRecipe',recipe)
            act(page,'mealPin','1:0');act(page,'mealPin','7:2')
            assert state(page)['profile']['favoriteRecipeIds']==favorites
            assert state(page)['profile']['pinnedMeals']==[
                {'day':1,'slot':0,'recipeId':menu[0]['recipes'][0]},
                {'day':7,'slot':2,'recipeId':menu[6]['recipes'][2]}]
            passed(source.label+': favorites and exact pinned meals save through the offline UI')
            act(page,'tab','Progress')
            png=page.evaluate("()=>{let c=document.createElement('canvas');c.width=32;c.height=32;let x=c.getContext('2d');x.fillStyle='#38a8ff';x.fillRect(0,0,32,32);return c.toDataURL().split(',')[1]}")
            reveal(page.locator('#photo input[type=file]')).set_input_files({'name':'fixture.png','mimeType':'image/png','buffer':base64.b64decode(png)})
            submit(page,'photo');page.locator('img.photo').first.wait_for()
            act(page,'tab','Profile');reveal(page.locator('#profile [name=name]')).fill('Synthetic athlete');submit(page,'profile')
            data=encrypted_export(page);expected=state(page)
            assert len(expected['logs'])==3 and len(expected['photos'])==1 and len(expected['mealPlan'])==7
            assert len(expected['profile']['favoriteRecipeIds'])==2 and len(expected['profile']['pinnedMeals'])==2
            passed(source.label+': offline encrypted export contains workouts, menu, favorites, pins and synthetic photo')
            source.close()

            q=validate_restore(ios,ios.open(),data,expected)
            act(q,'tab','Train');act(q,'sport','Strength');act(q,'section','plan');act(q,'guided');do_set(q)
            q=ios.restart_offline();act(q,'resumeDraft');assert q.get_by_text('1 sets completed',exact=True).count()==1
            finish(q);assert len(state(q)['logs'])==4
            passed(ios.label+': restored strength draft survives offline browser-process restart and workout saves')
            for sport in ['Running','Climbing']:q=endurance(ios,q,sport)
            reverse=encrypted_export(q);reverse_expected=state(q)
            assert len(reverse_expected['logs'])==6 and reverse!=data
            passed(ios.label+': offline encrypted re-export includes all six completed workouts')
            ios.close()

            r=validate_restore(returned,returned.open(),reverse,reverse_expected)
            act(r,'tab','Train');act(r,'sport','Strength');act(r,'section','plan');act(r,'guided');do_set(r)
            r=returned.restart_offline();act(r,'resumeDraft');finish(r)
            assert len(state(r)['logs'])==7
            passed(returned.label+': reverse-transfer data supports another offline strength workout after restart')
            if MIGRATION:
                original=source.restart_offline()
                assert state(original)==expected
                report['original_source_retained']=True
                passed('Original-origin source remains exactly unchanged after bidirectional migration')
            assert not any(profile.errors for profile in profiles),[profile.errors for profile in profiles]
            passed('Both transfer directions completed with no JavaScript errors')
            report.update(status='passed',browser_process_restarts=sum(profile.restarts for profile in profiles))
        finally:
            for profile in profiles:profile.close()
finally:
    report['checked_at']=datetime.now(timezone.utc).isoformat()
    out=ROOT/'audit-results';out.mkdir(exist_ok=True)
    (out/('origin-transfer.json' if MIGRATION else 'offline-backup-local.json' if LOCAL else 'offline-backup-production.json')).write_text(json.dumps(report,indent=2)+'\n')
    if LOCAL:server.shutdown()
