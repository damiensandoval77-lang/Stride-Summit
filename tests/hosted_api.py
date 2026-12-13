"""Public API health and anonymous access checks; no accounts or private information."""
import json,re
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parents[1]
cfg=(ROOT/'cloud-config.js').read_text()
base=re.search(r"url:'([^']+)'",cfg).group(1)
key=re.search(r"publishableKey:'([^']+)'",cfg).group(1)
assert base=='https://jclbqbanojfexayqxupy.supabase.co' and key.startswith('sb_publishable_')
def request(path,method='GET',body=None):
    req=Request(base+path,method=method,headers={'apikey':key,'Content-Type':'application/json','User-Agent':'Stride-Summit-acceptance'},data=None if body is None else json.dumps(body).encode())
    try:
        with urlopen(req,timeout=20) as res:return res.status,json.loads(res.read() or b'{}')
    except HTTPError as e:
        return e.code,json.loads(e.read() or b'{}')
status,body=request('/auth/v1/health')
assert status==200, ('hosted auth health',status)
print('Hosted Auth health PASS',flush=True)
status,body=request('/rest/v1/stride_snapshots?select=revision&limit=1')
assert status in (401,403),('anonymous snapshot read should be denied',status)
print('Hosted anonymous backup access denied PASS',flush=True)
status,body=request('/rest/v1/rpc/stride_session_active','POST',{})
assert status in (401,403),('anonymous session check should be denied',status)
print('Hosted anonymous session inspection denied PASS',flush=True)
if re.search(r'accountDeletion\s*:\s*true',cfg):
    # No credentials, real account or deletion is used in this negative check.
    status,body=request('/functions/v1/stride-delete-account','POST',{'confirmation':'DELETE','password':'synthetic-nonexistent-password'})
    assert status in (401,403),('anonymous account deletion must be denied',status)
    assert not isinstance(body,dict) or body.get('deleted') is not True
    print('Hosted anonymous account deletion denied PASS',flush=True)
# Only a non-existent, reserved-domain identifier; no signup or email send.
status,body=request('/auth/v1/token?grant_type=password','POST',{'email':'stride-nonexistent-fixture@example.invalid','password':'invalid-test-password-only'})
assert status in (400,401,422),('invalid login rejected',status)
assert not body.get('access_token'),'unexpected token'
print('Hosted invalid login rejected PASS',flush=True)
