"""Opt-in real Auth/RLS acceptance using TWO DEDICATED SYNTHETIC TEST ACCOUNTS.

This script never registers accounts or sends email. Provision test-only accounts
through supported Supabase Auth administration first. Required environment:
  STRIDE_TEST_ACCOUNTS_ONLY=YES
  STRIDE_TEST_EMAIL_A / STRIDE_TEST_PASSWORD_A
  STRIDE_TEST_EMAIL_B / STRIDE_TEST_PASSWORD_B
Optional destructive account-deletion acceptance:
  STRIDE_ALLOW_TEST_ACCOUNT_DELETION=YES

Existing snapshots cause an immediate abort before any data mutation. Cleanup
only removes encrypted fixtures created by this run whose ciphertext is unchanged.
Passwords, tokens, email addresses and snapshot contents are never printed.
"""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import os, re, json, base64, hashlib, secrets, sys

ROOT = Path(__file__).resolve().parents[1]
cfg = (ROOT/'cloud-config.js').read_text()
BASE = re.search(r"url:'([^']+)'", cfg).group(1)
KEY = re.search(r"publishableKey:'([^']+)'", cfg).group(1)
ORIGIN = 'https://damiensandoval77-lang.github.io'
assert BASE == 'https://jclbqbanojfexayqxupy.supabase.co', 'Unexpected project; review script before proceeding'
required = ['STRIDE_TEST_EMAIL_A','STRIDE_TEST_PASSWORD_A','STRIDE_TEST_EMAIL_B','STRIDE_TEST_PASSWORD_B']
if os.getenv('STRIDE_TEST_ACCOUNTS_ONLY') != 'YES' or not all(os.getenv(k) for k in required):
    sys.exit('Not run: set STRIDE_TEST_ACCOUNTS_ONLY=YES and credentials for two dedicated test-only accounts. No email is sent.')
assert os.environ[required[0]].casefold() != os.environ[required[2]].casefold(), 'Two distinct test accounts required'
accounts = {}
created = {}
checks = 0

def check(condition, label):
    global checks
    if not condition: raise AssertionError(label)
    checks += 1
    print('PASS '+label, flush=True)

def request(path, method='GET', body=None, session=None):
    headers = {'apikey':KEY,'Content-Type':'application/json','Prefer':'return=representation','Origin':ORIGIN,'User-Agent':'Stride-Summit-dedicated-account-acceptance'}
    if session: headers['Authorization'] = 'Bearer '+session['access_token']
    req = Request(BASE+path,method=method,headers=headers,data=None if body is None else json.dumps(body).encode())
    try:
        with urlopen(req,timeout=25) as response: return response.status,json.loads(response.read() or b'null')
    except HTTPError as error:
        try: body=json.loads(error.read() or b'null')
        except Exception: body=None
        return error.code,body

def login(label):
    status,session=request('/auth/v1/token?grant_type=password','POST',{'email':os.environ['STRIDE_TEST_EMAIL_'+label],'password':os.environ['STRIDE_TEST_PASSWORD_'+label]})
    check(status==200 and isinstance(session,dict) and bool(session.get('access_token')),label+' genuine password sign-in')
    accounts[label]=session
    return session

def rows(label, owner=None):
    session=accounts[label];owner=owner or session['user']['id']
    return request('/rest/v1/stride_snapshots?user_id=eq.'+owner+'&select=revision,envelope',session=session)

def make_envelope():
    # Encryption compatibility is tested by browser transfer tests. Here we use
    # real authenticated encryption for the otherwise content-agnostic RLS fixture.
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt=secrets.token_bytes(16);iv=secrets.token_bytes(12);password=secrets.token_bytes(32)
    key=hashlib.pbkdf2_hmac('sha256',password,salt,600000,32)
    ciphertext=AESGCM(key).encrypt(iv,json.dumps({'synthetic_acceptance':secrets.token_hex(16)}).encode(),b'stride-summit-encrypted-v1')
    b64=lambda data:base64.b64encode(data).decode()
    return {'format':'stride-summit-encrypted-v1','salt':b64(salt),'iv':b64(iv),'ciphertext':b64(ciphertext)}

