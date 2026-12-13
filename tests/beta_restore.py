"""Two isolated mobile browser engines, synthetic data only.
Local predeployment and public HTTPS acceptance; NOT physical phones."""
from playwright.sync_api import sync_playwright
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import base64, functools, json, os, sys, threading
ROOT=Path(__file__).resolve().parents[1]
LOCAL='--local' in sys.argv
URL=os.environ.get('SITE_URL','https://damiensandoval77-lang.github.io/Stride-Summit/').rstrip('/')+'/'
if LOCAL:
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    URL=f'http://127.0.0.1:{server.server_port}/'
PASS='synthetic-beta-backup-passphrase'
def act(page,a,v=None):
    page.locator(f'[data-action="{a}"]'+(f'[data-value="{v}"]' if v is not None else '')).first.click()
def submit(page,id):
    page.locator(f'#{id} button[type=submit],#{id} button:not([type]):not([data-action])').last.click()
def state(page):return page.evaluate('JSON.parse(localStorage.getItem("stride-summit-v1"))')
def page_for(ctx,offline=False):
    page=ctx.new_page();page.set_default_timeout(20000)
    page.on('dialog',lambda d:d.accept())
    page.goto(URL,wait_until='domcontentloaded',timeout=45000)
    if not offline:
        if LOCAL:page.evaluate("async()=>{await navigator.serviceWorker.register('./sw.js');await navigator.serviceWorker.ready}")
        page.wait_for_function('!!navigator.serviceWorker.controller',timeout=90000)
    return page
def reopen(ctx,page):
    page.close()
    return page_for(ctx,True)
def do_set(page):
    page.locator('#guided-set [name=load]').fill('10')
    page.locator('#guided-set [name=rpe]').select_option('7')
    submit(page,'guided-set')
def finish(page):
    for _ in range(30):
        if page.get_by_text('Session summary',exact=True).count():break
        do_set(page)
    assert page.get_by_text('Session summary',exact=True).count()==1
    act(page,'finishGuided')
def add_plan(page,sport):
    act(page,'tab','Train');act(page,'sport',sport);act(page,'section','plan')
    submit(page,'plan');act(page,'guided')
def assert_offline(ctx,page):
    ctx.set_offline(True)
    assert page.evaluate("async()=>{try{await fetch('offline-test-'+Date.now(),{cache:'no-store'});return false}catch(e){return true}}")
def restore(page,data,passphrase,success):
    page.locator('#toast').wait_for(state='hidden',timeout=6000)
    page.locator('#restore input[type=file]').set_input_files({'name':'synthetic-encrypted.json','mimeType':'application/json','buffer':data})
    page.locator('#restore [name=passphrase]').fill(passphrase);submit(page,'restore')
    page.locator('#toast').wait_for(state='visible')
    expected='Backup restored' if success else 'Invalid or unsupported backup. Existing data is unchanged.'
    assert page.locator('#toast').inner_text()==expected,page.locator('#toast').inner_text()
with sync_playwright() as p:
    android=p.chromium.launch()
    ctx=android.new_context(**p.devices['Pixel 7'],accept_downloads=True)
    page=page_for(ctx);act(page,'start','Strength');submit(page,'plan');act(page,'guided');do_set(page)
    assert_offline(ctx,page);page=reopen(ctx,page);act(page,'resumeDraft')
    assert page.get_by_text('1 sets completed',exact=True).count()==1
    finish(page);assert len(state(page)['logs'])==1 and len(state(page)['logs'][0]['sets'])==8
    print('Pixel 7 Chromium: offline close/reopen, complete strength workout PASS',flush=True)
    for sport in ['Running','Climbing']:
        add_plan(page,sport);act(page,'enduranceToggle');page=reopen(ctx,page);act(page,'enduranceResume')
        assert page.locator('[data-action=enduranceToggle]').inner_text()=='Pause timer'
        act(page,'enduranceToggle');assert page.locator('[data-action=enduranceToggle]').inner_text()=='Resume timer'
        if sport=='Running':page.locator('#log [name=distance]').fill('2')
        else:
            page.locator('#log [name=grade]').fill('V2');page.locator('#log [name=attempts]').fill('4');page.locator('#log [name=completed]').fill('2')
        submit(page,'log')
        assert state(page)['logs'][-1]['sport']==sport
        print(f'Pixel 7 Chromium: offline {sport} timer resumed and workout saved PASS',flush=True)
    act(page,'tab','Fuel');act(page,'generateMenu');assert len(state(page)['mealPlan'])==7
    act(page,'tab','Progress')
    png=page.evaluate("()=>{let c=document.createElement('canvas');c.width=32;c.height=32;let x=c.getContext('2d');x.fillStyle='#38a8ff';x.fillRect(0,0,32,32);return c.toDataURL().split(',')[1]}")
    page.locator('#photo input[type=file]').set_input_files({'name':'fixture.png','mimeType':'image/png','buffer':base64.b64decode(png)})
    submit(page,'photo');page.locator('img.photo').first.wait_for()
    act(page,'tab','Profile');page.locator('#profile [name=name]').fill('Synthetic athlete');submit(page,'profile')
    page.locator('#encrypted-export [name=passphrase]').fill(PASS)
    with page.expect_download() as dl:submit(page,'encrypted-export')
    data=Path(dl.value.path()).read_bytes();expected=state(page);obj=json.loads(data)
    assert len(expected['logs'])==3 and len(expected['photos'])==1 and len(expected['mealPlan'])==7
    assert obj['format']=='stride-summit-encrypted-v1' and 'logs' not in obj and 'Synthetic athlete' not in data.decode()
    print('Pixel 7 Chromium: offline encrypted export includes synthetic workouts, plan, meal menu and image PASS',flush=True)
    ios=p.webkit.launch();second=ios.new_context(**p.devices['iPhone 13'],accept_downloads=True)
    q=page_for(second);act(q,'tab','Profile');q.locator('#profile [name=name]').fill('Restore target');submit(q,'profile')
    before=state(q)
    restore(q,data,'incorrect-beta-passphrase',False);assert state(q)==before
    tampered=dict(obj);ct=tampered['ciphertext'];tampered['ciphertext']=('A' if ct[0]!='A' else 'B')+ct[1:]
    restore(q,json.dumps(tampered).encode(),PASS,False);assert state(q)==before
    restore(q,data,PASS,True);assert state(q)==expected
    print('iPhone 13 WebKit: wrong passphrase and tampered ciphertext rejected; exact independent-context restore PASS',flush=True)
    assert_offline(second,q);q=reopen(second,q);assert state(q)==expected
    act(q,'tab','Progress');assert q.locator('img.photo').first.evaluate('(e)=>e.complete&&e.naturalWidth>0')
    act(q,'tab','Train');act(q,'sport','Strength');act(q,'section','plan');act(q,'guided');do_set(q)
    q=reopen(second,q);act(q,'resumeDraft');assert q.get_by_text('1 sets completed',exact=True).count()==1
    finish(q);assert len(state(q)['logs'])==4
    print('iPhone 13 WebKit: offline restored photo, close/reopen, complete another strength workout PASS',flush=True)
    second.close();ios.close();ctx.close();android.close()
