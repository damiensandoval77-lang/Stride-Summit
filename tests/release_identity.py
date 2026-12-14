"""Bind public acceptance to the intended commit and every deployed file.

Only public build metadata is written to the evidence artifact. No account or
workout data is read. This also runs from the scheduled production audit.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import hashlib, json, os, re, subprocess, time

ROOT=Path(__file__).resolve().parents[1]
CORE={'index.html','style.css','app.js','pwa.js','app-version.js','cloud-config.js','nutrition-data.js','training-fuel.js',
      'manifest.webmanifest','icon.svg','sw.js','stride-and-summit.html',
      'assets/icons/apple-touch-icon.png','assets/icons/icon-192.png',
      'assets/icons/icon-512.png','assets/icons/icon-maskable-512.png'}

def expected_files():
    manifest=json.loads((ROOT/'assets/exercise-manifest.json').read_text())
    return CORE|{asset['local'] for pair in manifest['exercises'].values() for asset in pair}

def expected_commit():
    sha=os.environ.get('EXPECTED_RELEASE_SHA') or os.environ.get('GITHUB_SHA')
    if not sha:
        sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if not re.fullmatch(r'[0-9a-f]{40}',sha):raise ValueError('Expected release must be a full commit SHA')
    return sha

def fetch(url):
    req=Request(url,headers={'User-Agent':'Stride-Summit-release-audit','Cache-Control':'no-cache'})
    with urlopen(req,timeout=25) as res:
        if res.status!=200:raise AssertionError(f'Public asset returned HTTP {res.status}')
        data=res.read(5_000_001)
    if len(data)>5_000_000:raise AssertionError('Public asset exceeded the audit size limit')
    return data

def verify_manifest(manifest,sha):
    if manifest.get('schema')!=1:raise AssertionError('Unsupported release manifest')
    if manifest.get('commit')!=sha:
        raise AssertionError(f'Published commit {manifest.get("commit")} does not match expected {sha}')
    files=manifest.get('files')
    if not isinstance(files,dict) or set(files)!=expected_files():
        raise AssertionError('Release manifest does not contain the complete expected deployment')
    if not all(isinstance(digest,str) and re.fullmatch(r'[0-9a-f]{64}',digest) for digest in files.values()):
        raise AssertionError('Invalid release file digest')
    # Compare tracked entry points with the checked-out source as well as the
    # deployed bytes. A copied/stale manifest cannot merely assert a new commit.
    for path in CORE-{'nutrition-data.js','sw.js','app-version.js'}:
        if hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=files[path]:
            raise AssertionError(f'Published manifest differs from checked-out source: {path}')
    version_bytes=('window.STRIDE_APP_VERSION='+json.dumps(sha)+';\n').encode()
    if hashlib.sha256(version_bytes).hexdigest()!=files['app-version.js']:
        raise AssertionError('Running app version does not match the expected release')
    return files

def verify_public_release(url,attempts=8):
    url=url.rstrip('/')+'/'
    sha=expected_commit()
    report={'site':url,'expected_commit':sha,'status':'failed','attempts':[]}
    out=ROOT/'audit-results';out.mkdir(exist_ok=True)
    try:
        for attempt in range(attempts):
            try:
                cache_buster=f'?release-audit={time.time_ns()}'
                manifest=json.loads(fetch(url+'release.json'+cache_buster))
                report['observed_commit']=manifest.get('commit')
                files=verify_manifest(manifest,sha)
                def check(item):
                    path,digest=item
                    if hashlib.sha256(fetch(url+path+cache_buster)).hexdigest()!=digest:
                        raise AssertionError(f'Published bytes do not match release manifest: {path}')
                with ThreadPoolExecutor(max_workers=6) as pool:
                    list(pool.map(check,files.items()))
                report.update(status='passed',checked_files=len(files),offline_shell=manifest.get('offline_shell'))
                print(f'Public release {sha}: {len(files)} deployed file digests match PASS',flush=True)
                return report
            except Exception as exc:
                report['attempts'].append({'attempt':attempt+1,'error':str(exc)})
                print(f'Public release check {attempt+1}/{attempts}: {exc}',flush=True)
                if attempt+1==attempts:raise
                time.sleep(15)
    finally:
        report['checked_at']=datetime.now(timezone.utc).isoformat()
        (out/'release-identity.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    verify_public_release(os.environ.get('SITE_URL','https://damiensandoval77-lang.github.io/Stride-Summit/'))