try:
    for label in ['A','B']:login(label)
    check(accounts['A']['user']['id'] != accounts['B']['user']['id'],'distinct genuine hosted Auth identities')
    for label in ['A','B']:
        status,data=rows(label)
        check(status==200 and data==[],label+' account has no existing cloud data; safe fixture precondition')
    for label in ['A','B']:
        envelope=make_envelope();session=accounts[label]
        status,data=request('/rest/v1/stride_snapshots','POST',{'user_id':session['user']['id'],'revision':1,'envelope':envelope},session)
        check(status==201 and len(data)==1,label+' genuine authenticated encrypted snapshot creation')
        created[label]=envelope
    a_id=accounts['A']['user']['id']
    status,data=rows('B',a_id);check(status==200 and data==[],'account B cannot read account A backup')
    for method,payload in [('PATCH',{'revision':2}),('DELETE',None)]:
        status,data=request('/rest/v1/stride_snapshots?user_id=eq.'+a_id,method,payload,accounts['B'])
        check(status==200 and data==[],'account B cannot '+method.lower()+' account A backup')
    status,data=request('/rest/v1/stride_snapshots','POST',{'user_id':a_id,'revision':1,'envelope':created['A']},accounts['B'])
    check(status in [401,403],'cross-account snapshot insert denied by RLS')
    status,data=request('/rest/v1/stride_snapshots?user_id=eq.'+a_id+'&revision=eq.0','PATCH',{'revision':2},accounts['A'])
    check(status==200 and data==[],'stale snapshot revision cannot overwrite current data')
    status,data=request('/rest/v1/stride_snapshots?user_id=eq.'+a_id+'&revision=eq.1','PATCH',{'revision':2},accounts['A'])
    check(status==200 and len(data)==1 and data[0]['revision']==2,'current revision updates exactly once')
    status,refreshed=request('/auth/v1/token?grant_type=refresh_token','POST',{'refresh_token':accounts['A']['refresh_token']})
    check(status==200 and refreshed['user']['id']==a_id,'genuine refresh token exchange preserves account identity')
    accounts['A']=refreshed
    status,data=request('/rest/v1/rpc/stride_session_active','POST',{},accounts['A'])
    check(status==200 and data is True,'authenticated session is active before logout')
    status,_=request('/auth/v1/logout?scope=local','POST',session=accounts['A'])
    check(status in [200,204],'hosted local-session revocation succeeds')
    status,data=request('/rest/v1/rpc/stride_session_active','POST',{},accounts['A'])
    check(status in [401,403] or status==200 and data is False,'revoked JWT no longer represents an active session')
    status,data=rows('A');check(status in [401,403] or status==200 and data==[],'revoked JWT cannot read previously owned encrypted snapshot')
    status,_=request('/auth/v1/token?grant_type=refresh_token','POST',{'refresh_token':accounts['A']['refresh_token']})
    check(status in [400,401,403,422],'revoked refresh token rejected')
    login('A')
    if os.getenv('STRIDE_ALLOW_TEST_ACCOUNT_DELETION')=='YES':
        status,_=request('/functions/v1/stride-delete-account','POST',{'password':'deliberately-wrong-'+secrets.token_hex(16),'confirmation':'DELETE'},accounts['A'])
        check(status==403,'hosted deletion requires correct current password')
        status,data=rows('A');check(status==200 and len(data)==1,'rejected deletion preserves fixture backup')
        status,data=request('/functions/v1/stride-delete-account','POST',{'password':os.environ['STRIDE_TEST_PASSWORD_A'],'confirmation':'DELETE'},accounts['A'])
        check(status==200 and data.get('deleted') is True,'hosted deletion removes only the authenticated test account')
        created.pop('A',None)
        status,data=rows('A');check(status in [401,403] or status==200 and data==[],'deleted-account JWT cannot access any snapshot')
        status,_=request('/auth/v1/token?grant_type=password','POST',{'email':os.environ['STRIDE_TEST_EMAIL_A'],'password':os.environ['STRIDE_TEST_PASSWORD_A']})
        check(status in [400,401,403,422],'deleted test account cannot sign in again')
        status,data=rows('B');check(status==200 and len(data)==1 and data[0]['envelope']==created['B'],'deleting A preserves B account and encrypted backup')
    else:
        print('NOT RUN: hosted account deletion; set STRIDE_ALLOW_TEST_ACCOUNT_DELETION=YES only for disposable account A.',flush=True)
    print(f'{checks}/{checks} requested hosted account checks passed. Email registration, delivery and recovery-link acceptance remain separate.',flush=True)
finally:
    cleanup_failed=False
    for label,envelope in created.items():
        try:
            status,data=rows(label)
            if status!=200 or len(data)!=1 or data[0].get('envelope')!=envelope:
                cleanup_failed=True;print('Cleanup not confirmed for test account '+label+'; inspect its synthetic fixture without overwriting any changed data.',file=sys.stderr);continue
            user=accounts[label]['user']['id'];revision=data[0]['revision']
            status,data=request('/rest/v1/stride_snapshots?user_id=eq.'+user+'&revision=eq.'+str(revision),'DELETE',session=accounts[label])
            if status!=200 or len(data)!=1:cleanup_failed=True;print('Synthetic snapshot cleanup not confirmed for '+label,file=sys.stderr)
        except Exception:
            cleanup_failed=True;print('Synthetic snapshot cleanup failed for '+label+'; inspect before rerunning.',file=sys.stderr)
    for label,session in accounts.items():
        try:request('/auth/v1/logout?scope=local','POST',session=session)
        except Exception:print('Test session revocation not confirmed for '+label,file=sys.stderr)
    if cleanup_failed:raise RuntimeError('Acceptance cleanup incomplete; do not rerun blindly.')
