"""Verify the dedicated release and the original origin before migration QA."""
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import re
from release_identity import fetch, verify_public_release

ROOT=Path(__file__).resolve().parents[1]
record=json.loads((ROOT/'docs/dedicated-release.json').read_text())
assert record['project_id']=='appgprj_6b1f01c905c48191814eadbc6bac9a3a'
target=record['url']
assert target=='https://stride-summit-verified.modernferret3.chatgpt.site/'
out=ROOT/'audit-results'
def verify_saved(url,sha,name):
    started=datetime.now(timezone.utc)
    error=None
    try:
        if not isinstance(sha,str) or not re.fullmatch(r'[0-9a-f]{40}',sha):
            raise ValueError('Expected source identity must be a full commit SHA')
        os.environ['EXPECTED_RELEASE_SHA']=sha
        return verify_public_release(url,attempts=2)
    except Exception as exc:
        error=str(exc)
        raise
    finally:
        try:
            result=json.loads((out/'release-identity.json').read_text())
            assert result.get('site')==url.rstrip('/')+'/' and result.get('expected_commit')==sha
            assert datetime.fromisoformat(result['checked_at'])>=started
        except (OSError,ValueError,KeyError,TypeError,AssertionError):
            result={'site':url,'expected_commit':sha,'status':'failed',
                    'error':error or 'No current matching release receipt was written',
                    'checked_at':datetime.now(timezone.utc).isoformat()}
        out.mkdir(exist_ok=True)
        (out/name).write_text(json.dumps(result,indent=2)+'\n')
target_result=verify_saved(target,record['application_commit'],'dedicated-release-identity.json')
source='https://damiensandoval77-lang.github.io/Stride-Summit/'
try:
    source_manifest=json.loads(fetch(source+'release.json'))
except Exception as error:
    (out/'migration-source-identity.json').write_text(json.dumps({'site':source,'status':'failed',
        'stage':'read_source_manifest','error':str(error)},indent=2)+'\n')
    raise
source_result=verify_saved(source,source_manifest['commit'],'migration-source-identity.json')
if os.environ.get('GITHUB_OUTPUT'):
    with open(os.environ['GITHUB_OUTPUT'],'a') as output:
        output.write('application_commit='+record['application_commit']+'\n')
        output.write('source_commit='+source_manifest['commit']+'\n')
print('Both origins match their manifests and the checked-out application source')
