"""End-to-end browser test with a synthetic cloud API. No hosted account or data is used."""
from playwright.sync_api import sync_playwright
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
import threading, functools, json
ROOT=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}'
user='11111111-1111-4111-8111-111111111111'
snapshot=None
requests=[]
passphrase='synthetic-backup-passphrase'
with sync_playwright() as p:
    browser=p.chromium.launch(args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':393,'height':852})
    page.on('dialog',lambda d:d.accept())
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('**/cloud-config.js',lambda r:r.fulfill(content_type='application/javascript',body="window.STRIDE_CLOUD_CONFIG={url:'https://stride-test.supabase.co',publishableKey:'sb_publishable_test-only'};"))
    def api(route):
        global snapshot
        req=route.request; path=urlsplit(req.url); method=req.method
        headers={'Access-Control-Allow-Origin':url,'Access-Control-Allow-Methods':'GET,POST,PATCH,DELETE,OPTIONS','Access-Control-Allow-Headers':'authorization,apikey,content-type,prefer'}
        def send(value,status=200):route.fulfill(status=status,headers=headers,content_type='application/json',body=json.dumps(value))
        if method=='OPTIONS':return send({},200)
        body=req.post_data_json if req.post_data else None
        requests.append((path.path,method,body))
        if req.headers.get('apikey')!='sb_publishable_test-only':return send({},401)
        if path.path=='/auth/v1/token':
            return send({'access_token':'synthetic-token','user':{'id':user}})
        if req.headers.get('authorization')!='Bearer synthetic-token':return send({},401)
        if path.path=='/auth/v1/logout':return send({})
        if path.path!='/rest/v1/stride_snapshots':return send({},404)
        q=parse_qs(path.query)
        if method=='GET':return send([snapshot] if snapshot else [])
        if method=='POST':
            if snapshot:return send({},409)
            if body.get('user_id')!=user:return send({},403)
            snapshot=body;return send([snapshot],201)
        if not snapshot or q.get('revision')!=['eq.'+str(snapshot['revision'])]:return send([])
        if method=='PATCH':
            snapshot={**snapshot,**body};return send([snapshot])
        if method=='DELETE':
            old=snapshot;snapshot=None;return send([old])
        return send({},400)
    page.route('https://stride-test.supabase.co/**',api)
    def act(a,v=None):
        selector=f'[data-action="{a}"]'+(f'[data-value="{v}"]' if v is not None else '')
        page.locator(selector).first.click()
    def submit(id):page.locator(f'#{id} button').last.click()
    def toast(msg):page.get_by_text(msg,exact=True).wait_for(timeout=12000)
    page.goto(url);act('tab','Profile')
    page.locator('#profile [name=name]').fill('Synthetic athlete');submit('profile')
    page.locator('#cloud-login [name=email]').fill('fixture@example.invalid')
    page.locator('#cloud-login [name=password]').fill('test-password-only')
    submit('cloud-login');toast('Signed in')
    act('cloudCheck');toast('Cloud copy checked')
    page.locator('#cloud-sync [name=passphrase]').fill(passphrase);submit('cloud-sync');toast('Encrypted cloud copy saved')
    assert snapshot['revision']==1 and snapshot['envelope']['format']=='stride-summit-encrypted-v1'
    assert 'Synthetic athlete' not in json.dumps(snapshot) and passphrase not in json.dumps(requests)
    print('Cloud client: encrypted upload with no plaintext or passphrase PASS')
    page.locator('#profile [name=name]').fill('Changed locally');submit('profile')
    page.locator('#cloud-sync [name=mode]').select_option('Restore cloud copy')
    page.locator('#cloud-sync [name=passphrase]').fill('wrong-test-passphrase')
    submit('cloud-sync');toast('Could not decrypt cloud backup. Check your passphrase.')
    assert page.locator('#profile [name=name]').input_value()=='Changed locally'
    page.locator('#cloud-sync [name=mode]').select_option('Restore cloud copy')
    page.locator('#cloud-sync [name=passphrase]').fill(passphrase)
    submit('cloud-sync');toast('Cloud backup restored')
    assert page.locator('#profile [name=name]').input_value()=='Synthetic athlete'
    print('Cloud client: wrong passphrase rejected and restore round trip PASS')
    snapshot={**snapshot,'revision':2}
    page.locator('#cloud-sync [name=mode]').select_option('Upload local copy')
    page.locator('#cloud-sync [name=passphrase]').fill(passphrase);submit('cloud-sync')
    toast('Cloud copy changed. Check again before uploading.')
    assert snapshot['revision']==2
    print('Cloud client: stale revision overwrite prevented PASS')
    act('cloudCheck');toast('Cloud copy checked');act('cloudDelete');toast('Cloud copy deleted');assert snapshot is None
    act('cloudLogout');toast('Signed out');assert page.locator('#cloud-login').count()==1
    assert not errors,errors
    print('Cloud client: deletion, logout and no JS errors PASS')
    browser.close()
