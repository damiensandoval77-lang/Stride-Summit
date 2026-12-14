"""Browser acceptance of cloud controls against a synthetic API. No email or hosted account is used."""
from playwright.sync_api import sync_playwright
from ui_helpers import reveal, open_panel, wait_local_writes
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
import threading, functools, json, os
ROOT=Path(__file__).resolve().parents[1]
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(QuietHandler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
user='11111111-1111-4111-8111-111111111111'
email='fixture@example.invalid'
other_user='22222222-2222-4222-8222-222222222222'
other_email='other-fixture@example.invalid'
snapshot=None
requests=[]
mutation_queries=[]
passphrase='synthetic-backup-passphrase'
password='test-password-only'
valid_tokens=set()
token_users={}
held_login_emails=set()
pending_logins={}
held_user_tokens=set()
pending_users={}
refresh_fails=False
next_request_unauthorized=False
active_session=True
account_deleted=False
checks=0

def check(condition,label):
    global checks
    assert condition,label
    checks+=1;print('PASS '+label,flush=True)

with sync_playwright() as p:
    options={'args':['--no-sandbox']}
    if os.getenv('STRIDE_CHROMIUM_EXECUTABLE'):options['executable_path']=os.environ['STRIDE_CHROMIUM_EXECUTABLE']
    browser=p.chromium.launch(**options)
    context=browser.new_context(viewport={'width':393,'height':852})
    context.route('**/cloud-config.js',lambda r:r.fulfill(content_type='application/javascript',body="window.STRIDE_CLOUD_CONFIG={url:'https://stride-test.supabase.co',publishableKey:'sb_publishable_test-only',publicSignup:false,accountDeletion:true};"))
    def api(route):
        global snapshot,password,refresh_fails,next_request_unauthorized,account_deleted
        req=route.request; path=urlsplit(req.url); method=req.method
        headers={'Access-Control-Allow-Origin':url.rstrip('/'),'Access-Control-Allow-Methods':'GET,POST,PUT,PATCH,DELETE,OPTIONS','Access-Control-Allow-Headers':'authorization,apikey,content-type,prefer'}
        def send(value,status=200):route.fulfill(status=status,headers=headers,content_type='application/json',body=json.dumps(value))
        if method=='OPTIONS':return send({},200)
        body=req.post_data_json if req.post_data else None
        requests.append((path.path,method,body))
        if req.headers.get('apikey')!='sb_publishable_test-only':return send({},401)
        def session(account=user,address=email):
            token='synthetic-token-'+str(len(requests));valid_tokens.add(token)
            token_users[token]=(account,address)
            return {'access_token':token,'refresh_token':'synthetic-refresh-'+str(len(requests)),'expires_in':3600,'user':{'id':account,'email':address}}
        if path.path=='/auth/v1/recover':
            assert body=={'email':email}
            assert parse_qs(path.query).get('redirect_to')==[url]
            return send({})
        if path.path=='/auth/v1/verify':
            if body=={'token_hash':'valid-fixture-token-hash','type':'invite'}:return send(session())
            return send({},403)
        if path.path=='/auth/v1/token':
            if parse_qs(path.query).get('grant_type')==['refresh_token']:
                if refresh_fails:return send({},400)
                assert body['refresh_token'].startswith('synthetic-refresh-')
                return send(session())
            if account_deleted or body.get('email') not in [email,other_email] or body.get('password')!=password:return send({},400)
            address=body['email'];account=user if address==email else other_user
            value=session(account,address)
            if address in held_login_emails:
                pending_logins[address]=lambda:send(value)
                return
            return send(value)
        token=req.headers.get('authorization','').removeprefix('Bearer ')
        if token not in valid_tokens:return send({},401)
        if next_request_unauthorized:
            next_request_unauthorized=False
            return send({},401)
        if path.path=='/auth/v1/user':
            if method=='PUT':password=body['password']
            account,address=token_users.get(token,(user,email))
            value={'id':account,'email':address}
            if method=='GET' and token in held_user_tokens:
                pending_users[token]=lambda:send(value)
                return
            return send(value)
        if path.path=='/rest/v1/rpc/stride_session_active':return send(active_session)
        if path.path=='/auth/v1/logout':
            if parse_qs(path.query).get('scope')==['global']:valid_tokens.clear()
            else:valid_tokens.discard(token)
            return send({})
        if path.path=='/functions/v1/stride-delete-account':
            assert 'prefer' not in req.headers,'PostgREST-only Prefer header must not be sent to Edge Functions'
            if body.get('password')!=password or body.get('confirmation')!='DELETE':return send({},403)
            account_deleted=True;snapshot=None;valid_tokens.clear()
            return send({'deleted':True,'localDataRetained':True})
        if path.path!='/rest/v1/stride_snapshots':return send({},404)
        q=parse_qs(path.query)
        if method=='GET':return send([snapshot] if snapshot else [])
        if method=='POST':
            if snapshot:return send({},409)
            if body.get('user_id')!=user:return send({},403)
            snapshot=body;return send([snapshot],201)
        if not snapshot or q.get('revision')!=['eq.'+str(snapshot['revision'])]:return send([])
        mutation_queries.append(q)
        # Emulate PostgREST JSON-field equality only when the client sends it.
        # A client that omits these filters must still reproduce the old ABA bug.
        for field in ['salt','iv']:
            supplied=q.get('envelope->>'+field)
            if supplied is not None and supplied!=['eq.'+snapshot['envelope'][field]]:return send([])
        if method=='PATCH':
            snapshot={**snapshot,**body};return send([snapshot])
        if method=='DELETE':
            old=snapshot;snapshot=None;return send([old])
        return send({},400)
    context.route('https://stride-test.supabase.co/**',api)
    page=context.new_page()
    page.on('dialog',lambda d:d.accept())
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    def act(a,v=None):
        selector=f'[data-action="{a}"]'+(f'[data-value="{v}"]' if v is not None else '')
        reveal(page.locator(selector).first).click()
        wait_local_writes(page)
    def submit(id):reveal(page.locator(f'#{id} button').last).click();wait_local_writes(page)
    def toast(msg):page.get_by_text(msg,exact=True).wait_for(timeout=15000)
    def login():
        reveal(page.locator('#cloud-login [name=email]')).fill(email)
        reveal(page.locator('#cloud-login [name=password]')).fill(password)
        submit('cloud-login');toast('Signed in')
    page.goto(url);act('tab','Profile');open_panel(page,'account-panel')
    check(page.locator('#cloud-login [name=mode] option').all_text_contents()==['Sign in'],'public registration stays gated')
    reveal(page.locator('#profile [name=name]')).fill('Synthetic athlete');submit('profile')

    # A user can leave and reopen Profile while a sign-in is still in flight.
    # Keep its real fetch pending, finish a newer sign-in, then deliver the old one.
    held_login_emails.add(email)
    first_login_button=reveal(page.locator('#cloud-login button')).element_handle()
    reveal(page.locator('#cloud-login [name=email]')).fill(email)
    reveal(page.locator('#cloud-login [name=password]')).fill(password)
    with page.expect_request(lambda r:'/auth/v1/token?' in r.url and r.post_data_json.get('email')==email):submit('cloud-login')
    act('tab','Today');act('tab','Profile')
    reveal(page.locator('#cloud-login [name=email]')).fill(other_email)
    reveal(page.locator('#cloud-login [name=password]')).fill(password)
    submit('cloud-login');toast('Signed in')
    check(page.evaluate('cloudSession.user')==other_user,'newer sign-in completes while an earlier login is pending')
    pending_logins.pop(email)();held_login_emails.clear()
    page.wait_for_function('(button)=>!button.disabled',arg=first_login_button)
    check(page.evaluate('cloudSession.user')==other_user,'late previous sign-in cannot replace the newer account')
    act('cloudLogout');toast('Signed out')

    # Keep two genuine callback-handler promises to await each response without
    # timing sleeps or asynchronous wait_for_function predicates.
    callback_a='synthetic-callback-a';callback_b='synthetic-callback-b'
    valid_tokens.update([callback_a,callback_b])
    token_users[callback_a]=(user,email);token_users[callback_b]=(other_user,other_email)
    held_user_tokens.update([callback_a,callback_b])
    for token,handle in [(callback_a,'fixtureCallbackA'),(callback_b,'fixtureCallbackB')]:
        with page.expect_request(lambda r:r.url.endswith('/auth/v1/user') and r.headers.get('authorization')=='Bearer '+token):
            page.evaluate("""({token,handle})=>{
              history.replaceState(null,'','#access_token='+token+'&refresh_token=synthetic-refresh-link&type=recovery&expires_in=3600');
              window[handle]=consumeCloudLink();
            }""",{'token':token,'handle':handle})
    pending_users.pop(callback_a)();page.evaluate('()=>window.fixtureCallbackA')
    check(page.evaluate('cloudLinkPending&&cloudSession===null') and page.get_by_text('Checking your account link…',exact=True).is_visible(),'older callback cannot clear a newer pending recovery state')
    pending_users.pop(callback_b)();page.evaluate('()=>window.fixtureCallbackB');held_user_tokens.clear()
    check(page.evaluate('cloudSession.user')==other_user and page.locator('#cloud-password').is_visible(),'newest recovery callback owns the verified account and password gate')
    check(page.locator('#profile [name=name]').input_value()=='Synthetic athlete','overlapping account intents preserve local training profile')
    act('cloudLogout');toast('Signed out')

    login();act('cloudCheck');toast('Cloud copy checked')
    reveal(page.locator('#cloud-sync [name=passphrase]')).fill(passphrase);submit('cloud-sync');toast('Encrypted cloud copy saved')
    check(snapshot['revision']==1 and snapshot['envelope']['format']=='stride-summit-encrypted-v1','encrypted cloud upload')
    check('Synthetic athlete' not in json.dumps(snapshot) and passphrase not in json.dumps(requests),'no plaintext profile or backup passphrase uploaded')
    reveal(page.locator('#profile [name=name]')).fill('Changed locally');submit('profile')
    reveal(page.locator('#cloud-sync [name=mode]')).select_option('Restore cloud copy')
    reveal(page.locator('#cloud-sync [name=passphrase]')).fill('wrong-test-passphrase')
    submit('cloud-sync');toast('Could not decrypt cloud backup. Check your passphrase.')
    check(page.locator('#profile [name=name]').input_value()=='Changed locally','wrong backup passphrase leaves local data unchanged')
    reveal(page.locator('#cloud-sync [name=mode]')).select_option('Restore cloud copy')
    reveal(page.locator('#cloud-sync [name=passphrase]')).fill(passphrase)
    submit('cloud-sync');toast('Cloud backup restored')
    check(page.locator('#profile [name=name]').input_value()=='Synthetic athlete','encrypted cloud restore round trip')

    # Another device deletes and recreates its backup. Revision starts at1 again,
    # so revision-only CAS cannot distinguish it from this device's checked copy.
    original_checked=json.loads(json.dumps(snapshot))
    replacement_envelope=page.evaluate("""async(passphrase)=>{
      const copy=JSON.parse(JSON.stringify(s));copy.profile.name='Replacement from another device';
      return await encryptSnapshot(copy,passphrase);
    }""",passphrase)
    snapshot={**snapshot,'revision':1,'envelope':replacement_envelope}
    replacement_copy=json.loads(json.dumps(snapshot))
    reveal(page.locator('#cloud-sync [name=mode]')).select_option('Upload local copy')
    reveal(page.locator('#cloud-sync [name=passphrase]')).fill(passphrase);submit('cloud-sync')
    toast('Cloud copy changed. Check again before uploading.')
    check(snapshot==replacement_copy,'stale upload cannot overwrite a deleted and recreated same-revision backup')
    check(all(mutation_queries[-1].get('envelope->>'+field)==['eq.'+original_checked['envelope'][field]] for field in ['salt','iv']),'upload CAS sends the checked salt and IV without sending the backup passphrase')
    act('cloudCheck');toast('Cloud copy checked')
    second_envelope=page.evaluate("async(passphrase)=>await encryptSnapshot(s,passphrase)",passphrase)
    snapshot={**snapshot,'revision':1,'envelope':second_envelope}
    second_copy=json.loads(json.dumps(snapshot))
    act('cloudDelete');toast('Cloud copy changed; check again')
    check(snapshot==second_copy and page.locator('#profile [name=name]').input_value()=='Synthetic athlete','stale deletion preserves the recreated cloud backup and local profile')
    check(all(mutation_queries[-1].get('envelope->>'+field)==['eq.'+replacement_envelope[field]] for field in ['salt','iv']),'delete CAS sends the checked salt and IV')
    act('cloudCheck');toast('Cloud copy checked')

    snapshot={**snapshot,'revision':2}
    reveal(page.locator('#cloud-sync [name=mode]')).select_option('Upload local copy')
    reveal(page.locator('#cloud-sync [name=passphrase]')).fill(passphrase);submit('cloud-sync')
    toast('Cloud copy changed. Check again before uploading.')
    check(snapshot['revision']==2,'stale revision overwrite blocked')
    act('cloudCheck');toast('Cloud copy checked');act('cloudDelete');toast('Cloud copy deleted')
    check(snapshot is None and page.locator('#cloud-login').count()==0,'cloud-copy deletion keeps account signed in')
    previous_token=page.evaluate('cloudSession.token')
    page.evaluate('cloudSession.expiresAt=Date.now()-1000')
    act('cloudCheck');toast('Cloud copy checked')
    check(page.evaluate('cloudSession.token')!=previous_token,'expired access token refreshed in memory before cloud request')
    check('synthetic-token' not in page.evaluate('JSON.stringify(localStorage)+JSON.stringify(sessionStorage)'),'account tokens never written to browser storage')
    refresh_fails=True;page.evaluate('cloudSession.expiresAt=Date.now()-1000')
    act('cloudCheck');page.locator('#cloud-login').wait_for()
    check(page.locator('#profile [name=name]').input_value()=='Synthetic athlete','rejected refresh signs out while preserving local data')
    check('Your cloud session expired' in page.locator('#app').inner_text(),'expired session gives persistent recovery message')
    refresh_fails=False;login();active_session=False
    act('cloudCheck');page.locator('#cloud-login').wait_for()
    check('Your cloud session expired' in page.locator('#app').inner_text() and 'No cloud backup yet' not in page.locator('#app').inner_text(),'revoked still-unexpired JWT shows session expiry instead of a missing backup')
    check(page.locator('#profile [name=name]').input_value()=='Synthetic athlete','server-side session revocation leaves local profile unchanged')
    active_session=True;login();next_request_unauthorized=True
    act('cloudCheck');page.locator('#cloud-login').wait_for()
    check(page.evaluate('cloudSession===null'),'server 401 clears expired account state')
    reveal(page.get_by_text('Forgot account password?',exact=True)).click()
    reveal(page.locator('#cloud-recovery [name=email]')).fill(email);submit('cloud-recovery');toast('Recovery email requested')
    check('If this address has an eligible account' in page.locator('#app').inner_text(),'recovery request uses neutral account-enumeration-safe confirmation')
    check(sum(1 for r in requests if r[0]=='/auth/v1/recover')==1,'only explicit recovery form sends a synthetic email request')
    valid_tokens.add('valid-recovery-link-token')
    page.goto(url+'#access_token=valid-recovery-link-token&refresh_token=synthetic-refresh-link&type=recovery&expires_in=3600')
    page.locator('#cloud-password').wait_for()
    check('access_token' not in page.url and 'refresh_token' not in page.url,'recovery credentials removed from browser URL')
    check(page.locator('#cloud-sync').count()==0 and page.locator('[data-action=cloudCheck]').count()==0,'recovery session must set password before accessing cloud backup')
    reveal(page.locator('#cloud-password [name=password]')).fill('new-synthetic-password')
    reveal(page.locator('#cloud-password [name=confirmation]')).fill('different-synthetic-password')
    submit('cloud-password');toast('The new passwords do not match.')
    check(password=='test-password-only','mismatched passwords do not update account')
    reveal(page.locator('#cloud-password [name=password]')).fill('new-synthetic-password')
    reveal(page.locator('#cloud-password [name=confirmation]')).fill('new-synthetic-password')
    submit('cloud-password');toast('Account password updated')
    check(password=='new-synthetic-password' and page.locator('#cloud-login').count()==1,'valid recovery changes password then signs out')
    check(page.locator('#profile [name=name]').input_value()=='Synthetic athlete','password recovery preserves local training data')
    login()
    reveal(page.get_by_text('Account security',exact=True)).click()
    reveal(page.locator('#cloud-password [name=currentPassword]')).fill('wrong-current-password')
    reveal(page.locator('#cloud-password [name=password]')).fill('changed-synthetic-password')
    reveal(page.locator('#cloud-password [name=confirmation]')).fill('changed-synthetic-password')
    submit('cloud-password');toast('Cloud request failed (400). Check credentials or sign in again.')
    check(password=='new-synthetic-password','ordinary password change rejects wrong current password')
    reveal(page.locator('#cloud-password [name=currentPassword]')).fill(password)
    reveal(page.locator('#cloud-password [name=password]')).fill('changed-synthetic-password')
    reveal(page.locator('#cloud-password [name=confirmation]')).fill('changed-synthetic-password')
    submit('cloud-password');toast('Account password updated')
    check(password=='changed-synthetic-password','ordinary password change reauthenticates existing account')
    page.goto(url+'?token_hash=valid-fixture-token-hash&type=invite')
    page.locator('#cloud-password').wait_for()
    check('token_hash' not in page.url and page.locator('#cloud-password [name=currentPassword]').count()==0,'invitation token verified and new password required')
    act('cloudLogout');toast('Signed out')
    page.goto(url+'#access_token=invalid-recovery-token&refresh_token=synthetic-refresh-invalid&type=recovery&expires_in=3600')
    page.locator('#cloud-login').wait_for()
    check('invalid or expired' in page.locator('#app').inner_text() and 'access_token' not in page.url,'invalid recovery link rejected and stripped')
    login();page.reload();act('tab','Profile')
    check(page.locator('#cloud-login').count()==1 and page.locator('#profile [name=name]').input_value()=='Synthetic athlete','reload discards memory-only account session but keeps local profile')
    login();reveal(page.get_by_text('Delete cloud account',exact=True)).click()
    reveal(page.locator('#cloud-account-delete [name=password]')).fill('wrong-account-password')
    reveal(page.locator('#cloud-account-delete [name=confirmation]')).fill('DELETE')
    submit('cloud-account-delete');toast('Cloud request failed (403). Check credentials or sign in again.')
    check(not account_deleted,'account deletion rejects wrong password')
    reveal(page.locator('#cloud-account-delete [name=password]')).fill(password)
    reveal(page.locator('#cloud-account-delete [name=confirmation]')).fill('DELETE')
    submit('cloud-account-delete');toast('Cloud account deleted')
    check(account_deleted and page.locator('#cloud-login').count()==1,'confirmed account deletion clears account session')
    check(page.locator('#profile [name=name]').input_value()=='Synthetic athlete','account deletion retains local data as disclosed')
    check(not errors,'no JavaScript errors throughout cloud account workflows')
    print(f'{checks}/{checks} cloud browser acceptance checks passed (synthetic service; no real email delivery).',flush=True)
    browser.close();server.shutdown()
